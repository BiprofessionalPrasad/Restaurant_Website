import os
from typing import Optional
from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    """Application settings"""

    # API Keys
    outscraper_api_key: str = Field(..., env="OUTSCRAPER_API_KEY")
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    vercel_token: Optional[str] = Field(None, env="VERCEL_TOKEN")
    resend_api_key: str = Field(..., env="RESEND_API_KEY")
    twilio_account_sid: str = Field(..., env="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str = Field(..., env="TWILIO_AUTH_TOKEN")
    hunter_api_key: Optional[str] = Field(None, env="HUNTER_API_KEY")

    # Configuration
    default_location: str = Field(default="New York, NY", env="DEFAULT_LOCATION")
    business_category: str = Field(default="restaurant", env="BUSINESS_CATEGORY")
    min_reviews: int = Field(default=5, env="MIN_REVIEWS")
    max_results_per_query: int = Field(default=20, env="MAX_RESULTS_PER_QUERY")

    # Email/SMS Settings
    sender_email: str = Field(..., env="SENDER_EMAIL")
    twilio_phone_number: str = Field(..., env="TWILIO_PHONE_NUMBER")

    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")

    # API Rate Limits
    outscraper_rate_limit: int = Field(default=10, description="Requests per minute")
    openai_rate_limit: int = Field(default=60, description="Requests per minute")
    vercel_rate_limit: int = Field(default=20, description="Requests per minute")

    # Retry Settings
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    retry_delay: float = Field(default=1.0, description="Initial retry delay in seconds")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()