import asyncio
import time
from typing import List, Optional, Dict, Any
from outscraper import Outscraper
import requests
import structlog

from ..config.settings import settings
from ..models.business_lead import BusinessLead, BusinessLeadList

logger = structlog.get_logger(__name__)


class MapsScraperService:
    """Service for scraping Google Maps data using Outscraper API"""

    def __init__(self):
        self.client = Outscraper(api_key=settings.outscraper_api_key)
        self.last_request_time = 0
        self.request_interval = 60 / settings.outscraper_rate_limit  # Convert rate limit to interval

    async def _rate_limit(self):
        """Implement rate limiting for API requests"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.request_interval:
            await asyncio.sleep(self.request_interval - elapsed)
        self.last_request_time = time.time()

    def _is_directory_website(self, website: str) -> bool:
        """Check if website points to a directory rather than business website"""
        directory_domains = [
            "yelp.com",
            "facebook.com",
            "instagram.com",
            "twitter.com",
            "linkedin.com",
            "tripadvisor.com",
            "yellowpages.com",
            "bbb.org"
        ]
        return any(domain in website.lower() for domain in directory_domains)

    async def search_businesses(
        self,
        query: str,
        location: Optional[str] = None,
        limit: Optional[int] = None
    ) -> BusinessLeadList:
        """
        Search for businesses on Google Maps

        Args:
            query: Search query (e.g., "restaurants")
            location: Geographic location for search
            limit: Maximum number of results

        Returns:
            BusinessLeadList with scraped business data
        """
        await self._rate_limit()

        location = location or settings.default_location
        limit = limit or settings.max_results_per_query

        logger.info("Searching Google Maps", query=query, location=location, limit=limit)

        try:
            # Search Google Maps
            results = self.client.google_maps_search(
                query=f"{query} {location}",
                limit=limit,
                language="en",
                region="us"
            )

            # Process and filter results
            filtered_leads = []
            for result in results:
                if self._is_valid_lead(result):
                    lead = self._convert_to_lead(result)
                    filtered_leads.append(lead)

            logger.info("Found valid leads", count=len(filtered_leads), total_searched=len(results))

            return BusinessLeadList(
                leads=filtered_leads,
                total_count=len(filtered_leads),
                query_params={
                    "query": query,
                    "location": location,
                    "limit": limit
                }
            )

        except Exception as e:
            logger.error("Failed to scrape Google Maps", error=str(e))
            raise

    def _is_valid_lead(self, result: Dict[str, Any]) -> bool:
        """Check if a business result meets our criteria"""
        # Must have phone number
        if not result.get("phone"):
            return False

        # Must have minimum reviews
        if result.get("reviews_count", 0) < settings.min_reviews:
            return False

        # Website must be null or not a directory
        website = result.get("site", None)
        if website:
            if self._is_directory_website(website):
                return False

        return True

    def _convert_to_lead(self, result: Dict[str, Any]) -> BusinessLead:
        """Convert API result to BusinessLead model"""
        # Generate ID from place_id or create one
        business_id = result.get("place_id", f"biz_{hash(result['title'])}_{hash(result['address'])}")

        return BusinessLead(
            id=business_id,
            business_name=result["title"],
            category=result.get("category", "unknown"),
            address=result.get("address", ""),
            phone_number=self._format_phone(result["phone"]),
            rating=result.get("rating", 0),
            review_count=result.get("reviews_count", 0),
            google_maps_url=result.get("place_id", ""),
            website=result.get("site", None)
        )

    def _format_phone(self, phone: str) -> str:
        """Format phone number to E.164 format"""
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone))

        # Assume US number if no country code
        if len(digits) == 10:
            return f"+1{digits}"
        elif len(digits) == 11 and digits[0] == '1':
            return f"+{digits}"

        # Return original if can't parse
        return phone

    async def get_business_reviews(self, place_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get reviews for a specific business

        Args:
            place_id: Google Maps place ID
            limit: Maximum number of reviews to fetch

        Returns:
            List of review data
        """
        await self._rate_limit()

        try:
            reviews = self.client.google_maps_reviews(
                place_id=place_id,
                limit=limit,
                language="en"
            )
            return reviews
        except Exception as e:
            logger.error("Failed to get reviews", place_id=place_id, error=str(e))
            raise