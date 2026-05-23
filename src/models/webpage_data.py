from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from .enrichment_data import EnrichmentData


class WebComponent(BaseModel):
    """Model for a webpage component"""
    component_type: str = Field(..., description="Type of component (e.g., 'hero', 'testimonial')")
    title: Optional[str] = Field(None, description="Component title")
    content: str = Field(..., description="Component content or data")
    styles: Dict[str, Any] = Field(default_factory=dict, description="Component styling data")


class LandingPageMetadata(BaseModel):
    """Metadata for the generated landing page"""
    page_title: str = Field(..., description="HTML page title")
    meta_description: str = Field(..., description="SEO meta description")
    favicon_url: Optional[str] = Field(None, description="URL to favicon")
    tracking_code: Optional[str] = Field(None, description="Analytics tracking code")


class WebPageData(BaseModel):
    """Model for generated webpage data"""
    enrichment: EnrichmentData = Field(..., description="Enriched business data")
    landing_page_metadata: LandingPageMetadata = Field(..., description="Page metadata")
    components: List[WebComponent] = Field(..., description="Page components")
    html_code: str = Field(..., description="Complete HTML code for the page")
    css_code: str = Field(..., description="CSS styles for the page")
    js_code: Optional[str] = Field(None, description="JavaScript for the page")
    deployed_url: str = Field(..., description="URL where the page is deployed")
    deployment_method: str = Field(..., description="How the page was deployed (e.g., 'vercel', 'github')")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="When page was generated")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }