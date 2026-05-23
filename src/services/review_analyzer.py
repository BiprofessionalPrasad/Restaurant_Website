import json
import asyncio
from typing import List, Dict, Any, Optional
from langdetect import detect
import structlog
from openai import AsyncOpenAI

from ..config.settings import settings
from ..models.enrichment_data import Review, SentimentAnalysis, BrandGuidelines
from ..utils.prompts import SENTIMENT_ANALYSIS_PROMPT, BRAND_GUIDELINES_PROMPT, CONTACT_ENRICHMENT_PROMPT

logger = structlog.get_logger(__name__)


class ReviewAnalysisService:
    """Service for analyzing reviews and extracting business insights"""

    def __init__(self):
        self.openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.last_request_time = 0
        self.request_interval = 60 / settings.openai_rate_limit

    async def _rate_limit(self):
        """Implement rate limiting for OpenAI API"""
        elapsed = asyncio.get_event_loop().time() - self.last_request_time
        if elapsed < self.request_interval:
            await asyncio.sleep(self.request_interval - elapsed)
        self.last_request_time = asyncio.get_event_loop().time()

    async def analyze_reviews(
        self,
        reviews_data: List[Dict[str, Any]],
        business_name: str,
        category: str
    ) -> SentimentAnalysis:
        """
        Analyze reviews using AI to extract insights

        Args:
            reviews_data: Raw review data from Google Maps
            business_name: Name of the business
            category: Business category

        Returns:
            SentimentAnalysis with extracted insights
        """
        await self._rate_limit()

        # Filter and format reviews
        english_reviews = self._filter_english_reviews(reviews_data)
        review_text = self._format_reviews_for_analysis(english_reviews)

        if not review_text:
            # Return default analysis if no reviews
            return SentimentAnalysis(
                common_praises=["Good service"],
                pain_points=["Limited online presence"],
                brand_personality="Professional/Formal",
                key_features=[f"Quality {category} services"],
                suggested_cta="Contact Us"
            )

        try:
            # Prepare prompt
            prompt = SENTIMENT_ANALYSIS_PROMPT.format(
                business_name=business_name,
                category=category,
                reviews=review_text
            )

            # Call OpenAI
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a business analysis expert. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )

            # Parse response
            analysis_data = json.loads(response.choices[0].message.content)
            return SentimentAnalysis(**analysis_data)

        except Exception as e:
            logger.error("Failed to analyze reviews", business=business_name, error=str(e))
            # Return default analysis
            return SentimentAnalysis(
                common_praises=["Quality service"],
                pain_points=["No online presence"],
                brand_personality="Professional/Formal",
                key_features=[f"Professional {category}"],
                suggested_cta="Get in Touch"
            )

    async def create_brand_guidelines(
        self,
        business_name: str,
        category: str,
        brand_personality: str,
        key_features: List[str]
    ) -> BrandGuidelines:
        """
        Create brand design guidelines based on business analysis

        Args:
            business_name: Name of the business
            category: Business category
            brand_personality: Determined brand personality
            key_features: Key business features

        Returns:
            BrandGuidelines with design recommendations
        """
        await self._rate_limit()

        try:
            # Prepare prompt
            prompt = BRAND_GUIDELINES_PROMPT.format(
                business_name=business_name,
                category=category,
                brand_personality=brand_personality,
                key_features=", ".join(key_features)
            )

            # Call OpenAI
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a brand design expert. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                response_format={"type": "json_object"}
            )

            # Parse response
            guidelines_data = json.loads(response.choices[0].message.content)
            return BrandGuidelines(**guidelines_data)

        except Exception as e:
            logger.error("Failed to create brand guidelines", business=business_name, error=str(e))
            # Return default guidelines
            return BrandGuidelines(
                color_palette=["#1F2937", "#6B7280", "#EF4444"],
                brand_voice="Professional and friendly",
                visual_style="Clean and modern",
                primary_font="Inter"
            )

    def _filter_english_reviews(self, reviews: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter out non-English reviews"""
        english_reviews = []
        for review in reviews:
            text = review.get("text", "").strip()
            if text and len(text) > 10:  # Skip very short reviews
                try:
                    lang = detect(text)
                    if lang == "en":
                        english_reviews.append(review)
                except:
                    # If detection fails, assume it's English
                    english_reviews.append(review)
        return english_reviews

    def _format_reviews_for_analysis(self, reviews: List[Dict[str, Any]]) -> str:
        """Format reviews into a single string for analysis"""
        if not reviews:
            return ""

        formatted_reviews = []
        for i, review in enumerate(reviews[:20], 1):  # Limit to 20 reviews
            rating = review.get("rating", 0)
            text = review.get("text", "").strip()
            if text:
                formatted_reviews.append(f"{i}. Rating: {rating}/5 - {text}")

        return "\n".join(formatted_reviews)

    def convert_to_review_models(self, reviews_data: List[Dict[str, Any]]) -> List[Review]:
        """Convert raw review data to Review models"""
        reviews = []
        for review_data in reviews_data:
            try:
                review = Review(
                    author=review_data.get("author", "Anonymous"),
                    rating=review_data.get("rating", 5),
                    text=review_data.get("text", ""),
                    date=review_data.get("date", "2023-01-01"),
                    helpful_count=review_data.get("helpful", None)
                )
                reviews.append(review)
            except Exception as e:
                logger.warning("Failed to parse review", error=str(e))
                continue
        return reviews