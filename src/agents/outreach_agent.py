from typing import List, Dict, Any, Optional, Literal
import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from ..services.outreach_service import OutreachService
from ..models.outreach_message import OutreachMessage, OutreachResult, OutreachCampaign
from ..models.webpage_data import WebPageData
from ..models.enrichment_data import EnrichmentData
from ..config.settings import settings

logger = structlog.get_logger(__name__)


class OutreachAgent:
    """Agent for handling intelligent outreach to businesses"""

    def __init__(self):
        self.outreach_service = OutreachService()
        self.system_prompt = self._create_system_prompt()

    def _create_system_prompt(self) -> str:
        """Create the system prompt for the agent"""
        return """
You are an Intelligent Outreach Agent specializing in personalized business communication.
Your goal is to craft compelling, professional outreach that:
1. Validates the business's success (ratings, reviews)
2. Identifies the gap (no website)
3. Provides immediate value (free preview)
4. Has a clear, low-friction call-to-action

Key principles:
- Lead with empathy and praise
- Focus on their customers' needs
- Provide value before asking for anything
- Keep it concise and professional
- Always include the preview link
- Make the next step clear and easy

Tone: Professional but friendly, consultative not salesy
"""

    async def execute_outreach(
        self,
        webpage_data: WebPageData,
        enrichment_data: EnrichmentData,
        delivery_method: Optional[Literal["email", "sms", "both"]] = None
    ) -> OutreachCampaign:
        """
        Execute complete outreach campaign for a business

        Args:
            webpage_data: Generated landing page data
            enrichment_data: Complete business enrichment data
            delivery_method: How to send the outreach

        Returns:
            OutreachCampaign with results
        """
        logger.info(
            "Executing outreach campaign",
            business=enrichment_data.lead.business_name,
            preview_url=webpage_data.deployed_url
        )

        try:
            # Create personalized message
            message = await self.outreach_service.create_personalized_message(
                business_name=enrichment_data.lead.business_name,
                rating=enrichment_data.lead.rating,
                review_count=enrichment_data.lead.review_count,
                category=enrichment_data.lead.category,
                phone=enrichment_data.lead.phone_number,
                preview_url=webpage_data.deployed_url,
                praises=enrichment_data.sentiment_analysis.common_praises,
                pain_points=enrichment_data.sentiment_analysis.pain_points,
                suggested_cta=enrichment_data.sentiment_analysis.suggested_cta
            )

            # Update with enriched contact info
            if enrichment_data.enriched_contacts.email:
                message.recipient_email = enrichment_data.enriched_contacts.email

            # Determine delivery method
            if not delivery_method:
                delivery_method = self._determine_delivery_method(enrichment_data)
                message.delivery_method = delivery_method

            # Send the message
            results = await self.outreach_service.send_outreach(message, delivery_method)

            # Create campaign
            campaign = OutreachCampaign(
                campaign_id=self._generate_campaign_id(enrichment_data.lead.business_name),
                business_name=enrichment_data.lead.business_name,
                webpage=webpage_data,
                outreach_results=results,
                campaign_status="completed" if any(r.delivery_status == "sent" for r in results) else "failed"
            )

            logger.info(
                "Outreach campaign completed",
                business=enrichment_data.lead.business_name,
                status=campaign.campaign_status,
                sent_count=len([r for r in results if r.delivery_status == "sent"])
            )

            return campaign

        except Exception as e:
            logger.error(
                "Outreach campaign failed",
                business=enrichment_data.lead.business_name,
                error=str(e)
            )
            raise

    def _determine_delivery_method(
        self,
        enrichment_data: EnrichmentData
    ) -> Literal["email", "sms", "both"]:
        """Determine best delivery method based on available data"""
        has_email = bool(enrichment_data.enriched_contacts.email)
        has_phone = bool(enrichment_data.lead.phone_number)
        email_confidence = enrichment_data.enriched_contacts.confidence_score

        # Prefer email if we have a high-confidence email address
        if has_email and email_confidence > 0.7:
            return "email"
        # Use SMS if no email or low confidence
        elif has_phone:
            return "sms"
        # Try both if we have both and email confidence is moderate
        elif has_email and has_phone:
            return "both"
        else:
            return "sms"  # Default to SMS

    def _generate_campaign_id(self, business_name: str) -> str:
        """Generate unique campaign ID"""
        import time
        import hashlib
        timestamp = str(int(time.time()))
        name_hash = hashlib.md5(business_name.encode()).hexdigest()[:8]
        return f"campaign_{name_hash}_{timestamp}"

    @tool
    async def optimize_outreach_message(self, campaign_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze and optimize outreach message for better response

        Args:
            campaign_data: Campaign and message data

        Returns:
            Optimization suggestions
        """
        try:
            message_content = campaign_data.get("message_content", "")
            suggestions = []

            # Check for key elements
            if "congratulations" not in message_content.lower() and "congrats" not in message_content.lower():
                suggestions.append("Add praise for their business achievements")

            if "preview" not in message_content.lower():
                suggestions.append("Clearly mention the free preview they can view")

            if "http" not in message_content:
                suggestions.append("Include the preview URL in the message")

            # Check length
            if len(message_content) > 500:
                suggestions.append("Consider shortening the message for better readability")

            # Check for clear CTA
            cta_phrases = ["call", "reply", "email", "contact", "schedule", "book"]
            has_cta = any(phrase in message_content.lower() for phrase in cta_phrases)
            if not has_cta:
                suggestions.append("Add a clear call-to-action")

            # Check personalization
            business_name = campaign_data.get("business_name", "")
            if business_name and business_name not in message_content:
                suggestions.append("Include the business name for personalization")

            return {
                "success": True,
                "suggestions": suggestions,
                "message_length": len(message_content),
                "personalization_score": self._calculate_personalization_score(message_content, campaign_data),
                "message": f"Found {len(suggestions)} optimization opportunities"
            }

        except Exception as e:
            logger.error("Failed to optimize message", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to optimize message"
            }

    def _calculate_personalization_score(self, message: str, data: Dict[str, Any]) -> float:
        """Calculate how personalized the message is"""
        score = 0.0

        # Check for business name
        if data.get("business_name") and data["business_name"] in message:
            score += 0.3

        # Check for rating mention
        if data.get("rating") and str(data["rating"]) in message:
            score += 0.2

        # Check for category
        if data.get("category") and data["category"] in message:
            score += 0.2

        # Check for specific pains
        if data.get("pain_points"):
            mentioned_pains = sum(1 for pain in data["pain_points"] if pain.lower() in message.lower())
            score += min(0.3, mentioned_pains * 0.1)

        return min(score, 1.0)

    @tool
    async def track_campaign_analytics(self, campaign_id: str) -> Dict[str, Any]:
        """
        Track campaign performance analytics

        Args:
            campaign_id: Unique campaign identifier

        Returns:
            Campaign analytics data
        """
        try:
            # In a real implementation, this would query a database
            # For now, return mock data
            analytics = {
                "campaign_id": campaign_id,
                "total_sent": 1,
                "delivered": 1,
                "opened": 0,  # Would need email tracking
                "clicked": 0,  # Would need link tracking
                "replied": 0,
                "conversion_rate": 0.0,
                "status": "tracking"
            }

            return {
                "success": True,
                "analytics": analytics,
                "message": "Campaign analytics retrieved"
            }

        except Exception as e:
            logger.error("Failed to track analytics", campaign_id=campaign_id, error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to retrieve analytics"
            }

    @tool
    async def create_follow_up_sequence(self, campaign_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a follow-up sequence for non-responders

        Args:
            campaign_data: Original campaign data

        Returns:
            Follow-up message templates
        """
        try:
            follow_ups = []

            # Day 3 follow-up
            follow_ups.append({
                "day": 3,
                "subject": "Quick Question About Your Website Preview",
                "content": f"Hi {{business_name}}, just checking if you had a chance to view your free website preview at {{preview_url}}. We'd love to hear what you think!"
            })

            # Day 7 follow-up
            follow_ups.append({
                "day": 7,
                "subject": "Your Website Preview Expires Soon",
                "content": f"Hi {{business_name}}, just a heads up that your complimentary website preview will be coming down in a few days. Last chance to see it: {{preview_url}}"
            })

            # Day 14 follow-up (if still needed)
            follow_ups.append({
                "day": 14,
                "subject": "Still Thinking About Your Website?",
                "content": f"Hi {{business_name}}, hope all is well! If you're still considering a website, we're here to help. Your customers are looking for you online!"
            })

            return {
                "success": True,
                "follow_ups": follow_ups,
                "total_follow_ups": len(follow_ups),
                "message": "Follow-up sequence created"
            }

        except Exception as e:
            logger.error("Failed to create follow-ups", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to create follow-up sequence"
            }