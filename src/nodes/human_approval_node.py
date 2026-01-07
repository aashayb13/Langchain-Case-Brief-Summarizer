"""
Human Approval Node: Mandatory staff review before distribution.

This node uses LangGraph's interrupt() mechanism to pause workflow
and require human approval. Staff can:
- Approve (proceed to distribution)
- Edit (make corrections, then re-review)
- Reject (specify issues, regenerate)
- Add notes for recipients
"""

import logging
from typing import Dict, Any
from datetime import datetime

from langgraph.types import interrupt

from src.utils.state import SummarizerState

logger = logging.getLogger(__name__)


def human_approval_node(state: SummarizerState) -> SummarizerState:
    """
    Pause workflow for mandatory human review and approval.

    This node uses interrupt() to pause execution and wait for human input.
    Staff reviews all generated briefs for:
    - Accuracy (facts correct?)
    - Appropriateness (right info for each audience?)
    - Tone (professional? supportive?)
    - Completeness (anything missing?)
    - Safety (any info that could cause harm?)

    The workflow will resume when staff provides:
    - approval: bool (True to proceed, False to regenerate)
    - approval_notes: str (comments or corrections)
    - edited_briefs: Optional[Dict] (if staff made edits)

    Args:
        state: Current workflow state with generated briefs

    Returns:
        Updated state with approval decision
    """
    logger.info("[HUMAN APPROVAL NODE] Pausing for staff review")

    briefs = state.get("briefs", {})
    case_id = state.get("case_id", "Unknown")

    # Prepare data for review UI
    review_data = {
        "case_id": case_id,
        "timestamp": datetime.now().isoformat(),
        "briefs": briefs,
        "risk_needs_summary": state.get("risk_needs_checklist", {}).get("summary", {}),
        "document_count": len(state.get("documents", [])),
        "extracted_facts_count": len(state.get("extracted_facts", [])),
        "requires_supervisor_review": state.get("requires_supervisor_review", False),
        "requires_supervisor_alert": state.get("requires_supervisor_alert", False)
    }

    # Display review instructions
    logger.info(
        f"\n{'='*60}\n"
        f"HUMAN REVIEW REQUIRED\n"
        f"{'='*60}\n"
        f"Case ID: {case_id}\n"
        f"Briefs Generated: {', '.join(briefs.keys())}\n"
        f"Documents Processed: {review_data['document_count']}\n"
        f"\nPlease review all briefs for accuracy, appropriateness, and safety.\n"
        f"\nActions:\n"
        f"  - Approve: Proceed to distribution\n"
        f"  - Edit: Make corrections and approve\n"
        f"  - Reject: Regenerate briefs with feedback\n"
        f"{'='*60}\n"
    )

    # INTERRUPT: Pause workflow and wait for human input
    # The user must provide: {"approved": bool, "notes": str, "edited_briefs": {...}}
    approval_input = interrupt(
        value={
            "message": "Review and approve briefs before distribution",
            "review_data": review_data,
            "required_fields": ["approved", "notes"],
            "optional_fields": ["edited_briefs", "rejection_reason"]
        }
    )

    # Process approval input
    if approval_input is None:
        # This shouldn't happen, but handle gracefully
        logger.error("No approval input received from interrupt")
        state["human_approved"] = False
        state["error_message"] = "Approval process failed: no input received"
        return state

    # Extract approval decision
    approved = approval_input.get("approved", False)
    notes = approval_input.get("notes", "")
    edited_briefs = approval_input.get("edited_briefs")
    rejection_reason = approval_input.get("rejection_reason")

    # Update state
    state["human_approved"] = approved
    state["approval_notes"] = notes
    state["approval_timestamp"] = datetime.now().isoformat()
    state["approving_staff"] = approval_input.get("staff_name", state.get("requesting_staff"))

    if edited_briefs:
        state["edited_briefs"] = edited_briefs
        logger.info("Staff provided edited versions of briefs")

    if rejection_reason:
        state["rejection_reason"] = rejection_reason
        logger.warning(f"Briefs rejected: {rejection_reason}")

    state["current_node"] = "human_approval"

    if approved:
        logger.info(
            f"[HUMAN APPROVAL NODE] APPROVED by {state['approving_staff']}\n"
            f"Notes: {notes}"
        )
    else:
        logger.warning(
            f"[HUMAN APPROVAL NODE] REJECTED by {state['approving_staff']}\n"
            f"Reason: {rejection_reason}\n"
            f"Notes: {notes}"
        )

    return state
