"""
De-Identification Node: Identify and tag sensitive information for role-based redaction.

This node implements a dual-layer approach:
1. NER-based PII detection (names, addresses, SSN, etc.)
2. LLM-based sensitivity classification (clinical info, legal details, etc.)
3. Creates role-specific redacted versions
"""

import logging
from typing import Dict, Any

from src.utils.state import SummarizerState
from src.tools import PIIDetector, SensitivityClassifier

logger = logging.getLogger(__name__)


def deidentification_node(state: SummarizerState) -> SummarizerState:
    """
    Detect PII and classify sensitivity levels.

    This node:
    1. Detects PII using NER and regex patterns
    2. Classifies text segments by sensitivity level
    3. Creates role-specific redacted versions
    4. Tags content for appropriate audience filtering

    Args:
        state: Current workflow state with documents

    Returns:
        Updated state with PII entities and sensitivity tags
    """
    logger.info("[DE-IDENTIFICATION NODE] Starting PII detection and sensitivity classification")

    # Initialize tools
    pii_detector = PIIDetector()
    sensitivity_classifier = SensitivityClassifier()

    # Process all documents
    all_pii_entities = []
    sensitivity_tags = {}
    redacted_versions = {}

    documents = state.get("documents", [])

    for doc in documents:
        doc_text = doc.get("text", "")
        doc_path = doc.get("path", "unknown")

        logger.info(f"Processing document: {doc_path}")

        # 1. Detect PII
        pii_entities = pii_detector.detect_pii(doc_text)
        all_pii_entities.extend(pii_entities)
        logger.info(f"Detected {len(pii_entities)} PII entities in {doc_path}")

        # 2. Classify sensitivity
        # For efficiency, classify in chunks if document is large
        if len(doc_text) > 10000:
            # Split into chunks for classification
            chunk_size = 5000
            chunks = [
                doc_text[i:i+chunk_size]
                for i in range(0, len(doc_text), chunk_size)
            ]
            classifications = []
            for chunk in chunks:
                classifications.extend(sensitivity_classifier.classify_sensitivity(chunk))
        else:
            classifications = sensitivity_classifier.classify_sensitivity(doc_text)

        # Store sensitivity tags
        for item in classifications:
            sensitivity_tags[item["text"]] = item["sensitivity"]

        # 3. Create role-specific redacted versions
        for role in ["PO", "Clinician", "Court", "Family"]:
            redacted_text = sensitivity_classifier.create_role_specific_version(
                doc_text,
                classifications,
                role
            )
            redacted_versions[f"{doc_path}_{role}"] = redacted_text

        logger.info(f"Classified {len(classifications)} text segments in {doc_path}")

    # Update state
    state["pii_entities"] = all_pii_entities
    state["sensitivity_tags"] = sensitivity_tags
    state["redacted_versions"] = redacted_versions
    state["current_node"] = "deidentification"

    logger.info(
        f"[DE-IDENTIFICATION NODE] Completed. "
        f"Found {len(all_pii_entities)} PII entities, "
        f"classified {len(sensitivity_tags)} text segments"
    )

    # Check if high-sensitivity documents need supervisor review
    has_court_only = any(
        level == "COURT_ONLY" for level in sensitivity_tags.values()
    )
    if has_court_only:
        logger.warning("High-sensitivity (COURT_ONLY) content detected - may need supervisor review")
        state["requires_supervisor_review"] = True

    return state
