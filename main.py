"""
Main entry point for the Case Brief Summarizer and Updater system.

This script demonstrates how to use the LangGraph workflow to process
case documents and generate role-specific briefs.

Usage:
    python main.py --case-id CASE123 --files doc1.pdf doc2.docx
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from src.utils.logging_config import setup_logging
from src.graphs.workflow import create_workflow_for_config, visualize_workflow
from src.utils.state import SummarizerState
from src.config import settings

# Initialize logging
logger = setup_logging()


def main():
    """Main execution function."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")

    # Parse command-line arguments
    args = parse_arguments()

    # Validate inputs
    if not args.files:
        logger.error("No input files provided")
        print("Error: Please provide at least one document file with --files")
        sys.exit(1)

    # Validate files exist
    for file_path in args.files:
        if not Path(file_path).exists():
            logger.error(f"File not found: {file_path}")
            print(f"Error: File not found: {file_path}")
            sys.exit(1)

    logger.info(f"Processing case: {args.case_id}")
    logger.info(f"Input files: {', '.join(args.files)}")

    # Create workflow
    try:
        workflow = create_workflow_for_config(args.config)
        logger.info(f"Workflow created with config: {args.config}")

        # Optionally visualize workflow
        if args.visualize:
            diagram = visualize_workflow(workflow)
            if diagram:
                print("\nWorkflow Diagram (Mermaid):")
                print(diagram)
                print()

    except Exception as e:
        logger.error(f"Failed to create workflow: {e}")
        print(f"Error: Failed to create workflow: {e}")
        sys.exit(1)

    # Initialize state
    initial_state: SummarizerState = {
        "case_id": args.case_id,
        "file_paths": args.files,
        "timestamp": datetime.now(),
        "requesting_staff": args.staff or "system",
        "user_metadata": {},
        "documents": [],
        "document_metadata": [],
        "extracted_facts": [],
        "sensitivity_tags": {},
        "risk_needs_checklist": {},
        "briefs": {},
        "human_approved": False,
        "approval_notes": "",
        "distribution_log": [],
        "current_node": "start"
    }

    # Configure workflow execution
    config = {
        "configurable": {
            "thread_id": f"case_{args.case_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
    }

    logger.info("Starting workflow execution")
    print(f"\n{'='*60}")
    print(f"CASE BRIEF SUMMARIZER - Processing Case {args.case_id}")
    print(f"{'='*60}\n")

    try:
        # Execute workflow
        # The workflow will run until it hits the interrupt() in human_approval_node
        result = None
        for event in workflow.stream(initial_state, config):
            # Process each event (node completion)
            for node_name, node_output in event.items():
                logger.info(f"Completed node: {node_name}")
                print(f"✓ Completed: {node_name}")

                # Store latest output
                result = node_output

                # Check for errors
                if node_output.get("error_message"):
                    print(f"  ⚠ Error: {node_output['error_message']}")

        # At this point, workflow has paused at human_approval_node
        print(f"\n{'='*60}")
        print("WORKFLOW PAUSED FOR HUMAN REVIEW")
        print(f"{'='*60}\n")

        if result and result.get("briefs"):
            print("Generated Briefs:")
            for role in result["briefs"].keys():
                print(f"  - {role} Brief")

            print("\nTo continue:")
            print("1. Review the generated briefs in the output directory")
            print("2. Use the workflow API to approve/reject:")
            print(f"   - Thread ID: {config['configurable']['thread_id']}")
            print("   - Provide approval decision via update_state()")
            print()

        # In a real application, this would be a web UI where staff reviews
        # For demonstration, we'll show how to programmatically approve
        if args.auto_approve:
            print("\n⚠ AUTO-APPROVE MODE (Development Only)")
            print("Automatically approving briefs...\n")

            # Resume workflow with approval
            approval_input = {
                "approved": True,
                "notes": "Auto-approved for testing",
                "staff_name": args.staff or "system"
            }

            # Update state and resume
            workflow.update_state(config, approval_input)

            # Continue execution
            print("Resuming workflow...\n")
            for event in workflow.stream(None, config):
                for node_name, node_output in event.items():
                    logger.info(f"Completed node: {node_name}")
                    print(f"✓ Completed: {node_name}")
                    result = node_output

        # Final results
        if result:
            print(f"\n{'='*60}")
            print("WORKFLOW SUMMARY")
            print(f"{'='*60}")
            print(f"Case ID: {result.get('case_id')}")
            print(f"Documents Processed: {len(result.get('documents', []))}")
            print(f"Briefs Generated: {', '.join(result.get('briefs', {}).keys())}")
            print(f"Status: {'Completed' if result.get('workflow_completed') else 'Pending Approval'}")

            if result.get("distribution_log"):
                successful = sum(1 for log in result["distribution_log"] if log.get("delivered"))
                print(f"Distributions: {successful}/{len(result['distribution_log'])} successful")

            print(f"{'='*60}\n")

        logger.info("Workflow execution completed successfully")

    except KeyboardInterrupt:
        logger.warning("Workflow interrupted by user")
        print("\n\nWorkflow interrupted. State has been saved and can be resumed.")
        sys.exit(0)

    except Exception as e:
        logger.error(f"Workflow execution failed: {e}", exc_info=True)
        print(f"\nError: Workflow execution failed: {e}")
        sys.exit(1)


def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Case Brief Summarizer and Updater",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process case documents
  python main.py --case-id CASE123 --files doc1.pdf doc2.docx

  # With auto-approval (testing only)
  python main.py --case-id CASE123 --files doc1.pdf --auto-approve

  # Visualize workflow
  python main.py --case-id CASE123 --files doc1.pdf --visualize

  # Use specific configuration
  python main.py --case-id CASE123 --files doc1.pdf --config testing
        """
    )

    parser.add_argument(
        "--case-id",
        type=str,
        required=True,
        help="Case identifier"
    )

    parser.add_argument(
        "--files",
        nargs="+",
        required=True,
        help="Path(s) to case document files"
    )

    parser.add_argument(
        "--staff",
        type=str,
        help="Name of requesting staff member"
    )

    parser.add_argument(
        "--config",
        type=str,
        default="standard",
        choices=["standard", "testing", "quick_summary"],
        help="Workflow configuration to use (default: standard)"
    )

    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Automatically approve briefs (TESTING ONLY - skips human review)"
    )

    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Display workflow diagram"
    )

    return parser.parse_args()


if __name__ == "__main__":
    main()
