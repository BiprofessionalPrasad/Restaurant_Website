from typing import List, Dict, Any, Optional
import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from ..services.maps_scraper import MapsScraperService
from ..services.review_analyzer import ReviewAnalysisService
from ..services.contact_enricher import ContactEnrichmentService
from ..models.business_lead import BusinessLead
from ..models.enrichment_data import EnrichmentData, Review
from ..config.settings import settings

logger = structlog.get_logger(__name__)


class DataEnrichmentAgent:
    """Agent for enriching business data with reviews and contact info"""

    def __init__(self):
        self.maps_scraper = MapsScraperService()
        self.review_analyzer = ReviewAnalysisService()
        self.contact_enricher = ContactEnrichmentService()
        self.system_prompt = self._create_system_prompt()

    def _create_system_prompt(self) -> str:
        """Create the system prompt for the agent"""
        return """
You are a Data Enrichment Agent specializing in extracting insights from business data.
Your goal is to:
1. Extract and analyze customer reviews to understand the business
2. Identify pain points that a website could solve
3. Create brand guidelines based on customer sentiment
4. Enrich contact information for outreach

You must be thorough in your analysis and provide actionable insights that will help create effective landing pages and outreach messages.
Always validate data quality and provide confidence scores for your findings.
"""

    async def enrich_business_data(self, lead: BusinessLead) -> EnrichmentData:
        """
        Enrich a single business lead with reviews and analysis

        Args:
            lead: Business lead to enrich

        Returns:
            EnrichedData with reviews, analysis, and contacts
        """
        logger.info("Enriching business data", business=lead.business_name)

        try:
            # Step 1: Get reviews from Google Maps
            reviews_data = await self._get_business_reviews(lead.google_maps_url, lead.id)

            # Step 2: Analyze reviews for insights
            sentiment_analysis = await self.review_analyzer.analyze_reviews(
                reviews_data=reviews_data,
                business_name=lead.business_name,
                category=lead.category
            )

            # Step 3: Create brand guidelines
            brand_guidelines = await self.review_analyzer.create_brand_guidelines(
                business_name=lead.business_name,
                category=lead.category,
                brand_personality=sentiment_analysis.brand_personality,
                key_features=sentiment_analysis.key_features
            )

            # Step 4: Enrich contact information
            enriched_contacts = await self.contact_enricher.enrich_contact(
                business_name=lead.business_name,
                address=lead.address,
                phone=lead.phone_number,
                category=lead.category,
                website=lead.website
            )

            # Step 5: Convert reviews to models
            review_models = self.review_analyzer.convert_to_review_models(reviews_data)

            # Step 6: Create enrichment data
            enrichment_data = EnrichmentData(
                lead=lead,
                reviews=review_models,
                sentiment_analysis=sentiment_analysis,
                brand_guidelines=brand_guidelines,
                enriched_contacts=enriched_contacts
            )

            logger.info(
                "Successfully enriched business data",
                business=lead.business_name,
                reviews_count=len(review_models),
                confidence=enriched_contacts.confidence_score
            )

            return enrichment_data

        except Exception as e:
            logger.error("Failed to enrich business data", business=lead.business_name, error=str(e))
            # Return minimal enrichment data
            return self._create_minimal_enrichment(lead)

    async def _get_business_reviews(self, google_maps_url: str, place_id: str) -> List[Dict[str, Any]]:
        """Get reviews for a business from Google Maps"""
        try:
            # Extract place_id from URL if needed
            if not place_id or place_id.startswith("biz_"):
                # Use the URL to get reviews
                reviews = await self.maps_scraper.get_business_reviews(
                    place_id=google_maps_url,
                    limit=20
                )
            else:
                # Use the place_id directly
                reviews = await self.maps_scraper.get_business_reviews(
                    place_id=place_id,
                    limit=20
                )

            return reviews

        except Exception as e:
            logger.warning("Failed to get reviews", place_id=place_id, error=str(e))
            return []

    def _create_minimal_enrichment(self, lead: BusinessLead) -> EnrichmentData:
        """Create minimal enrichment data when full enrichment fails"""
        from datetime import datetime

        # Create default sentiment analysis
        default_sentiment = {
            "common_praises": ["Quality service"],
            "pain_points": ["Limited online presence"],
            "brand_personality": "Professional",
            "key_features": [f"Professional {lead.category}"],
            "suggested_cta": "Contact Us"
        }

        # Create default brand guidelines
        default_guidelines = {
            "color_palette": ["#1F2937", "#6B7280", "#3B82F6"],
            "brand_voice": "Professional and friendly",
            "visual_style": "Clean and modern",
            "primary_font": "Inter"
        }

        return EnrichmentData(
            lead=lead,
            reviews=[],
            sentiment_analysis=default_sentiment,
            brand_guidelines=default_guidelines,
            enriched_contacts={
                "email": None,
                "owner_name": None,
                "social_profiles": {},
                "confidence_score": 0.0
            }
        )

    @tool
    async def analyze_business_insights(self, enrichment_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze enriched data to provide strategic insights

        Args:
            enrichment_data: Complete enrichment data for a business

        Returns:
            Strategic insights for website and outreach
        """
        try:
            # Extract key data
            sentiment = enrichment_data.get("sentiment_analysis", {})
            brand = enrichment_data.get("brand_guidelines", {})
            lead = enrichment_data.get("lead", {})

            # Generate insights
            insights = {
                "website_focus_areas": sentiment.get("pain_points", []),
                "value_propositions": sentiment.get("common_praises", []),
                "brand_attributes": {
                    "personality": sentiment.get("brand_personality"),
                    "colors": brand.get("color_palette", []),
                    "voice": brand.get("brand_voice", "")
                },
                "outreach_strategy": {
                    "tone": brand.get("brand_voice", "").lower(),
                    "key_benefits": self._extract_key_benefits(sentiment),
                    "recommended_cta": sentiment.get("suggested_cta", "Learn More")
                },
                "quality_indicators": {
                    "has_reviews": len(enrichment_data.get("reviews", [])) > 0,
                    "rating": lead.get("rating", 0),
                    "contact_confidence": enrichment_data.get("enriched_contacts", {}).get("confidence_score", 0)
                }
            }

            return {
                "success": True,
                "insights": insights,
                "message": "Strategic insights generated successfully"
            }

        except Exception as e:
            logger.error("Failed to generate insights", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to generate insights"
            }

    def _extract_key_benefits(self, sentiment: Dict[str, Any]) -> List[str]:
        """Extract key benefits from sentiment analysis"""
        praises = sentiment.get("common_praises", [])
        benefits = []

        # Convert praises into benefit statements
        for praise in praises[:3]:  # Limit to top 3
            if "service" in praise.lower():
                benefits.append("Exceptional customer service")
            elif "quality" in praise.lower():
                benefits.append("High-quality products/services")
            elif "price" in praise.lower():
                benefits.append("Competitive pricing")
            elif "fast" in praise.lower():
                benefits.append("Quick turnaround time")
            else:
                benefits.append(praise)

        return benefits