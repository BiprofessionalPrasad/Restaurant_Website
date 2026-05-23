"""
Main entry point for the Google Maps to Web Outreach Pipeline
"""

import asyncio
import argparse
import json
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.workflows.pipeline_orchestrator import PipelineOrchestrator, run_pipeline
from src.config.settings import get_settings
from src.utils.error_handlers import ErrorCollector, handle_error

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('pipeline.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class PipelineCLI:
    """Command-line interface for the pipeline"""

    def __init__(self):
        self.settings = get_settings()
        self.error_collector = ErrorCollector()

    async def run_single_business(self, args):
        """Run pipeline for a single business"""
        print("\n" + "="*60)
        print("GOOGLE MAPS TO WEB OUTREACH PIPELINE")
        print("="*60)
        print(f"\nSearching for: {args.query}")
        if args.location:
            print(f"Location: {args.location}")
        print(f"Max businesses: {args.count}")
        print(f"Delivery method: {args.delivery or 'auto'}")
        print("-"*60)

        orchestrator = PipelineOrchestrator()

        try:
            # Run the pipeline
            results = await orchestrator.run_pipeline(
                query=args.query,
                location=args.location,
                business_count=args.count,
                delivery_method=args.delivery
            )

            # Display results
            self.display_results(results)

            # Save results if requested
            if args.output:
                self.save_results(results, args.output)

        except KeyboardInterrupt:
            print("\nPipeline cancelled by user")
            sys.exit(1)
        except Exception as e:
            error_dict = handle_error(e, "pipeline_execution")
            print(f"\n❌ Pipeline failed: {e}")
            if args.verbose:
                print(f"\nError details: {json.dumps(error_dict, indent=2)}")
            sys.exit(1)

    async def run_batch_mode(self, args):
        """Run pipeline in batch mode"""
        print(f"\nRunning pipeline in batch mode from: {args.batch_file}")

        # Read queries from file
        try:
            with open(args.batch_file, 'r') as f:
                queries = [line.strip() for line in f if line.strip()]
        except FileNotFoundError:
            print(f"❌ Batch file not found: {args.batch_file}")
            sys.exit(1)

        print(f"Found {len(queries)} queries to process")

        orchestrator = PipelineOrchestrator()
        results = []

        for i, query in enumerate(queries, 1):
            print(f"\n[{i}/{len(queries)}] Processing: {query}")
            print("-"*40)

            try:
                result = await orchestrator.run_pipeline(
                    query=query,
                    location=args.location,
                    business_count=args.count,
                    delivery_method=args.delivery
                )
                results.append(result)

                # Display brief result
                status = "✅ Success" if result.get("pipeline_status") == "completed" else "⚠️ Partial"
                business = result.get("business_name", "N/A")
                url = result.get("preview_url", "N/A")
                print(f"{status} | Business: {business}")
                if url != "N/A":
                    print(f"Preview: {url}")

            except Exception as e:
                print(f"❌ Failed: {str(e)}")
                results.append({
                    "query": query,
                    "pipeline_status": "failed",
                    "error": str(e)
                })

        # Summary
        successful = len([r for r in results if r.get("pipeline_status") == "completed"])
        print(f"\n{'='*60}")
        print(f"Batch Results: {successful}/{len(queries)} successful")
        print(f"{'='*60}")

        # Save results
        if args.output:
            self.save_results({"batch_results": results}, args.output)

    def display_results(self, results: dict):
        """Display pipeline results"""
        print("\n" + "="*60)
        print("PIPELINE RESULTS")
        print("="*60)

        status = results.get("pipeline_status", "unknown")
        if status == "completed":
            print("✅ Pipeline completed successfully!")
        elif status == "completed_with_errors":
            print("⚠️ Pipeline completed with warnings")
        else:
            print("❌ Pipeline failed")

        # Business info
        if results.get("business_name"):
            print(f"\n📍 Business: {results['business_name']}")

        # Preview URL
        if results.get("preview_url"):
            print(f"🌐 Preview URL: {results['preview_url']}")

        # Outreach status
        outreach_status = results.get("outreach_status", "N/A")
        print(f"📧 Outreach: {outreach_status}")

        # Phases completed
        phases = results.get("phases_completed", {})
        print("\nPhases:")
        phase_icons = {
            "lead_discovery": ("🔍", "Lead Discovery"),
            "data_enrichment": ("📊", "Data Enrichment"),
            "web_design": ("🎨", "Web Design"),
            "outreach": ("📤", "Outreach")
        }

        for phase, completed in phases.items():
            icon, name = phase_icons.get(phase, ("❓", phase))
            status = "✅" if completed else "❌"
            print(f"  {status} {icon} {name}")

        # Errors
        errors = results.get("errors", [])
        if errors and args.verbose:
            print(f"\n⚠️ Errors ({len(errors)}):")
            for error in errors[:5]:  # Show first 5 errors
                print(f"  • {error}")

    def save_results(self, results: dict, output_path: str):
        """Save results to file"""
        try:
            # Create output directory if needed
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'w') as f:
                json.dump(results, f, indent=2, default=str)

            print(f"\n💾 Results saved to: {output_path}")
        except Exception as e:
            print(f"⚠️ Failed to save results: {e}")

    def print_examples(self):
        """Print usage examples"""
        print("\nExamples:")
        print("\n1. Search for restaurants in New York:")
        print("   python main.py \"restaurants\" --location \"New York\"")
        print("\n2. Search with custom delivery method:")
        print("   python main.py plumbers --delivery sms")
        print("\n3. Batch mode:")
        print("   python main.py --batch queries.txt --location \"Chicago\"")
        print("\n4. Save results:")
        print("   python main.py dentists --output results.json")


