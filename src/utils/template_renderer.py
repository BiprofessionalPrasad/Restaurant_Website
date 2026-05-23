from jinja2 import Environment, FileSystemLoader
import os
from typing import Dict, Any
import structlog

logger = structlog.get_logger(__name__)


class TemplateRenderer:
    """Utility class for rendering Jinja2 templates"""

    def __init__(self, template_dir: str = "templates"):
        """Initialize the template renderer"""
        self.template_dir = os.path.abspath(template_dir)
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=True
        )

    def render_landing_page(self, context: Dict[str, Any]) -> str:
        """
        Render the landing page template with given context

        Args:
            context: Template context data

        Returns:
            Rendered HTML string
        """
        try:
            template = self.env.get_template("landing_page_template.html")
            return template.render(**context)
        except Exception as e:
            logger.error("Failed to render template", error=str(e))
            raise

    def render_outreach_email(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render an outreach email template

        Args:
            template_name: Name of the email template
            context: Template context data

        Returns:
            Rendered email content
        """
        try:
            template = self.env.get_template(f"outreach/{template_name}")
            return template.render(**context)
        except Exception as e:
            logger.error("Failed to render email template", template=template_name, error=str(e))
            raise

    def create_default_context(self, enrichment_data) -> Dict[str, Any]:
        """
        Create template context from enrichment data

        Args:
            enrichment_data: Complete business enrichment data

        Returns:
            Template context dictionary
        """
        lead = enrichment_data.lead
        sentiment = enrichment_data.sentiment_analysis
        brand = enrichment_data.brand_guidelines
        reviews = enrichment_data.reviews

        return {
            "business_name": lead.business_name,
            "category": lead.category,
            "rating": lead.rating,
            "review_count": lead.review_count,
            "address": lead.address,
            "phone_number": lead.phone_number,
            "meta_description": f"Visit {lead.business_name} for quality {lead.category} services. Call us at {lead.phone_number}!",

            "tagline": self._create_tagline(lead.category),
            "cta_text": sentiment.suggested_cta,

            "reviews": reviews[:6],
            "features": sentiment.key_features,
            "pain_points": sentiment.pain_points[:3],

            "color_palette": brand.color_palette,
            "primary_font": brand.primary_font,

            "business_hours": None  # Could be added in future
        }

    def _create_tagline(self, category: str) -> str:
        """Create a tagline based on business category"""
        taglines = {
            "restaurant": "Serving our community with passion and flavor",
            "plumber": "Expert plumbing services you can trust",
            "electrician": "Professional electrical solutions",
            "salon": "Your destination for beauty and style",
            "dentist": "Your trusted dental care provider",
            "auto": "Quality auto repair and maintenance",
            "cleaning": "Professional cleaning services",
            "landscaping": "Beautiful landscapes, happy customers"
        }

        category_lower = category.lower()
        for key, tagline in taglines.items():
            if key in category_lower:
                return tagline

        return "Your trusted local service provider"