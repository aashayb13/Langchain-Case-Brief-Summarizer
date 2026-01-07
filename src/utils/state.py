"""
State schema for the Case Brief Summarizer LangGraph workflow.
Defines the complete state structure that flows through all nodes.
"""

from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime


class SummarizerState(TypedDict, total=False):
    """
    State schema for the summarizer workflow.

    This state is passed through all nodes in the LangGraph pipeline,
    with each node reading and updating relevant fields.
    """

    # Case identification
    case_id: str
    timestamp: datetime
    requesting_staff: str

    # Documents
    documents: List[Dict[str, Any]]  # [{path, type, date, author, text, metadata}]
    document_metadata: List[Dict[str, Any]]

    # Processing results
    extracted_facts: List[Dict[str, Any]]  # Key facts with citations
    sensitivity_tags: Dict[str, str]  # text → sensitivity level
    risk_needs_checklist: Dict[str, Any]  # YLS/CMI framework results

    # Outputs - Role-specific briefs
    briefs: Dict[str, str]  # role → brief_text
    # Roles: "PO", "Clinician", "Court", "Family"

    # Approval workflow
    human_approved: bool
    approval_notes: str
    edited_briefs: Optional[Dict[str, str]]  # Staff-edited versions if modified
    rejection_reason: Optional[str]  # If rejected, why?

    # Distribution
    distribution_log: List[Dict[str, Any]]  # [{role, recipient, timestamp, delivered}]

    # Workflow control
    current_node: str
    error_message: Optional[str]  # For error handling

    # De-identification data
    pii_entities: List[Dict[str, Any]]  # Detected PII entities
    redacted_versions: Dict[str, str]  # role → redacted document text


# Role definitions for brief generation
ROLE_DEFINITIONS = {
    "PO": {
        "name": "Probation Officer",
        "focus": "Compliance, behavior, program participation",
        "includes": "Court dates, conditions, violations, progress toward goals",
        "tone": "Professional, objective",
        "sensitivity_level": "staff"
    },
    "Clinician": {
        "name": "Clinician",
        "focus": "Mental health, trauma, therapeutic progress",
        "includes": "Diagnoses, treatment, medication, behavioral health",
        "tone": "Clinical, DSM-aligned",
        "sensitivity_level": "clinical"
    },
    "Court": {
        "name": "Court",
        "focus": "Legal compliance, case progress, recommendations",
        "includes": "Charge details, compliance, risk, program completion, next steps",
        "tone": "Formal, legal",
        "sensitivity_level": "court_only"
    },
    "Family": {
        "name": "Family",
        "focus": "Positive progress, next steps, how family can help",
        "includes": "Achievements, current programs, upcoming events",
        "tone": "Supportive, encouraging, plain language",
        "sensitivity_level": "public",
        "reading_level": "6th-8th grade"
    }
}

# Sensitivity levels (from most to least restrictive)
SENSITIVITY_LEVELS = [
    "court_only",    # Legal details, victim info
    "clinical",      # Mental health, diagnoses
    "staff",         # Compliance, behavior details
    "public"         # General progress info
]

# Document types
DOCUMENT_TYPES = [
    "case_note",
    "transcript",
    "clinical_assessment",
    "school_report",
    "program_report",
    "drug_test",
    "family_meeting_notes",
    "other"
]
