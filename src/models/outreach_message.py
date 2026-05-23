from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from .webpage_data import WebPageData


class OutreachTemplate(BaseModel):
    """Model for an outreach message template"""
    subject: str = Field(..., description="Email subject line")
    greeting: str = Field(..., description="Personalized greeting")
    opening: str = Field(..., description="Opening hook")
    value_proposition: str = Field(..., description="Value proposition message")
    call_to_action: str = Field(..., description="Call to action text")
    closing: str = Field(..., description="Closing message")
    signature: str = Field(..., description="Email signature")


class OutreachMessage(BaseModel):
    """Model for a personalized outreach message"""
    recipient_email: Optional[str] = Field(None, description="Recipient email address")
    recipient_phone: Optional[str] = Field(None, description="Recipient phone number")
    delivery_method: Literal["email", "sms", "both"] = Field(..., description="How to send the message")
    message_content: str = Field(..., description="Complete message text")
    preview_url: str = Field(..., description="URL to the landing page preview")
    personalization_data: Dict[str, str] = Field(..., description="Data used for personalization")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class OutreachResult(BaseModel):
    """Model for outreach delivery results"""
    message: OutreachMessage = Field(..., description="The message that was sent")
    delivery_status: Literal["sent", "failed", "pending"] = Field(..., description="Delivery status")
    delivery_id: Optional[str] = Field(None, description="Provider-specific delivery ID")
    error_message: Optional[str] = Field(None, description="Error details if failed")
    sent_at: Optional[datetime] = Field(None, description="When the message was sent")
    opened_at: Optional[datetime] = Field(None, description="When email was opened (if tracked)")
    clicked_at: Optional[datetime] = Field(None, description="When preview link was clicked (if tracked)")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class OutreachCampaign(BaseModel):
    """Model for tracking an outreach campaign"""
    campaign_id: str = Field(..., description="Unique campaign identifier")
    business_name: str = Field(..., description="Target business name")
    webpage: WebPageData = Field(..., description="Generated webpage")
    outreach_results: List[OutreachResult] = Field(default_factory=list, description="All outreach attempts")
    campaign_status: Literal["active", "completed", "failed"] = Field(..., description="Campaign status")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Campaign creation date")
    completed_at: Optional[datetime] = Field(None, description="Campaign completion date")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }