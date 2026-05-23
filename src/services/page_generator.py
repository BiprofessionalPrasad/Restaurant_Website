import json
import asyncio
from typing import List, Dict, Any, Optional
import subprocess
import tempfile
import os
import shutil
import structlog
from openai import AsyncOpenAI

from ..config.settings import settings
from ..models.webpage_data import WebPageData, WebComponent, LandingPageMetadata
from ..models.enrichment_data import EnrichmentData

logger = structlog.get_logger(__name__)


class PageGeneratorService:
    """Service for generating landing pages using various methods"""

    def __init__(self):
        self.openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.temp_dir = tempfile.mkdtemp(prefix="website_gen_")

    async def generate_landing_page(self, enrichment_data: EnrichmentData) -> WebPageData:
        """
        Generate a complete landing page for a business

        Args:
            enrichment_data: Enriched business data including reviews and brand guidelines

        Returns:
            WebPageData with generated page information
        """
        logger.info("Generating landing page", business=enrichment_data.lead.business_name)

        try:
            # Generate page components
            components = await self._generate_page_components(enrichment_data)

            # Generate HTML, CSS, and JS
            html_code = await self._generate_html(components, enrichment_data)
            css_code = await self._generate_css(enrichment_data.brand_guidelines)
            js_code = await self._generate_js(components)

            # Create page metadata
            metadata = self._create_metadata(enrichment_data)

            # Deploy the page
            deployed_url = await self._deploy_page(
                html_code=html_code,
                css_code=css_code,
                js_code=js_code,
                business_name=enrichment_data.lead.business_name
            )

            # Create WebPageData
            webpage_data = WebPageData(
                enrichment=enrichment_data,
                landing_page_metadata=metadata,
                components=components,
                html_code=html_code,
                css_code=css_code,
                js_code=js_code,
                deployed_url=deployed_url,
                deployment_method="vercel" if deployed_url else "local"
            )

            logger.info(
                "Successfully generated landing page",
                business=enrichment_data.lead.business_name,
                url=deployed_url
            )

            return webpage_data

        except Exception as e:
            logger.error("Failed to generate landing page", business=enrichment_data.lead.business_name, error=str(e))
            raise

    async def _generate_page_components(self, enrichment_data: EnrichmentData) -> List[WebComponent]:
        """Generate the required page components"""
        components = []

        # 1. Hero Section
        hero = WebComponent(
            component_type="hero",
            title=f"{enrichment_data.lead.business_name}",
            content=json.dumps({
                "tagline": self._create_tagline(enrichment_data),
                "cta": enrichment_data.sentiment_analysis.suggested_cta,
                "background": "gradient",
                "business_category": enrichment_data.lead.category
            }),
            styles={"section": "full-height", "text": "center"}
        )
        components.append(hero)

        # 2. Social Proof Section
        reviews = enrichment_data.reviews[:5]  # Show top 5 reviews
        social_proof = WebComponent(
            component_type="social_proof",
            title="What Our Customers Say",
            content=json.dumps({
                "reviews": [
                    {
                        "text": review.text,
                        "author": review.author,
                        "rating": review.rating
                    } for review in reviews
                ],
                "overall_rating": enrichment_data.lead.rating,
                "total_reviews": enrichment_data.lead.review_count
            }),
            styles={"section": "padding-large", "background": "light"}
        )
        components.append(social_proof)

        # 3. Features Section
        features = WebComponent(
            component_type="features",
            title=f"{enrichment_data.lead.business_name} Features",
            content=json.dumps({
                "features": self._extract_features(enrichment_data),
                "pain_points_solved": enrichment_data.sentiment_analysis.pain_points[:3]
            }),
            styles={"section": "padding-large", "layout": "grid"}
        )
        components.append(features)

        # 4. Contact/CTA Section
        contact = WebComponent(
            component_type="contact",
            title="Get In Touch",
            content=json.dumps({
                "phone": enrichment_data.lead.phone_number,
                "address": enrichment_data.lead.address,
                "cta_text": enrichment_data.sentiment_analysis.suggested_cta,
                "cta_secondary": "Call us for inquiries"
            }),
            styles={"section": "padding-large", "background": "dark", "text": "light"}
        )
        components.append(contact)

        return components

    async def _generate_html(self, components: List[WebComponent], enrichment_data: EnrichmentData) -> str:
        """Generate the complete HTML for the page"""

        # Generate HTML components
        component_html = []
        for comp in components:
            if comp.component_type == "hero":
                component_html.append(await self._generate_hero_html(comp))
            elif comp.component_type == "social_proof":
                component_html.append(await self._generate_social_proof_html(comp))
            elif comp.component_type == "features":
                component_html.append(await self._generate_features_html(comp))
            elif comp.component_type == "contact":
                component_html.append(await self._generate_contact_html(comp))

        # Wrap in HTML template
        html_template = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{enrichment_data.lead.business_name} - {enrichment_data.lead.category.title()}</title>
    <meta name="description" content="{self._create_meta_description(enrichment_data)}">
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family={enrichment_data.brand_guidelines.primary_font.replace(' ', '+')}:wght@400;600;700&display=swap" rel="stylesheet">
    <style>
        {{CUSTOM_CSS}}
    </style>
