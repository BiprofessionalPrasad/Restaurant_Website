from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime


class BusinessLead(BaseModel):
    """Model for a business lead scraped from Google Maps"""
    id: str = Field(..., description="Unique identifier for the business")
    business_name: str = Field(..., description="Name of the business")
    category: str = Field(..., description="Business category (e.g., restaurant, plumber)")
    address: str = Field(..., description="Full address of the business")
    phone_number: str = Field(..., description="Phone number in E.164 format")
    rating: float = Field(..., ge=0, le=5, description="Google Maps rating (0-5)")
    review_count: int = Field(..., ge=0, description="Number of Google Maps reviews")
    google_maps_url: str = Field(..., description="URL to Google Maps listing")
    website: Optional[str] = Field(None, description="Business website URL if exists")

    @validator('phone_number')
    def validate_phone(cls, v):
        """Ensure phone number is in E.164 format"""
        if not v.startswith('+'):
            raise ValueError('Phone number must be in E.164 format (e.g., +1234567890)')
        return v

    @validator('review_count')
    def validate_reviews(cls, v):
        """Ensure minimum review count for quality leads"""
        if v < 5:
            raise ValueError('Business must have at least 5 reviews')
        return v

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class BusinessLeadList(BaseModel):
    """Container for multiple business leads"""
    leads: List[BusinessLead] = Field(default_factory=list, description="List of business leads")
    total_count: int = Field(..., description="Total number of leads")
    query_params: dict = Field(..., description="Parameters used for the search")
    scraped_at: datetime = Field(default_factory=datetime.utcnow, description="When leads were scraped")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }