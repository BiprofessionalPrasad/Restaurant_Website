from typing import List, Dict, Any, Optional
import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from ..services.page_generator import PageGeneratorService
from ..models.webpage_data import WebPageData
from ..models.enrichment_data import EnrichmentData
from ..config.settings import settings

logger = structlog.get_logger(__name__)


class DesignAgent:
    """Agent for generating landing pages from business insights"""

    def __init__(self):
        self.page_generator = PageGeneratorService()
        self.system_prompt = self._create_system_prompt()

    def _create_system_prompt(self) -> str:
        """Create the system prompt for the agent"""
        return """
You are a Programmatic Design Agent specializing in creating professional landing pages.
Your goal is to transform business insights into compelling, conversion-focused web pages.

You must create:
1. Hero Section - Eye-catching header with business name and clear CTA
2. Social Proof Section - Display actual customer reviews
3. Features Section - Highlight key features and solve pain points
4. Contact/CTA Section - Clear contact information and action

Design principles:
- Mobile-first responsive design
- Clear visual hierarchy
- Trust signals (reviews, ratings, contact info)
- Strategic placement of CTAs
- Brand-consistent styling

Always ensure the generated pages are professional, trustworthy, and conversion-optimized.
"""

    async def generate_landing_page(self, enrichment_data: EnrichmentData) -> WebPageData:
        """
        Generate a complete landing page for a business

        Args:
            enrichment_data: Enriched business data with reviews and insights

        Returns:
            WebPageData with the generated page information
        """
        logger.info(
            "Generating landing page",
            business=enrichment_data.lead.business_name,
            category=enrichment_data.lead.category
        )

        try:
            # Use the page generator service to create the page
            webpage_data = await self.page_generator.generate_landing_page(enrichment_data)

            # Validate the generated page
            validation = await self._validate_generated_page(webpage_data)
            if not validation["valid"]:
                logger.warning(
                    "Page validation failed",
                    issues=validation["issues"]
                )
                # Still return the page but log the issues

            logger.info(
                "Successfully generated landing page",
                business=enrichment_data.lead.business_name,
                url=webpage_data.deployed_url,
                components=len(webpage_data.components)
            )

            return webpage_data

        except Exception as e:
            logger.error(
                "Failed to generate landing page",
                business=enrichment_data.lead.business_name,
                error=str(e)
            )
            # Return a minimal fallback page
            return await self._create_fallback_page(enrichment_data)

    async def _validate_generated_page(self, webpage_data: WebPageData) -> Dict[str, Any]:
        """Validate the generated page meets requirements"""
        issues = []

        # Check required components
        required_components = ["hero", "social_proof", "features", "contact"]
        component_types = [c.component_type for c in webpage_data.components]

        for comp_type in required_components:
            if comp_type not in component_types:
                issues.append(f"Missing required component: {comp_type}")

        # Check if HTML is generated
        if not webpage_data.html_code:
            issues.append("No HTML code generated")

        # Check if CSS is generated
        if not webpage_data.css_code:
            issues.append("No CSS styles generated")

        # Check if deployment URL exists
        if not webpage_data.deployed_url:
            issues.append("No deployment URL provided")

        return {
            "valid": len(issues) == 0,
            "issues": issues
        }

    async def _create_fallback_page(self, enrichment_data: EnrichmentData) -> WebPageData:
        """Create a simple fallback page if generation fails"""
        logger.info("Creating fallback page", business=enrichment_data.lead.business_name)

        # Simple fallback HTML
        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{enrichment_data.lead.business_name}</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="font-sans">
    <section class="min-h-screen bg-gradient-to-b from-blue-600 to-blue-800 text-white flex items-center justify-center">
        <div class="text-center px-6">
            <h1 class="text-5xl font-bold mb-6">{enrichment_data.lead.business_name}</h1>
            <p class="text-xl mb-8">Your trusted {enrichment_data.lead.category}</p>
            <button class="bg-yellow-400 text-gray-900 px-8 py-3 rounded-lg font-semibold hover:bg-yellow-300 transition">
                {enrichment_data.sentiment_analysis.suggested_cta}
            </button>
        </div>
    </section>

    <section class="py-20 px-6">
        <div class="max-w-4xl mx-auto">
            <h2 class="text-3xl font-bold text-center mb-12">Customer Reviews</h2>
            <div class="text-center mb-8">
                <div class="text-yellow-400 text-2xl">{'★' * round(enrichment_data.lead.rating)}</div>
                <p class="text-xl">{enrichment_data.lead.rating} out of 5 ({enrichment_data.lead.review_count} reviews)</p>
            </div>
        </div>
    </section>

    <section class="py-20 bg-gray-100 px-6">
        <div class="max-w-4xl mx-auto text-center">
            <h2 class="text-3xl font-bold mb-8">Get In Touch</h2>
            <p class="text-xl mb-4">{enrichment_data.lead.address}</p>
            <p class="text-2xl font-semibold mb-8">📞 {enrichment_data.lead.phone_number}</p>
        </div>
    </section>
</body>
</html>
        """

        from ..models.webpage_data import WebComponent, LandingPageMetadata
        from datetime import datetime

        return WebPageData(
            enrichment=enrichment_data,
            landing_page_metadata=LandingPageMetadata(
                page_title=f"{enrichment_data.lead.business_name} - {enrichment_data.lead.category}",
                meta_description=f"Visit {enrichment_data.lead.business_name} for quality {enrichment_data.lead.category} services"
            ),
            components=[],  # No components for fallback
            html_code=html,
            css_code="",  # Using Tailwind inline
            js_code=None,
            deployed_url=f"https://fallback-{enrichment_data.lead.business_name.lower().replace(' ', '-')}.vercel.app",
            deployment_method="fallback"
        )

    @tool
    async def optimize_page_for_conversion(self, webpage_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Optimize a generated page for better conversion

        Args:
            webpage_data: The generated webpage data

        Returns:
            Optimization suggestions and improvements
        """
        try:
            suggestions = []

            # Analyze components
            components = webpage_data.get("components", [])

            # Check CTA placement
            hero_count = sum(1 for c in components if c.get("component_type") == "hero")
            if hero_count == 0:
                suggestions.append("Add a hero section with a clear CTA at the top of the page")

            # Check social proof
            social_proof_count = sum(1 for c in components if c.get("component_type") == "social_proof")
            if social_proof_count == 0:
                suggestions.append("Add customer reviews to build trust")

            # Check contact information
            contact_count = sum(1 for c in components if c.get("component_type") == "contact")
            if contact_count == 0:
                suggestions.append("Add clear contact information and multiple ways to reach the business")

            # Check for urgency elements
            html = webpage_data.get("html_code", "")
            if "limited time" not in html.lower() and "book now" not in html.lower():
                suggestions.append("Consider adding urgency elements to encourage immediate action")

            # Check mobile optimization
            if "responsive" not in html.lower() and "mobile" not in html.lower():
                suggestions.append("Ensure the page is fully responsive for mobile devices")

            return {
                "success": True,
                "suggestions": suggestions,
                "priority": "high" if len(suggestions) > 3 else "medium",
                "message": f"Found {len(suggestions)} optimization opportunities"
            }

        except Exception as e:
            logger.error("Failed to optimize page", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to optimize page"
            }

    @tool
    async def preview_page_sections(self, enrichment_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Preview what sections will be generated for the page

        Args:
            enrichment_data: Business enrichment data

        Returns:
            Preview of planned page sections
        """
        try:
            lead = enrichment_data.get("lead", {})
            sentiment = enrichment_data.get("sentiment_analysis", {})

            sections = []

            # Hero section preview
            sections.append({
                "type": "hero",
                "title": lead.get("business_name", "Business Name"),
                "tagline": f"Your trusted {lead.get('category', 'service provider')}",
                "cta": sentiment.get("suggested_cta", "Get In Touch")
            })

            # Social proof preview
            sections.append({
                "type": "social_proof",
                "title": "Customer Reviews",
                "rating": lead.get("rating", 0),
                "review_count": lead.get("review_count", 0)
            })

            # Features preview
            sections.append({
                "type": "features",
                "title": f"{lead.get('business_name', 'Our')} Features",
                "features": sentiment.get("key_features", ["Quality Service", "Professional Team", "Customer Satisfaction"])
            })

            # Contact section preview
            sections.append({
                "type": "contact",
                "title": "Get In Touch",
                "phone": lead.get("phone_number", ""),
                "address": lead.get("address", "")
            })

            return {
                "success": True,
                "sections": sections,
                "total_sections": len(sections),
                "message": "Page structure preview ready"
            }

        except Exception as e:
            logger.error("Failed to preview page", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to preview page sections"
            }

    def cleanup(self):
        """Clean up resources"""
        if hasattr(self.page_generator, 'cleanup'):
            self.page_generator.cleanup()