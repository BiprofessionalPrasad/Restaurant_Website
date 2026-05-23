import asyncio
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime
import structlog
from resend import Resend
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException

from ..config.settings import settings
from ..models.outreach_message import OutreachMessage, OutreachResult
from ..utils.prompts import OUTREACH_EMAIL_PROMPT

logger = structlog.get_logger(__name__)


class OutreachService:
    """Service for handling email and SMS outreach"""

    def __init__(self):
        self.resend = Resend(api_key=settings.resend_api_key)
        self.twilio_client = Client(
            settings.twilio_account_sid,
            settings.twilio_auth_token
        )
        self.sender_email = settings.sender_email
        self.twilio_phone = settings.twilio_phone_number

    async def send_outreach(
        self,
        message: OutreachMessage,
        delivery_method: Optional[Literal["email", "sms", "both"]] = None
    ) -> List[OutreachResult]:
        """
        Send outreach message via specified channels

        Args:
            message: Outreach message to send
            delivery_method: How to send (email, sms, or both)

        Returns:
            List of delivery results
        """
        results = []

        method = delivery_method or message.delivery_method
        logger.info(
            "Sending outreach",
            business=message.personalization_data.get("business_name", "Unknown"),
            method=method
        )

        if method in ["email", "both"] and message.recipient_email:
            email_result = await self._send_email(message)
            results.append(email_result)

        if method in ["sms", "both"] and message.recipient_phone:
            sms_result = await self._send_sms(message)
            results.append(sms_result)

        if not results:
            logger.warning(
                "No delivery methods available",
                has_email=bool(message.recipient_email),
                has_phone=bool(message.recipient_phone)
            )
            # Create a failed result
            results.append(OutreachResult(
                message=message,
                delivery_status="failed",
                error_message="No valid contact information available"
            ))

        return results

    async def _send_email(self, message: OutreachMessage) -> OutreachResult:
        """Send email using Resend"""
        try:
            # Parse message content to extract subject and body
            email_parts = self._parse_email_content(message.message_content)

            params = {
                "from": f"Web Preview <{self.sender_email}>",
                "to": [message.recipient_email],
                "subject": email_parts["subject"],
                "html": email_parts["html_body"],
                "text": email_parts["text_body"],
                "reply_to": self.sender_email
            }

            # Send the email
            result = self.resend.emails.send(params)

            logger.info(
                "Email sent successfully",
                to=message.recipient_email,
                id=result.get("id")
            )

            return OutreachResult(
                message=message,
                delivery_status="sent",
                delivery_id=result.get("id"),
                sent_at=datetime.utcnow()
            )

        except Exception as e:
            logger.error(
                "Failed to send email",
                to=message.recipient_email,
                error=str(e)
            )

            return OutreachResult(
                message=message,
                delivery_status="failed",
                error_message=str(e)
            )

    async def _send_sms(self, message: OutreachMessage) -> OutreachResult:
        """Send SMS using Twilio"""
        try:
            # Create SMS content (shorter version of message)
            sms_content = self._create_sms_content(message)

            message_obj = self.twilio_client.messages.create(
                body=sms_content,
                from_=self.twilio_phone,
                to=message.recipient_phone
            )

            logger.info(
                "SMS sent successfully",
                to=message.recipient_phone,
                sid=message_obj.sid
            )

            return OutreachResult(
                message=message,
                delivery_status="sent",
                delivery_id=message_obj.sid,
                sent_at=datetime.utcnow()
            )

        except TwilioRestException as e:
            logger.error(
                "Failed to send SMS",
                to=message.recipient_phone,
                error=str(e)
            )

            return OutreachResult(
                message=message,
                delivery_status="failed",
                error_message=str(e)
            )

    def _parse_email_content(self, content: str) -> Dict[str, str]:
        """Parse message content into email parts"""
        lines = content.split('\n')
        subject = "A Special Invitation for Your Business"

        # Try to extract subject from content
        for i, line in enumerate(lines):
            if line.lower().startswith("subject:"):
                subject = line.replace("Subject:", "").strip()
                body = '\n'.join(lines[i+1:])
                break
        else:
            body = content

        # Create HTML version
        html_body = self._create_html_email(body)

        return {
            "subject": subject,
            "text_body": body,
            "html_body": html_body
        }

    def _create_html_email(self, text_body: str) -> str:
        """Convert text email to HTML"""
        # Simple conversion - replace line breaks with <br>
        html_body = text_body.replace('\n', '<br>\n')

        # Wrap in basic HTML structure
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Business Proposal</title>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .button {{
            display: inline-block;
            padding: 12px 30px;
            background-color: #3B82F6;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            margin: 20px 0;
        }}
        .footer {{ margin-top: 40px; padding-top: 20px; border-top: 1px solid #eee; font-size: 14px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        {html_body}
        <div class="footer">
            <p>This message was sent because we believe your business could benefit from a professional online presence.</p>
            <p>If you'd like to be removed from future communications, please reply to this email.</p>
        </div>
    </div>
</body>
</html>
        """

        return html

    def _create_sms_content(self, message: OutreachMessage) -> str:
        """Create SMS-friendly content"""
        data = message.personalization_data

        sms = f"""Hi {data.get('business_name')}! Congrats on your {data.get('rating', 'great')} Google rating! We noticed you don't have a website, so we built a free preview for you: {message.preview_url}.

Would love to show you more - reply INTERESTED to learn more!"""

        # Check length and truncate if needed (SMS limit is 160 characters)
        if len(sms) > 160:
            # Create a shorter version
            sms = f"""Hi {data.get('business_name')}! Congrats on your Google rating! We built a free website preview: {message.preview_url}. Reply INTERESTED to see more."""

        return sms

    async def create_personalized_message(
        self,
        business_name: str,
        rating: float,
        review_count: int,
        category: str,
        phone: str,
        preview_url: str,
        praises: List[str],
        pain_points: List[str],
        suggested_cta: str
    ) -> OutreachMessage:
        """
        Create a personalized outreach message

        Args:
            Various business and analysis data

        Returns:
            Personalized OutreachMessage
        """
        # Create message content
        message_content = self._create_message_content(
            business_name=business_name,
            rating=rating,
            review_count=review_count,
            category=category,
            phone=phone,
            preview_url=preview_url,
            praises=praises,
            pain_points=pain_points,
            suggested_cta=suggested_cta
        )

        # Create personalization data
        personalization = {
            "business_name": business_name,
            "rating": rating,
            "category": category,
            "phone": phone,
            "preview_url": preview_url
        }

        # Create the message object
        message = OutreachMessage(
            recipient_email=None,  # Will be filled by enrichment data
            recipient_phone=phone,
            delivery_method="email",  # Default to email
            message_content=message_content,
            preview_url=preview_url,
            personalization_data=personalization
        )

        return message

    def _create_message_content(
        self,
        business_name: str,
        rating: float,
        review_count: int,
        category: str,
        phone: str,
        preview_url: str,
        praises: List[str],
        pain_points: List[str],
        suggested_cta: str
    ) -> str:
        """Create personalized outreach message content"""

        subject = f"A Free Website Preview for {business_name}"

        body = f"""Subject: {subject}

Dear {business_name} Team,

Congratulations on maintaining an impressive {rating}-star rating on Google Maps with {review_count} customer reviews! We've been following local {category}s in the area, and your commitment to {', '.join(praises[:2]).lower()} really stands out.

While researching your business, we noticed something interesting - many of your customers are mentioning:
{', '.join(pain_points[:2])}

This presents a significant opportunity for you. Customers are actively looking for your services online, but without a professional website, you might be missing out on valuable business.

That's why we went ahead and created something special for you - a complimentary, professional landing page that showcases your excellent reputation and addresses your customers' needs. You can view it right now:

{preview_url}

This isn't just a template - we've designed it specifically for {business_name} using insights from your actual customer reviews. The page highlights what makes you special and makes it easy for customers to contact you.

Would you be open to a quick 10-minute call next week? We'd love to:
- Walk you through your custom landing page
- Discuss how it could help attract more customers
- Answer any questions about digital presence

There's no obligation whatsoever. We created this because we believe great local businesses like yours deserve to shine online.

Simply reply to this email, or give me a call at {phone} if you're interested.

Looking forward to potentially working together,

Best regards,
[Your Name]
Digital Solutions Consultant
{phone}

P.S. Your preview page will be available for the next 7 days. Don't miss this opportunity to see what's possible for your business online!"""

        return body