from typing import Dict, Any, List, Optional, TypedDict
from dataclasses import dataclass
import asyncio
import logging
from datetime import datetime
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_core.messages import HumanMessage, AIMessage

from ..agents.lead_discovery_agent import LeadDiscoveryAgent
from ..agents.data_enrichment_agent import DataEnrichmentAgent
from ..agents.design_agent import DesignAgent
from ..agents.outreach_agent import OutreachAgent
from ..models.business_lead import BusinessLead
from ..models.enrichment_data import EnrichmentData
from ..models.webpage_data import WebPageData
from ..models.outreach_message import OutreachMessage, OutreachCampaign
from ..config.settings import get_settings

logger = logging.getLogger(__name__)


class PipelineState(TypedDict):
    """State for the pipeline workflow"""
    # Initial inputs
    query: str
    location: Optional[str]
    business_count: Optional[int]
    delivery_method: Optional[str]

    # Phase 1: Lead Discovery
    leads: List[BusinessLead]
    selected_lead: Optional[BusinessLead]

    # Phase 2: Data Enrichment
    enrichment_data: Optional[EnrichmentData]

    # Phase 3: Web Design
    webpage_data: Optional[WebPageData]

    # Phase 4: Outreach
    outreach_campaign: Optional[OutreachCampaign]

    # Results
    final_results: Dict[str, Any]
    errors: List[str]
    current_phase: str


