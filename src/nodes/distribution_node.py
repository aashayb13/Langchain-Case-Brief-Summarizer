"""
Distribution Node: Deliver briefs to appropriate recipients.

Routes approved briefs to stakeholders:
- PO brief → Case management system, PO email
- Clinician brief → EHR system, clinician email
- Court brief → Case file, court portal, attorney email
- Family brief → Family portal, parent email, printed copy

Logs all distribution activity for audit trail.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
import json

from src.utils.state import SummarizerState
from src.config import settings

logger = logging.getLogger(__name__)


def distribution_node(state: SummarizerState) -> SummarizerState:
    """
    Distribute approved briefs to appropriate recipients.

    This node:
    1. Routes briefs based on role
    2. Logs distribution (who received what when)
    3. Archives briefs with case file
    4. Links to source documents

    In a production system, this would integrate with:
    - Email APIs (SendGrid, AWS SES)
    - Case management systems
    - Court portals
    - Family portals
    - Document management systems

    Args:
        state: Current workflow state with approved briefs

    Returns:
        Updated state with distribution log
    """
    logger.info("[DISTRIBUTION NODE] Distributing approved briefs")

    # Verify approval
    if not state.get("human_approved"):
        logger.error("Cannot distribute: briefs not approved")
        state["error_message"] = "Distribution blocked: briefs not approved"
        return state

    # Get briefs (use edited versions if provided)
    briefs = state.get("edited_briefs") or state.get("briefs", {})
    case_id = state.get("case_id", "Unknown")

    if not briefs:
        logger.warning("No briefs to distribute")
        state["distribution_log"] = []
        return state

    # Distribution configuration
    distribution_config = {
        "PO": {
            "recipients": ["probation.officer@example.com"],
            "systems": ["case_management", "email"],
            "priority": "normal"
        },
        "Clinician": {
            "recipients": ["clinician@example.com"],
            "systems": ["ehr", "email"],
            "priority": "normal"
        },
        "Court": {
            "recipients": ["court.clerk@example.com", "attorney@example.com"],
            "systems": ["court_portal", "case_file", "email"],
            "priority": "high"
        },
        "Family": {
            "recipients": ["family@example.com"],
            "systems": ["family_portal", "email", "print"],
            "priority": "normal"
        }
    }

    distribution_log = []

    # Distribute each brief
    for role, brief_content in briefs.items():
        config = distribution_config.get(role, {})
        recipients = config.get("recipients", [])
        systems = config.get("systems", [])

        logger.info(f"Distributing {role} brief to {len(recipients)} recipients")

        for recipient in recipients:
            # Simulate distribution (in production, actually send)
            delivery_result = distribute_brief(
                role=role,
                recipient=recipient,
                brief_content=brief_content,
                systems=systems,
                case_id=case_id
            )

            distribution_log.append(delivery_result)

        # Archive brief
        archive_result = archive_brief(
            role=role,
            brief_content=brief_content,
            case_id=case_id,
            metadata=state.get("document_metadata", [])
        )

        distribution_log.append(archive_result)

    # Update state
    state["distribution_log"] = distribution_log
    state["current_node"] = "distribution"
    state["workflow_completed"] = True
    state["completion_timestamp"] = datetime.now().isoformat()

    logger.info(
        f"[DISTRIBUTION NODE] Completed. "
        f"Distributed {len(briefs)} briefs, "
        f"{len(distribution_log)} delivery records"
    )

    # Generate completion summary
    summary = generate_completion_summary(state)
    logger.info(f"\n{summary}")

    return state


def distribute_brief(
    role: str,
    recipient: str,
    brief_content: str,
    systems: List[str],
    case_id: str
) -> Dict[str, Any]:
    """
    Distribute a brief to a recipient.

    In production, this would:
    - Send emails via SendGrid/AWS SES
    - Post to case management systems via API
    - Upload to portals
    - Generate PDF for printing

    For now, simulates distribution and returns log entry.
    """
    logger.info(f"  → {role} brief to {recipient} via {', '.join(systems)}")

    # In production, implement actual distribution:
    # if "email" in systems:
    #     send_email(recipient, f"Case Brief: {role}", brief_content)
    # if "case_management" in systems:
    #     case_management_api.post(case_id, brief_content)
    # etc.

    # For now, save to file system
    try:
        output_dir = f"{settings.data_dir}/distributed_briefs/{case_id}"
        import os
        os.makedirs(output_dir, exist_ok=True)

        filename = f"{output_dir}/{role}_brief_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(f"CASE BRIEF - {role}\n")
            f.write(f"Case ID: {case_id}\n")
            f.write(f"Recipient: {recipient}\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n")
            f.write(f"\n{'='*60}\n\n")
            f.write(brief_content)

        logger.info(f"  ✓ Saved to {filename}")
        delivered = True
        delivery_error = None

    except Exception as e:
        logger.error(f"  ✗ Failed to distribute: {e}")
        delivered = False
        delivery_error = str(e)

    return {
        "role": role,
        "recipient": recipient,
        "systems": systems,
        "timestamp": datetime.now().isoformat(),
        "delivered": delivered,
        "error": delivery_error
    }


def archive_brief(
    role: str,
    brief_content: str,
    case_id: str,
    metadata: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Archive brief with case file, linked to source documents.

    In production, this would:
    - Store in document management system
    - Link to source documents
    - Version control
    - Set retention policies
    """
    logger.info(f"  → Archiving {role} brief")

    try:
        output_dir = f"{settings.data_dir}/archived_briefs/{case_id}"
        import os
        os.makedirs(output_dir, exist_ok=True)

        # Save brief
        filename = f"{output_dir}/{role}_brief_archive.json"

        archive_data = {
            "case_id": case_id,
            "role": role,
            "brief_content": brief_content,
            "archived_at": datetime.now().isoformat(),
            "source_documents": metadata,
            "version": 1
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(archive_data, f, indent=2)

        logger.info(f"  ✓ Archived to {filename}")
        return {
            "role": role,
            "action": "archive",
            "timestamp": datetime.now().isoformat(),
            "success": True,
            "location": filename
        }

    except Exception as e:
        logger.error(f"  ✗ Failed to archive: {e}")
        return {
            "role": role,
            "action": "archive",
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": str(e)
        }


def generate_completion_summary(state: SummarizerState) -> str:
    """Generate a summary of the completed workflow."""

    case_id = state.get("case_id", "Unknown")
    doc_count = len(state.get("documents", []))
    briefs = state.get("briefs", {})
    distribution_log = state.get("distribution_log", [])

    successful_deliveries = sum(1 for log in distribution_log if log.get("delivered"))

    summary = f"""
{'='*60}
WORKFLOW COMPLETED
{'='*60}
Case ID: {case_id}
Documents Processed: {doc_count}
Briefs Generated: {', '.join(briefs.keys())}
Approved By: {state.get('approving_staff', 'Unknown')}
Distributions: {successful_deliveries}/{len(distribution_log)} successful
Completed: {state.get('completion_timestamp', 'Unknown')}
{'='*60}
"""
    return summary
