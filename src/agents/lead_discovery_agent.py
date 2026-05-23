from typing import List, Optional, Dict, Any
import structlog
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool

from ..services.maps_scraper import MapsScraperService
from ..models.business_lead import BusinessLead, BusinessLeadList
from ..config.settings import settings

logger = structlog.get_logger(__name__)


class LeadDiscoveryAgent:
    """Agent for discovering business leads from Google Maps"""

    def __init__(self):
        self.scraper_service = MapsScraperService()
        self.system_prompt = self._create_system_prompt()

    def _create_system_prompt(self) -> str:
        """Create the system prompt for the agent"""
        return f"""
You are a Lead Discovery Agent specializing in finding local businesses without websites.
Your goal is to identify high-potential businesses that could benefit from having a professional web presence.

CRITERIA for qualifying businesses:
1. No existing website (website field is null or empty)
2. Has a valid phone number
3. Has at least {settings.min_reviews} reviews (ensures customer interest)
4. Website must not point to directory sites (yelp.com, facebook.com, etc.)

Your search strategy should:
- Focus on local service businesses that benefit from online presence
- Target business categories where customers typically search online
- Prioritize businesses with good ratings (4.0+) indicating quality service
- Look for businesses with visible customer pain points in reviews

When searching, use specific queries like:
- "restaurants [location]"
- "plumbers [location]"
- "dentists [location]"
- "salons [location]"

Return results in structured format with all required fields filled.
"""

    @tool
    async def search_businesses(
        self,
        query: str,
        location: Optional[str] = None,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Search for businesses on Google Maps that match our criteria

        Args:
            query: Type of business to search for (e.g., "restaurants", "plumbers")
            location: Geographic area to search in
            limit: Maximum number of results to return

        Returns:
            Dictionary with search results and metadata
        """
        try:
            location = location or settings.default_location
            limit = limit or settings.max_results_per_query

            logger.info("Searching for businesses", query=query, location=location)

            results = await self.scraper_service.search_businesses(
                query=query,
                location=location,
                limit=limit
            )

            return {
                "success": True,
                "data": results.dict(),
                "message": f"Found {len(results.leads)} qualified businesses"
            }

        except Exception as e:
            logger.error("Search failed", query=query, error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to search for businesses"
            }

    @tool
    async def analyze_search_results(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze search results to identify best prospects

        Args:
            results: Search results from the maps scraper

        Returns:
            Analysis of the results with recommendations
        """
        try:
            if not results.get("success"):
                return {"success": False, "error": "Invalid search results"}

            lead_data = results["data"]
            leads = lead_data.get("leads", [])

            # Analyze the leads
            analysis = {
                "total_leads": len(leads),
                "average_rating": sum(lead["rating"] for lead in leads) / len(leads) if leads else 0,
                "categories": {},
                "top_prospects": []
            }

            # Count by category
            for lead in leads:
                category = lead.get("category", "unknown")
                analysis["categories"][category] = analysis["categories"].get(category, 0) + 1

            # Identify top prospects (high rating, many reviews)
            sorted_leads = sorted(leads, key=lambda x: (x["rating"], x["review_count"]), reverse=True)
            analysis["top_prospects"] = sorted_leads[:5]

            # Provide recommendations
            recommendations = []
            if analysis["average_rating"] < 4.0:
                recommendations.append("Consider searching in different areas with higher-rated businesses")
            if len(leads) < 10:
                recommendations.append("Try different business categories or expand search radius")

            analysis["recommendations"] = recommendations

            return {
                "success": True,
                "analysis": analysis,
                "message": "Analysis completed successfully"
            }

        except Exception as e:
            logger.error("Analysis failed", error=str(e))
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to analyze results"
            }

    async def discover_leads(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None
    ) -> List[BusinessLead]:
        """
        Discover business leads using the agent

        Args:
            query: Business category to search
            location: Geographic location

        Returns:
            List of qualified business leads
        """
        # Create the agent with tools
        tools = [self.search_businesses, self.analyze_search_results]
        agent = create_react_agent(
            model="gpt-4o-mini",
            tools=tools,
            state_modifier=SystemMessage(content=self.system_prompt)
        )

        # Prepare the search message
        query = query or settings.business_category
        search_message = HumanMessage(
            content=f"""
Find high-quality business leads in {location or settings.default_location}.
Search for: {query}
Focus on businesses that meet all our criteria and would benefit from a website.
Return the top leads in structured format.
"""
        )

        try:
            # Execute the agent
            response = await agent.ainvoke({"messages": [search_message]})

            # Extract leads from response
            leads = []
            for message in response.get("messages", []):
                if hasattr(message, "content") and "leads" in str(message.content):
                    # Parse out the leads from the message
                    # This is simplified - in production you'd use structured output
                    pass

            # Fallback to direct search if agent doesn't return leads
            if not leads:
                search_results = await self.search_businesses(
                    query=query,
                    location=location
                )
                if search_results["success"]:
                    lead_list = BusinessLeadList(**search_results["data"])
                    leads = lead_list.leads

            return leads

        except Exception as e:
            logger.error("Agent discovery failed", error=str(e))
            # Fallback to direct search
            search_results = await self.search_businesses(
                query=query,
                location=location
            )
            if search_results["success"]:
                lead_list = BusinessLeadList(**search_results["data"])
                return lead_list.leads
            return []