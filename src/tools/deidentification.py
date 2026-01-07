"""
De-identification tools for PII detection and sensitivity classification.
Implements dual-layer approach: NER + LLM for comprehensive protection.
"""

import re
import logging
from typing import List, Dict, Any, Optional
import json

from langchain_anthropic import ChatAnthropic
from src.config import settings

logger = logging.getLogger(__name__)


class PIIDetector:
    """
    Detects personally identifiable information (PII) using:
    1. Named Entity Recognition (NER) via spaCy
    2. Regex patterns for structured data (SSN, phone, etc.)
    """

    def __init__(self):
        """Initialize PII detector with spaCy model."""
        try:
            import spacy
            # Try to load the transformer model
            try:
                self.nlp = spacy.load(settings.spacy_model)
                logger.info(f"Loaded spaCy model: {settings.spacy_model}")
            except OSError:
                # Fallback to smaller model if transformer not available
                logger.warning(
                    f"Model {settings.spacy_model} not found, "
                    f"falling back to en_core_web_sm"
                )
                self.nlp = spacy.load("en_core_web_sm")
        except Exception as e:
            logger.error(f"Failed to load spaCy model: {e}")
            self.nlp = None

        # Regex patterns for structured PII
        self.patterns = {
            "ssn": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
            "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            "zip_code": re.compile(r'\b\d{5}(-\d{4})?\b'),
        }

    def detect_pii(self, text: str) -> List[Dict[str, Any]]:
        """
        Detect PII entities in text.

        Args:
            text: Input text to analyze

        Returns:
            List of detected PII entities with type, value, position, confidence
        """
        entities = []

        # NER-based detection
        if self.nlp:
            doc = self.nlp(text)
            for ent in doc.ents:
                if ent.label_ in ["PERSON", "GPE", "LOC", "ORG"]:
                    entities.append({
                        "type": ent.label_,
                        "value": ent.text,
                        "start": ent.start_char,
                        "end": ent.end_char,
                        "confidence": 0.9,  # spaCy doesn't provide confidence
                        "method": "NER"
                    })

        # Regex-based detection for structured data
        for pii_type, pattern in self.patterns.items():
            for match in pattern.finditer(text):
                entities.append({
                    "type": pii_type,
                    "value": match.group(),
                    "start": match.start(),
                    "end": match.end(),
                    "confidence": 1.0,  # Regex matches are certain
                    "method": "REGEX"
                })

        # Filter by confidence threshold
        entities = [
            e for e in entities
            if e["confidence"] >= settings.pii_confidence_threshold
        ]

        logger.info(f"Detected {len(entities)} PII entities in text")
        return entities

    def redact_pii(
        self,
        text: str,
        entities: List[Dict[str, Any]],
        redaction_strategy: str = "replace"
    ) -> str:
        """
        Redact PII from text.

        Args:
            text: Original text
            entities: List of PII entities to redact
            redaction_strategy: 'replace' or 'remove'

        Returns:
            Redacted text
        """
        # Sort entities by position (reverse order to maintain indices)
        sorted_entities = sorted(entities, key=lambda x: x["start"], reverse=True)

        redacted_text = text
        for entity in sorted_entities:
            start, end = entity["start"], entity["end"]
            entity_type = entity["type"]

            if redaction_strategy == "replace":
                # Replace with placeholder
                placeholder = f"[{entity_type.upper()}]"
                redacted_text = redacted_text[:start] + placeholder + redacted_text[end:]
            elif redaction_strategy == "remove":
                # Remove entirely
                redacted_text = redacted_text[:start] + redacted_text[end:]

        return redacted_text


