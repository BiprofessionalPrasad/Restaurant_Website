from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from .business_lead import BusinessLead


class Review(BaseModel):
    """Model for a Google Maps review"""
    author: str = Field(..., description="Name of the reviewer")
    rating: int = Field(..., ge=1, le=5, description="Review rating (1-5)")
    text: str = Field(..., description="Review text content")
    date: datetime = Field(..., description="Date of the review")
    helpful_count: Optional[int] = Field(None, description="Number of people who found this helpful")


class SentimentAnalysis(BaseModel):
    """Model for sentiment analysis results"""
    common_praises: List[str] = Field(..., description="List of common positive themes")
    pain_points: List[str] = Field(..., description="List of customer pain points")
    brand_personality: str = Field(..., description="Inferred brand personality (e.g., 'Warm/Rustic')")
    key_features: List[str] = Field(..., description="Key business features mentioned")
    suggested_cta: str = Field(..., description="Suggested call-to-action based on reviews")


class BrandGuidelines(BaseModel):
    """Model for brand design guidelines"""
    color_palette: List[str] = Field(..., description="3-color palette in hex format")
    brand_voice: str = Field(..., description="Brand voice style (e.g., 'Bold/Modern')")
    visual_style: str = Field(..., description="Visual style descriptor")
    primary_font: str = Field(default="Inter", description="Recommended primary font")


class EnrichedContact(BaseModel):
    """Model for enriched contact information"""
    email: Optional[str] = Field(None, description="Business email address")
    owner_name: Optional[str] = Field(None, description="Business owner name")
    social_profiles: Dict[str, str] = Field(default_factory=dict, description="Social media profile URLs")
    confidence_score: float = Field(..., ge=0, le=1, description="Confidence in contact accuracy")


class EnrichmentData(BaseModel):
    """Model for enriched business data"""
    lead: BusinessLead = Field(..., description="Original business lead")
    reviews: List[Review] = Field(..., description="Extracted reviews")
    sentiment_analysis: SentimentAnalysis = Field(..., description="AI-generated sentiment analysis")
    brand_guidelines: BrandGuidelines = Field(..., description="Brand design guidelines")
    enriched_contacts: EnrichedContact = Field(..., description="Additional contact information")
    processed_at: datetime = Field(default_factory=datetime.utcnow, description="When enrichment was completed")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }