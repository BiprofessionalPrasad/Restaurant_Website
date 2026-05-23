"""
Validation utilities for pipeline data
"""

from typing import Optional, List, Dict, Any
import re
from datetime import datetime

from ..models.business_lead import BusinessLead
from ..models.enrichment_data import EnrichmentData
from ..models.webpage_data import WebPageData
from ..models.outreach_message import OutreachMessage


def validate_lead(lead: BusinessLead) -> bool:
    """Validate a business lead"""
    if not lead:
        return False

    # Check required fields
    if not lead.name or not lead.phone:
        return False

    # Check rating
    if lead.rating < 0 or lead.rating > 5:
        return False

    # Check review count
    if lead.review_count < 0:
        return False

    # Validate phone format
    if not re.match(r'^\+?[\d\s\-\(\)]+$', lead.phone):
        return False

    # Check if website is truly missing (not just unlisted)
    if lead.website and lead.website not in ["", "null", None, "N/A"]:
        # Check if it's a directory listing
        directory_domains = [
            "yelp.com", "facebook.com", "instagram.com",
            "twitter.com", "linkedin.com", "tripadvisor.com"
        ]
        if any(domain in lead.website.lower() for domain in directory_domains):
            return True  # Directory listing, still valid lead
        else:
            return False  # Has actual website

    return True


def validate_enrichment(enrichment: Optional[EnrichmentData]) -> bool:
    """Validate enrichment data"""
    if not enrichment:
        return False

    # Check if we have at least some analysis
    if not enrichment.sentiment_analysis:
        return False

    # Validate sentiment analysis
    sentiment = enrichment.sentiment_analysis
    if not sentiment.common_praises and not sentiment.pain_points:
        return False

    # Check brand guidelines
    if not enrichment.brand_guidelines:
        return False

    # Validate color palette
    if not enrichment.brand_guidelines.color_palette:
        return False

    return True


def validate_webpage(webpage: Optional[WebPageData]) -> bool:
    """Validate webpage data"""
    if not webpage:
        return False

    # Check if we have HTML content
    if not webpage.html_content:
        return False

    # Check if URL is valid
    if not webpage.url:
        return False

    # Validate HTML has required sections
    html_lower = webpage.html_content.lower()
    required_sections = ["hero", "social proof", "features", "contact"]

    # At least 3 of 4 sections should be present
    sections_found = sum(1 for section in required_sections if section in html_lower)

    return sections_found >= 3


def validate_outreach(message: Optional[OutreachMessage]) -> bool:
    """Validate outreach message"""
    if not message:
        return False

    # Check if message was actually sent
    if not message.sent_at:
        return False

    # Check channel
    if message.channel not in ["email", "sms", "both"]:
        return False

    # Check message content
    if not message.subject and not message.body:
        return False

    return True


def validate_location(location: str) -> bool:
    """Validate location string"""
    if not location or len(location) < 2:
        return False

    # Allow city, state, or country names
    # Basic validation - should contain letters and spaces
    return bool(re.match(r'^[a-zA-Z\s,\-\.]+$', location))


def validate_query(query: str) -> bool:
    """Validate search query"""
    if not query or len(query) < 2:
        return False

    # Allow business type keywords
    # Basic validation - should contain letters and spaces
    return bool(re.match(r'^[a-zA-Z\s\&\-\.\']+$', query))


def validate_email(email: str) -> bool:
    """Validate email address"""
    if not email:
        return False

    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_phone(phone: str) -> bool:
    """Validate phone number"""
    if not phone:
        return False

    # Remove non-digit characters for validation
    digits_only = re.sub(r'\D', '', phone)

    # Check if we have at least 10 digits
    return len(digits_only) >= 10


def sanitize_business_name(name: str) -> str:
    """Sanitize business name for safe use"""
    if not name:
        return "Unknown Business"

    # Remove special characters, keep spaces and apostrophes
    sanitized = re.sub(r'[^\w\s\'\-\.]', '', name)

    # Ensure it's not empty after sanitization
    return sanitized if sanitized else "Unknown Business"


def validate_domain(url: str) -> bool:
    """Validate if URL has a valid domain"""
    if not url:
        return False

    # Extract domain from URL
    domain_match = re.search(r'https?://([^/]+)', url)
    if not domain_match:
        return False

    domain = domain_match.group(1)

    # Check if it's a local or internal address
    if domain.startswith(('localhost', '127.0.0.1', '0.0.0.0')):
        return False

    return True


def validate_configuration(config: Dict[str, Any]) -> List[str]:
    """Validate application configuration"""
    errors = []

    # Check required API keys
    required_keys = [
        'OUTSCRAPER_API_KEY',
        'OPENAI_API_KEY',
        'RESEND_API_KEY',
        'TWILIO_ACCOUNT_SID',
        'TWILIO_AUTH_TOKEN'
    ]

    for key in required_keys:
        if not config.get(key):
            errors.append(f"Missing required API key: {key}")

    # Check optional but recommended keys
    optional_keys = [
        'VERCEL_TOKEN',
        'HUNTER_API_KEY'
    ]

    for key in optional_keys:
        if not config.get(key):
            errors.append(f"Missing optional API key: {key}")

    return errors


def validate_batch_size(size: int) -> bool:
    """Validate batch processing size"""
    return isinstance(size, int) and 1 <= size <= 100


def validate_date_range(start_date: Optional[datetime], end_date: Optional[datetime]) -> bool:
    """Validate date range"""
    if not start_date and not end_date:
        return True

    if start_date and not end_date:
        return True

    if not start_date and end_date:
        return True

    return start_date < end_date  # type: ignore


def validate_pagination(page: int, per_page: int) -> bool:
    """Validate pagination parameters"""
    if not isinstance(page, int) or page < 1:
        return False

    if not isinstance(per_page, int) or per_page < 1 or per_page > 100:
        return False

    return True


def validate_export_format(format_type: str) -> bool:
    """Validate export format"""
    valid_formats = ['json', 'csv', 'xlsx', 'pdf']
    return format_type.lower() in valid_formats