"""Utilities for tracking outreach campaigns and analytics"""

import json
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pathlib import Path
import structlog

logger = structlog.get_logger(__name__)


class CampaignTracker:
    """Simple campaign tracking system"""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.tracking_file = self.data_dir / "campaigns.json"

    def track_campaign(self, campaign_id: str, data: Dict[str, Any]):
        """Track a campaign event"""
        try:
            # Load existing data
            campaigns = self._load_campaigns()

            # Add or update campaign
            campaigns[campaign_id] = {
                **data,
                "last_updated": datetime.utcnow().isoformat()
            }

            # Save back
            self._save_campaigns(campaigns)

        except Exception as e:
            logger.error("Failed to track campaign", campaign_id=campaign_id, error=str(e))

    def get_campaign(self, campaign_id: str) -> Optional[Dict[str, Any]]:
        """Get campaign data"""
        campaigns = self._load_campaigns()
        return campaigns.get(campaign_id)

    def update_campaign_status(self, campaign_id: str, status: str, metadata: Optional[Dict] = None):
        """Update campaign status"""
        campaign = self.get_campaign(campaign_id)
        if campaign:
            campaign["status"] = status
            campaign["status_updated"] = datetime.utcnow().isoformat()
            if metadata:
                campaign.update(metadata)
            self.track_campaign(campaign_id, campaign)

    def get_campaign_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get campaign statistics"""
        campaigns = self._load_campaigns()
        cutoff = datetime.utcnow() - timedelta(days=days)

        stats = {
            "total_campaigns": 0,
            "sent": 0,
            "delivered": 0,
            "opened": 0,
            "clicked": 0,
            "replied": 0,
            "conversion_rate": 0.0,
            "by_category": {},
            "by_status": {}
        }

        for campaign in campaigns.values():
            campaign_date = datetime.fromisoformat(campaign.get("created_at", "2024-01-01"))
            if campaign_date < cutoff:
                continue

            stats["total_campaigns"] += 1

            # Update status breakdown
            status = campaign.get("status", "unknown")
            stats["by_status"][status] = stats["by_status"].get(status, 0) + 1

            # Update delivery stats
            if campaign.get("delivery_status") == "sent":
                stats["sent"] += 1
            if campaign.get("delivered"):
                stats["delivered"] += 1
            if campaign.get("opened"):
                stats["opened"] += 1
            if campaign.get("clicked"):
                stats["clicked"] += 1
            if campaign.get("replied"):
                stats["replied"] += 1

            # Category breakdown
            category = campaign.get("category", "unknown")
            if category not in stats["by_category"]:
                stats["by_category"][category] = {"sent": 0, "replied": 0}
            stats["by_category"][category]["sent"] += 1
            if campaign.get("replied"):
                stats["by_category"][category]["replied"] += 1

        # Calculate conversion rate
        if stats["sent"] > 0:
            stats["conversion_rate"] = (stats["replied"] / stats["sent"]) * 100

        return stats

    def _load_campaigns(self) -> Dict[str, Any]:
        """Load campaigns from file"""
        try:
            if self.tracking_file.exists():
                with open(self.tracking_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning("Failed to load campaigns", error=str(e))
        return {}

    def _save_campaigns(self, campaigns: Dict[str, Any]):
        """Save campaigns to file"""
        try:
            with open(self.tracking_file, 'w') as f:
                json.dump(campaigns, f, indent=2)
        except Exception as e:
            logger.error("Failed to save campaigns", error=str(e))


def create_tracking_pixel(campaign_id: str) -> str:
    """Create a tracking pixel URL for email opens"""
    # In a real implementation, this would point to your tracking server
    return f"https://api.yourdomain.com/track/open/{campaign_id}/pixel.png"


def create_tracking_link(url: str, campaign_id: str) -> str:
    """Create a tracking link for clicks"""
    # In a real implementation, this would go through your redirect server
    return f"https://api.yourdomain.com/track/click/{campaign_id}?url={url}"


def generate_short_url(long_url: str) -> str:
    """Generate a short URL for tracking"""
    # In a real implementation, you might use bit.ly or your own shortener
    # For now, just return the original
    return long_url