</head>
<body class="font-{enrichment_data.brand_guidelines.primary_font.lower()}">
    {''.join(component_html)}
    <script>{{CUSTOM_JS}}</script>
</body>
</html>
        """

        return html_template

    async def _generate_css(self, brand_guidelines) -> str:
        """Generate CSS for the page based on brand guidelines"""
        colors = brand_guidelines.color_palette

        css = f"""
:root {{
    --color-primary: {colors[0]};
    --color-secondary: {colors[1]};
    --color-accent: {colors[2]};
    --color-text: #1F2937;
    --color-light: #F9FAFB;
}}

body {{
    color: var(--color-text);
}}

.hero-section {{
    background: linear-gradient(135deg, var(--color-primary) 0%, var(--color-secondary) 100%);
    color: white;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
}}

.btn-primary {{
    background-color: var(--color-accent);
    color: white;
    padding: 12px 32px;
    border-radius: 8px;
    font-weight: 600;
    transition: transform 0.2s;
}}

.btn-primary:hover {{
    transform: translateY(-2px);
}}

.review-card {{
    background: white;
    padding: 24px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    transition: transform 0.2s;
}}

.review-card:hover {{
    transform: translateY(-4px);
}}

.feature-card {{
    background: var(--color-light);
    padding: 32px;
    border-radius: 12px;
    height: 100%;
}}

.contact-section {{
    background-color: var(--color-primary);
    color: white;
}}

.star {{
    color: #FFC107;
}}
        """

        return css

    async def _generate_js(self, components: List[WebComponent]) -> str:
        """Generate JavaScript for the page"""
        return """
// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        document.querySelector(this.getAttribute('href')).scrollIntoView({
            behavior: 'smooth'
        });
    });
});

// Add fade-in animation on scroll
const observerOptions = {
    threshold: 0.1,
    rootMargin: '0px 0px -50px 0px'
};

const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.style.opacity = '1';
            entry.target.style.transform = 'translateY(0)';
        }
    });
}, observerOptions);

document.querySelectorAll('section').forEach(section => {
    section.style.opacity = '0';
    section.style.transform = 'translateY(20px)';
    section.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
    observer.observe(section);
});
        """

    async def _generate_hero_html(self, component: WebComponent) -> str:
        """Generate hero section HTML"""
        data = json.loads(component.content)

        return f"""
<section class="hero-section">
    <div class="container mx-auto px-6 py-20">
        <h1 class="text-5xl md:text-6xl font-bold mb-6">{component.title}</h1>
        <p class="text-xl md:text-2xl mb-8 opacity-90">{data['tagline']}</p>
        <button class="btn-primary text-lg" onclick="scrollToContact()">
            {data['cta']}
        </button>
        <p class="mt-4 opacity-75">★ {data['business_category'].title()} • Your Trusted Local Choice</p>
    </div>
</section>
        """

    async def _generate_social_proof_html(self, component: WebComponent) -> str:
        """Generate social proof section HTML"""
        data = json.loads(component.content)
        stars = "★" * round(data['overall_rating'])

        reviews_html = ""
        for review in data['reviews']:
            stars = "★" * review['rating']
            reviews_html += f"""
            <div class="review-card">
                <div class="text-yellow-400 mb-2">{stars}</div>
                <p class="text-gray-600 mb-4">"{review['text']}"</p>
                <p class="font-semibold">- {review['author']}</p>
            </div>
            """

        return f"""
<section id="reviews" class="py-20 bg-gray-50">
    <div class="container mx-auto px-6">
        <h2 class="text-4xl font-bold text-center mb-4">{component.title}</h2>
        <div class="text-center mb-12">
            <div class="text-yellow-400 text-2xl mb-2">{'★' * round(data['overall_rating'])}</div>
            <p class="text-xl">{data['overall_rating']} out of 5 ({data['total_reviews']} reviews)</p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {reviews_html}
        </div>
    </div>
