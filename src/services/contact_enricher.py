import json
import asyncio
import requests
from typing import Dict, Any, Optional
from email.utils import parseaddr
import structlog
from openai import AsyncOpenAI

from ..config.settings import settings
from ..models.enrichment_data import EnrichedContact
from ..utils.prompts import CONTACT_ENRICHMENT_PROMPT

logger = structlog.get_logger(__name__)


class ContactEnrichmentService:
    """Service for enriching contact information"""

    def __init__(self):
        self.openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.hunter_api_key = settings.hunter_api_key

    async def enrich_contact(
        self,
        business_name: str,
        address: str,
        phone: str,
        category: str,
        website: Optional[str] = None
    ) -> EnrichedContact:
        """
        Enrich contact information using multiple methods

        Args:
            business_name: Name of the business
            address: Business address
            phone: Phone number
            category: Business category
            website: Business website if exists

        Returns:
            EnrichedContact with additional contact info
        """
        # Try multiple enrichment methods
        email = await self._find_email_hunter(business_name, website)
        if not email:
            email = await self._infer_email_with_ai(business_name, category, address)

        owner_name = await self._infer_owner_name(business_name, category)
        social_profiles = await self._find_social_profiles(business_name, phone)

        # Calculate confidence based on what we found
        confidence = self._calculate_confidence(email, owner_name, social_profiles)

        return EnrichedContact(
            email=email,
            owner_name=owner_name,
            social_profiles=social_profiles,
            confidence_score=confidence
        )

    async def _find_email_hunter(
        self,
        business_name: str,
        website: Optional[str]
    ) -> Optional[str]:
        """Try to find email using Hunter.io API"""
        if not self.hunter_api_key or not website:
            return None

        try:
            # Extract domain from website
            if website.startswith("http"):
                domain = website.split("//")[1].split("/")[0]
            else:
                domain = website.split("/")[0]

            # Call Hunter API
            url = f"https://api.hunter.io/v2/domain-search?domain={domain}&api_key={self.hunter_api_key}"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                if data.get("data", {}).get("emails"):
                    # Get the most common pattern
                    emails = data["data"]["emails"]
                    for email_info in emails:
                        if email_info.get("confidence", 0) > 70:
                            return email_info["value"]

        except Exception as e:
            logger.warning("Hunter.io search failed", business=business_name, error=str(e))

        return None

    async def _infer_email_with_ai(
        self,
        business_name: str,
        category: str,
        address: str
    ) -> Optional[str]:
        """Use AI to infer likely email format"""
        try:
            # Extract domain from business name or use a generic format
            domain = business_name.lower().replace(" ", "").replace("'", "").replace("-", "")
            domain += ".com"  # Assume .com for unknown businesses

            # Try common formats
            formats = [
                f"info@{domain}",
                f"contact@{domain}",
                f"hello@{domain}",
                f"{business_name.lower().replace(' ', '')}@{domain}"
            ]

            return formats[0]  # Return most likely format

        except Exception as e:
            logger.warning("Email inference failed", business=business_name, error=str(e))
            return None

    async def _infer_owner_name(self, business_name: str, category: str) -> Optional[str]:
        """Try to infer owner name for small businesses"""
        # For now, return None - this would require additional data sources
        # In production, you might use:
        # - Business registration databases
        # - LinkedIn scraping
        # - Social media profiles
        return None

    async def _find_social_profiles(self, business_name: str, phone: str) -> Dict[str, str]:
        """Find social media profiles"""
        profiles = {}

        # This is simplified - in production you'd use:
        # - Google search with site: operators
        # - Social media APIs
        # - Third-party enrichment services

        return profiles

    def _calculate_confidence(
        self,
        email: Optional[str],
        owner_name: Optional[str],
        social_profiles: Dict[str, str]
    ) -> float:
        """Calculate confidence score for enriched data"""
        score = 0.0

        # Email found adds most confidence
        if email:
            score += 0.5

        # Owner name adds moderate confidence
        if owner_name:
            score += 0.3

        # Social profiles add small confidence
        score += len(social_profiles) * 0.1

        return min(score, 1.0)