class PipelineOrchestrator:
    """Orchestrates the 4-agent pipeline using LangGraph"""

    def __init__(self):
        self.settings = get_settings()
        self.lead_discovery_agent = LeadDiscoveryAgent()
        self.data_enrichment_agent = DataEnrichmentAgent()
        self.design_agent = DesignAgent()
        self.outreach_agent = OutreachAgent()
        self.graph = self._create_workflow_graph()

    def _create_workflow_graph(self) -> StateGraph:
        """Create the LangGraph workflow"""
        # Create the graph
        workflow = StateGraph(PipelineState)

        # Add nodes for each phase
        workflow.add_node("start", self._start_pipeline)
        workflow.add_node("discover_leads", self._discover_leads)
        workflow.add_node("select_lead", self._select_lead)
        workflow.add_node("enrich_data", self._enrich_data)
        workflow.add_node("design_webpage", self._design_webpage)
        workflow.add_node("execute_outreach", self._execute_outreach)
        workflow.add_node("compile_results", self._compile_results)

        # Add edges to define the flow
        workflow.set_entry_point("start")
        workflow.add_edge("start", "discover_leads")
        workflow.add_edge("discover_leads", "select_lead")
        workflow.add_edge("select_lead", "enrich_data")
        workflow.add_edge("enrich_data", "design_webpage")
        workflow.add_edge("design_webpage", "execute_outreach")
        workflow.add_edge("execute_outreach", "compile_results")
        workflow.add_edge("compile_results", END)

        # Add conditional edges for error handling
        workflow.add_conditional_edges(
            "discover_leads",
            self._check_leads_phase,
            {
                "continue": "select_lead",
                "error": "compile_results"
            }
        )
        workflow.add_conditional_edges(
            "enrich_data",
            self._check_enrichment_phase,
            {
                "continue": "design_webpage",
                "error": "design_webpage"  # Continue with basic webpage
            }
        )

        return workflow.compile()

    async def _start_pipeline(self, state: PipelineState) -> PipelineState:
        """Initialize the pipeline"""
        logger.info("Starting pipeline", query=state.get("query"))

        state["current_phase"] = "initialization"
        state["errors"] = []
        state["final_results"] = {}

        return state

    async def _discover_leads(self, state: PipelineState) -> PipelineState:
        """Phase 1: Discover business leads"""
        logger.info("Phase 1: Discovering leads", query=state["query"])

        state["current_phase"] = "lead_discovery"

        try:
            # Discover leads
            leads = await self.lead_discovery_agent.discover_leads(
                query=state["query"],
                location=state.get("location")
            )

            state["leads"] = leads
            logger.info(f"Found {len(leads)} leads")

            return state

        except Exception as e:
            error_msg = f"Lead discovery failed: {str(e)}"
            logger.error(error_msg)
            state["errors"].append(error_msg)
            return state

    async def _select_lead(self, state: PipelineState) -> PipelineState:
        """Select the best lead from discovered leads"""
        leads = state["leads"]

        if not leads:
            state["errors"].append("No leads found")
            return state

        # Select the lead with highest rating
        state["selected_lead"] = max(leads, key=lambda x: x.rating)
        logger.info(
            "Selected lead",
            business=state["selected_lead"].business_name,
            rating=state["selected_lead"].rating
        )

        return state

    async def _enrich_data(self, state: PipelineState) -> PipelineState:
        """Phase 2: Enrich business data"""
        if not state["selected_lead"]:
            state["errors"].append("No lead selected for enrichment")
            return state

        logger.info(
            "Phase 2: Enriching data",
            business=state["selected_lead"].business_name
        )

        state["current_phase"] = "data_enrichment"

        try:
            # Enrich the selected lead
            enrichment_data = await self.data_enrichment_agent.enrich_business_data(
                lead=state["selected_lead"]
            )

            state["enrichment_data"] = enrichment_data
            logger.info(
                "Data enriched",
                reviews=len(enrichment_data.reviews),
                confidence=enrichment_data.enriched_contacts.confidence_score
            )

            return state

        except Exception as e:
            error_msg = f"Data enrichment failed: {str(e)}"
            logger.error(error_msg)
            state["errors"].append(error_msg)
            return state

    async def _design_webpage(self, state: PipelineState) -> PipelineState:
        """Phase 3: Design the landing page"""
        enrichment_data = state.get("enrichment_data")

        if not enrichment_data:
            # Create minimal enrichment if we don't have it
            from ..models.enrichment_data import EnrichmentData, SentimentAnalysis, BrandGuidelines
            from datetime import datetime

            default_enrichment = EnrichmentData(
                lead=state["selected_lead"],
                reviews=[],
                sentiment_analysis=SentimentAnalysis(
                    common_praises=["Quality service"],
                    pain_points=["No online presence"],
                    brand_personality="Professional",
                    key_features=["Professional service"],
                    suggested_cta="Contact Us"
                ),
                brand_guidelines=BrandGuidelines(
                    color_palette=["#1F2937", "#6B7280", "#3B82F6"],
                    brand_voice="Professional and friendly",
                    visual_style="Clean and modern",
                    primary_font="Inter"
                ),
                enriched_contacts={
                    "email": None,
                    "owner_name": None,
                    "social_profiles": {},
                    "confidence_score": 0.0
                }
            )
            enrichment_data = default_enrichment

        logger.info(
            "Phase 3: Designing webpage",
            business=enrichment_data.lead.business_name
        )

        state["current_phase"] = "web_design"

        try:
            # Generate the webpage
            webpage_data = await self.design_agent.generate_landing_page(
                enrichment_data=enrichment_data
            )

            state["webpage_data"] = webpage_data
            logger.info(
                "Webpage generated",
                url=webpage_data.deployed_url,
                components=len(webpage_data.components)
            )

            return state

        except Exception as e:
            error_msg = f"Web design failed: {str(e)}"
            logger.error(error_msg)
            state["errors"].append(error_msg)
            return state

    async def _execute_outreach(self, state: PipelineState) -> PipelineState:
        """Phase 4: Execute outreach campaign"""
        if not state["webpage_data"] or not state["enrichment_data"]:
            state["errors"].append("Missing data for outreach")
            return state

        logger.info(
            "Phase 4: Executing outreach",
            business=state["enrichment_data"].lead.business_name
        )

        state["current_phase"] = "outreach"

        try:
            # Execute outreach
            campaign = await self.outreach_agent.execute_outreach(
                webpage_data=state["webpage_data"],
                enrichment_data=state["enrichment_data"],
                delivery_method=state.get("delivery_method")
            )

            state["outreach_campaign"] = campaign
            logger.info(
                "Outreach completed",
                status=campaign.campaign_status,
                messages_sent=len(campaign.outreach_results)
            )

            return state

        except Exception as e:
            error_msg = f"Outreach failed: {str(e)}"
            logger.error(error_msg)
            state["errors"].append(error_msg)
            return state

    async def _compile_results(self, state: PipelineState) -> PipelineState:
        """Compile final results"""
        logger.info("Compiling final results")

        state["current_phase"] = "completed"

        # Compile results
        results = {
            "pipeline_status": "completed" if not state["errors"] else "completed_with_errors",
            "business_name": state["selected_lead"].business_name if state["selected_lead"] else None,
            "preview_url": state["webpage_data"].deployed_url if state["webpage_data"] else None,
            "outreach_status": state["outreach_campaign"].campaign_status if state["outreach_campaign"] else "failed",
            "errors": state["errors"],
            "phases_completed": {
                "lead_discovery": bool(state["leads"]),
                "data_enrichment": bool(state["enrichment_data"]),
                "web_design": bool(state["webpage_data"]),
                "outreach": bool(state["outreach_campaign"])
            }
        }

        state["final_results"] = results

        logger.info(
            "Pipeline completed",
            status=results["pipeline_status"],
            errors=len(state["errors"])
        )

        return state

    # Conditional edge checkers
    def _check_leads_phase(self, state: PipelineState) -> str:
        """Check if lead discovery succeeded"""
        return "continue" if state.get("leads") else "error"

    def _check_enrichment_phase(self, state: PipelineState) -> str:
        """Check if enrichment succeeded"""
        return "continue" if state.get("enrichment_data") else "error"

    async def run_pipeline(
        self,
        query: str,
        location: Optional[str] = None,
        business_count: Optional[int] = None,
        delivery_method: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Run the complete pipeline

        Args:
            query: Business category to search for
            location: Geographic location
            business_count: Number of businesses to find
            delivery_method: Outreach delivery method

        Returns:
            Pipeline results
        """
        # Initialize state
        initial_state = PipelineState(
            query=query,
            location=location or self.settings.default_location,
            business_count=business_count or 1,
            delivery_method=delivery_method,
            leads=[],
            selected_lead=None,
            enrichment_data=None,
            webpage_data=None,
            outreach_campaign=None,
            final_results={},
            errors=[],
            current_phase=""
        )

        try:
            # Run the workflow
            final_state = await self.graph.ainvoke(initial_state)

            return final_state["final_results"]

        except Exception as e:
            logger.error("Pipeline execution failed", error=str(e))
            return {
                "pipeline_status": "failed",
                "error": str(e),
                "errors": [str(e)]
            }

    def get_pipeline_graph(self):
        """Get the pipeline graph for visualization"""
        return self.graph.get_graph(xray=True)

    def print_pipeline_summary(self):
        """Print a summary of the pipeline"""
        print("\n" + "="*60)
        print("GOOGLE MAPS TO WEB OUTREACH PIPELINE")
        print("="*60)
        print("\nPhase 1: Lead Discovery Agent")
        print("  - Scrapes Google Maps for businesses without websites")
        print("  - Filters by rating, reviews, and contact info")

        print("\nPhase 2: Data Enrichment Agent")
        print("  - Analyzes customer reviews with AI")
        print("  - Extracts brand personality and insights")
        print("  - Enriches contact information")

        print("\nPhase 3: Design Agent")
        print("  - Generates custom landing page")
        print("  - Creates hero, social proof, features, and contact sections")
        print("  - Deploys to Vercel for preview")

        print("\nPhase 4: Outreach Agent")
        print("  - Crafts personalized outreach message")
        print("  - Sends via email and/or SMS")
        print("  - Tracks campaign performance")

        print("\n" + "="*60 + "\n")