class SensitivityClassifier:
    """
    Classifies text segments by sensitivity level using LLM.
    Determines appropriate audience and creates role-specific redacted versions.
    """

    def __init__(self):
        """Initialize sensitivity classifier with LLM."""
        self.llm = ChatAnthropic(
            model=settings.primary_llm_model,
            temperature=0.2  # Low temperature for consistency
        )

    def classify_sensitivity(self, text: str) -> List[Dict[str, Any]]:
        """
        Classify text segments by sensitivity level.

        Args:
            text: Text to classify

        Returns:
            List of classified segments with sensitivity levels
        """
        prompt = f"""Analyze the following case document text and identify sensitive information.

For each distinct piece of information, classify:
1. Sensitivity Level: PUBLIC / STAFF / CLINICAL / COURT_ONLY
2. Reason: Why this classification?
3. Family-Friendly Version: How should this be rephrased for families (plain language, 6th-8th grade)?

Sensitivity Levels:
- PUBLIC: General progress info suitable for families
- STAFF: Compliance, behavior details for probation officers
- CLINICAL: Mental health, diagnoses for clinicians only
- COURT_ONLY: Legal details, victim information for court only

Text:
{text}

Respond with a JSON array of objects, each containing:
- "text": The original text segment
- "sensitivity": One of [PUBLIC, STAFF, CLINICAL, COURT_ONLY]
- "reason": Explanation for classification
- "family_version": Rephrased version suitable for families (or null if should be omitted)

Respond with ONLY valid JSON, no other text.
"""

        try:
            response = self.llm.invoke(prompt)
            classifications = json.loads(response.content)
            logger.info(f"Classified {len(classifications)} text segments")
            return classifications
        except Exception as e:
            logger.error(f"Failed to classify sensitivity: {e}")
            # Default to STAFF level if classification fails
            return [{
                "text": text,
                "sensitivity": "STAFF",
                "reason": "Classification failed, defaulting to STAFF",
                "family_version": None
            }]

    def create_role_specific_version(
        self,
        text: str,
        classifications: List[Dict[str, Any]],
        role: str
    ) -> str:
        """
        Create role-specific version of text based on sensitivity classifications.

        Args:
            text: Original text
            classifications: Sensitivity classifications
            role: Target role (PO, Clinician, Court, Family)

        Returns:
            Role-appropriate version of text
        """
        # Map roles to maximum sensitivity they can access
        role_access = {
            "Family": ["PUBLIC"],
            "PO": ["PUBLIC", "STAFF"],
            "Clinician": ["PUBLIC", "STAFF", "CLINICAL"],
            "Court": ["PUBLIC", "STAFF", "CLINICAL", "COURT_ONLY"]
        }

        allowed_levels = role_access.get(role, ["PUBLIC"])

        # For Family role, use family_version if available
        if role == "Family":
            modified_text = text
            for item in classifications:
                if item["sensitivity"] not in allowed_levels:
                    # Use family_version or remove
                    if item.get("family_version"):
                        modified_text = modified_text.replace(
                            item["text"],
                            item["family_version"]
                        )
                    else:
                        # Remove sensitive content
                        modified_text = modified_text.replace(item["text"], "")
            return modified_text
        else:
            # For staff roles, filter out higher sensitivity content
            modified_text = text
            for item in classifications:
                if item["sensitivity"] not in allowed_levels:
                    modified_text = modified_text.replace(item["text"], "[REDACTED]")
            return modified_text


def test_pii_detection():
    """Test function for PII detection."""
    detector = PIIDetector()

    sample_text = """
    John Doe, SSN 123-45-6789, lives at 123 Main Street, Springfield, IL 62701.
    Contact: john.doe@email.com or 555-123-4567.
    Youth diagnosed with ADHD and receiving counseling from Dr. Jane Smith.
    """

    entities = detector.detect_pii(sample_text)
    print(f"Detected {len(entities)} PII entities:")
    for ent in entities:
        print(f"  - {ent['type']}: {ent['value']}")

    redacted = detector.redact_pii(sample_text, entities)
    print(f"\nRedacted text:\n{redacted}")


if __name__ == "__main__":
    # Run test if executed directly
    test_pii_detection()