def create_parser():
    """Create command-line argument parser"""
    parser = argparse.ArgumentParser(
        description="Google Maps to Web Outreach Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # Main arguments
    parser.add_argument(
        "query",
        nargs="?",
        help="Business type or category to search for"
    )
    parser.add_argument(
        "--location",
        "-l",
        help="Geographic location to search in"
    )
    parser.add_argument(
        "--count",
        "-c",
        type=int,
        default=1,
        help="Number of businesses to process (default: 1)"
    )
    parser.add_argument(
        "--delivery",
        "-d",
        choices=["email", "sms", "both"],
        help="Delivery method for outreach"
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Output file for results (JSON format)"
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show detailed output including errors"
    )

    # Batch mode
    parser.add_argument(
        "--batch",
        "-b",
        dest="batch_file",
        help="File containing list of queries (one per line)"
    )

    # Demo mode
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run demo with sample data"
    )
    parser.add_argument(
        "--examples",
        action="store_true",
        help="Show usage examples"
    )

    # Configuration
    parser.add_argument(
        "--config",
        help="Path to configuration file"
    )

    return parser


async def run_demo():
    """Run demo with sample data"""
    print("\n" + "="*60)
    print("DEMO MODE - GOOGLE MAPS TO WEB OUTREACH")
    print("="*60)

    # Sample queries for demo
    demo_queries = [
        ("pizza restaurants", "New York"),
        ("coffee shops", "Seattle"),
        ("plumbers", "Chicago")
    ]

    orchestrator = PipelineOrchestrator()
    results = []

    for i, (query, location) in enumerate(demo_queries, 1):
        print(f"\n[{i}/3] Demo: {query} in {location}")
        print("-"*40)

        try:
            # In demo mode, we'll simulate the pipeline
            # In production, this would call the real pipeline
            result = {
                "pipeline_status": "completed",
                "business_name": f"Sample {query.title()}",
                "preview_url": f"https://preview.example.com/{query.replace(' ', '-')}",
                "outreach_status": "sent",
                "phases_completed": {
                    "lead_discovery": True,
                    "data_enrichment": True,
                    "web_design": True,
                    "outreach": True
                },
                "query": query,
                "location": location
            }
            results.append(result)

            print(f"✅ Generated landing page for {result['business_name']}")
            print(f"🌐 Preview: {result['preview_url']}")

        except Exception as e:
            print(f"❌ Demo failed: {e}")

    print(f"\n{'='*60}")
    print(f"Demo completed! Generated {len(results)} landing pages.")
    print(f"{'='*60}")

    return results


async def main():
    """Main entry point"""
    parser = create_parser()
    args = parser.parse_args()

    # Handle special modes
    if args.examples:
        cli = PipelineCLI()
        cli.print_examples()
        return

    if args.demo:
        await run_demo()
        return

    # Validate arguments
    if not args.query and not args.batch_file:
        print("❌ Error: Please provide a query or use --batch mode")
        parser.print_help()
        sys.exit(1)

    # Initialize CLI
    cli = PipelineCLI()

    # Run appropriate mode
    if args.batch_file:
        await cli.run_batch_mode(args)
    else:
        await cli.run_single_business(args)


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())