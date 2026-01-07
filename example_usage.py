"""
Example usage script for the Case Brief Summarizer.

This script demonstrates how to programmatically use the workflow
for testing and development.
"""

import os
from datetime import datetime
from src.utils.logging_config import setup_logging
from src.graphs.workflow import create_workflow_for_config
from src.utils.state import SummarizerState

# Initialize logging
logger = setup_logging()


def create_sample_document():
    """Create a sample case document for testing."""
    os.makedirs("data/raw", exist_ok=True)

    sample_content = """
    CASE NOTES - January 15, 2024
    Case ID: CASE123
    Probation Officer: John Smith

    Youth attended counseling session today. Counselor reports improved engagement
    and willingness to discuss trauma history. Youth completed anger management
    workbook exercises.

    School Report: Youth's grades have improved from D average to B- average over
    past marking period. Attendance has been consistent at 95%.

    Drug Test: Negative for all substances (tested 1/10/24).

    Next court hearing scheduled for February 1, 2024.

    Youth expressed interest in joining basketball team. Probation officer
    approved participation contingent on maintaining grades and attendance.

    Family meeting held 1/12/24. Parents report improved communication at home.
    Youth following house rules and curfew consistently.

    Risk Assessment Update: Youth demonstrating reduced risk in education
    and leisure/recreation domains. Substance abuse risk remains low.
    Family circumstances showing improvement with ongoing family therapy.

    Recommended continuation of current treatment plan with monthly reviews.
    """

    file_path = "data/raw/sample_case_note.txt"
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(sample_content)

    logger.info(f"Created sample document: {file_path}")
    return file_path


def run_example_workflow():
    """Run an example workflow with the sample document."""

    print("\n" + "="*70)
    print("CASE BRIEF SUMMARIZER - Example Usage")
    print("="*70 + "\n")

    # Create sample document
    print("1. Creating sample case document...")
    sample_file = create_sample_document()
    print(f"   ✓ Created: {sample_file}\n")

    # Create workflow
    print("2. Creating workflow...")
    workflow = create_workflow_for_config("standard")
    print("   ✓ Workflow created\n")

    # Initialize state
    print("3. Initializing workflow state...")
    initial_state: SummarizerState = {
        "case_id": "EXAMPLE_CASE_123",
        "file_paths": [sample_file],
        "timestamp": datetime.now(),
        "requesting_staff": "Example User",
        "user_metadata": {
            "document_type": "case_note",
            "document_date": "2024-01-15"
        },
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
    print("   ✓ State initialized\n")

    # Configure execution
    config = {
        "configurable": {
            "thread_id": f"example_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
    }

    print("4. Running workflow (will pause at human approval)...")
    print("   Processing nodes:")

    try:
        result = None
        for event in workflow.stream(initial_state, config):
            for node_name, node_output in event.items():
                print(f"   ✓ {node_name}")
                result = node_output

                # Show key outputs
                if node_name == "ingest":
                    doc_count = len(node_output.get("documents", []))
                    print(f"     → Ingested {doc_count} document(s)")

                elif node_name == "deidentification":
                    pii_count = len(node_output.get("pii_entities", []))
                    print(f"     → Detected {pii_count} PII entities")

                elif node_name == "summarize":
                    facts_count = len(node_output.get("extracted_facts", []))
                    print(f"     → Extracted {facts_count} key facts")

                elif node_name == "risk_needs":
                    risk_summary = node_output.get("risk_needs_checklist", {}).get("summary", {})
                    change = risk_summary.get("overall_change", "Unknown")
                    print(f"     → Risk assessment: {change}")

                elif node_name == "brief_generation":
                    briefs = node_output.get("briefs", {})
                    print(f"     → Generated {len(briefs)} briefs: {', '.join(briefs.keys())}")

        print("\n5. Workflow paused at HUMAN APPROVAL node")
        print("   " + "-"*66)

        if result and result.get("briefs"):
            print("\n   Generated Briefs Preview:")
            for role, brief in result["briefs"].items():
                preview = brief[:200] + "..." if len(brief) > 200 else brief
                print(f"\n   [{role} BRIEF]")
                print(f"   {preview}")

        print("\n   " + "-"*66)
        print("\n   In production, staff would review briefs in web UI.")
        print("   For this example, we'll simulate approval...\n")

        # Simulate approval
        print("6. Simulating human approval...")
        approval_input = {
            "approved": True,
            "notes": "Example approval - all briefs look accurate",
            "staff_name": "Example Reviewer"
        }

        workflow.update_state(config, approval_input)
        print("   ✓ Approval submitted\n")

        # Continue workflow
        print("7. Resuming workflow...")
        for event in workflow.stream(None, config):
            for node_name, node_output in event.items():
                print(f"   ✓ {node_name}")
                result = node_output

                if node_name == "distribution":
                    dist_log = node_output.get("distribution_log", [])
                    successful = sum(1 for log in dist_log if log.get("delivered"))
                    print(f"     → Distributed {successful}/{len(dist_log)} briefs")

        # Final summary
        print("\n" + "="*70)
        print("WORKFLOW COMPLETED SUCCESSFULLY")
        print("="*70)

        if result:
            print(f"\nCase ID: {result.get('case_id')}")
            print(f"Documents Processed: {len(result.get('documents', []))}")
            print(f"Briefs Generated: {', '.join(result.get('briefs', {}).keys())}")
            print(f"Approval Status: {'Approved' if result.get('human_approved') else 'Pending'}")
            print(f"Completion Time: {result.get('completion_timestamp', 'N/A')}")

            # Show output locations
            print("\nOutput Locations:")
            print(f"  - Distributed Briefs: data/distributed_briefs/{result.get('case_id')}/")
            print(f"  - Archived Briefs: data/archived_briefs/{result.get('case_id')}/")
            print(f"  - Logs: logs/case_brief_summarizer.log")

        print("\n" + "="*70 + "\n")

    except KeyboardInterrupt:
        print("\n\n⚠ Workflow interrupted by user")
        print("   State has been saved and can be resumed.\n")

    except Exception as e:
        print(f"\n\n✗ Error: {e}")
        logger.error(f"Workflow failed: {e}", exc_info=True)


if __name__ == "__main__":
    # Check if API key is configured
    from src.config import settings

    if not settings.anthropic_api_key or settings.anthropic_api_key == "your_anthropic_api_key_here":
        print("\n⚠ WARNING: ANTHROPIC_API_KEY not configured")
        print("   Please set ANTHROPIC_API_KEY in .env file before running.\n")
        print("   Example: ANTHROPIC_API_KEY=sk-ant-api03-...\n")
    else:
        # Run example workflow
        run_example_workflow()