</section>
        """

    async def _generate_features_html(self, component: WebComponent) -> str:
        """Generate features section HTML"""
        data = json.loads(component.content)

        features_html = ""
        for feature in data['features']:
            features_html += f"""
            <div class="feature-card">
                <h3 class="text-xl font-semibold mb-3">{feature}</h3>
                <p class="text-gray-600">We're committed to providing {feature.lower()} for all our customers.</p>
            </div>
            """

        return f"""
<section id="features" class="py-20">
    <div class="container mx-auto px-6">
        <h2 class="text-4xl font-bold text-center mb-12">{component.title}</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {features_html}
        </div>
    </div>
</section>
        """

    async def _generate_contact_html(self, component: WebComponent) -> str:
        """Generate contact section HTML"""
        data = json.loads(component.content)

        return f"""
<section id="contact" class="contact-section py-20">
    <div class="container mx-auto px-6">
        <h2 class="text-4xl font-bold text-center mb-12">{component.title}</h2>
        <div class="max-w-2xl mx-auto text-center">
            <p class="text-xl mb-8">{data['address']}</p>
            <p class="text-2xl font-semibold mb-8">📞 {data['phone']}</p>
            <button class="btn-primary text-lg" onclick="window.location.href='tel:{data['phone'].replace('+', '').replace(' ', '')}'">
                {data['cta_secondary']}
            </button>
        </div>
    </div>
</section>
        """

    def _create_metadata(self, enrichment_data: EnrichmentData) -> LandingPageMetadata:
        """Create page metadata"""
        return LandingPageMetadata(
            page_title=f"{enrichment_data.lead.business_name} - {enrichment_data.lead.category.title()}",
            meta_description=self._create_meta_description(enrichment_data),
            favicon_url=None,
            tracking_code=None
        )

    def _create_meta_description(self, enrichment_data: EnrichmentData) -> str:
        """Create SEO meta description"""
        praises = enrichment_data.sentiment_analysis.common_praises[:2]
        return f"{enrichment_data.lead.business_name} is your trusted {enrichment_data.lead.category} in the area. Known for {', '.join(praises).lower()}. Call us at {enrichment_data.lead.phone_number}!"

    def _create_tagline(self, enrichment_data: EnrichmentData) -> str:
        """Create a compelling tagline for the business"""
        if "restaurant" in enrichment_data.lead.category.lower():
            return "Serving our community with passion and flavor"
        elif "service" in enrichment_data.lead.category.lower():
            return "Professional service you can trust"
        else:
            return "Your trusted local choice"

    def _extract_features(self, enrichment_data: EnrichmentData) -> List[str]:
        """Extract key features from enrichment data"""
        features = enrichment_data.sentiment_analysis.key_features.copy()

        # Ensure we have at least 3 features
        while len(features) < 3:
            default_features = {
                "restaurant": ["Quality Ingredients", "Expert Preparation", "Friendly Service"],
                "plumber": ["Expert Repairs", "Fast Response", "Fair Pricing"],
                "salon": ["Professional Stylists", "Quality Products", "Relaxing Experience"]
            }

            category = enrichment_data.lead.category.lower()
            for key, defaults in default_features.items():
                if key in category:
                    features.extend([f for f in defaults if f not in features])
                    break

        return features[:4]

    async def _deploy_page(
        self,
        html_code: str,
        css_code: str,
        js_code: str,
        business_name: str
    ) -> Optional[str]:
        """
        Deploy the page to Vercel or fallback method

        Returns:
            Deployed URL or None if deployment fails
        """
        # For now, save locally and return a placeholder
        # In production, this would integrate with Vercel API
        try:
            # Create a simple local file for testing
            html_final = html_code.replace("{CUSTOM_CSS}", css_code).replace("{CUSTOM_JS}", js_code)

            filename = f"{business_name.lower().replace(' ', '_')}.html"
            filepath = os.path.join(self.temp_dir, filename)

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html_final)

            # Return placeholder URL
            return f"https://preview-{business_name.lower().replace(' ', '-')}.vercel.app"

        except Exception as e:
            logger.error("Failed to deploy page", error=str(e))
            return None

    def cleanup(self):
        """Clean up temporary files"""
        try:
            if os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)
        except Exception as e:
            logger.warning("Failed to cleanup temp directory", error=str(e))