"""
Ingest Node: Process uploaded documents and prepare for analysis.

This node handles:
1. Document upload (batch or individual)
2. Document type identification
3. Metadata extraction
4. Validation
5. Storage preparation
"""

import logging
from typing import Dict, Any
from datetime import datetime

from src.utils.state import SummarizerState
from src.loaders import DocumentIngestionPipeline

logger = logging.getLogger(__name__)


def ingest_node(state: SummarizerState) -> SummarizerState:
    """
    Ingest documents and extract metadata.

    This is the entry point of the workflow. It processes uploaded documents,
    identifies their type, extracts metadata, and validates completeness.

    Args:
        state: Current workflow state with file paths to ingest

    Returns:
        Updated state with processed documents
    """
    logger.info(f"[INGEST NODE] Processing case {state.get('case_id')}")

    # Initialize ingestion pipeline
    pipeline = DocumentIngestionPipeline()

    # Get file paths from state (should be provided by user)
    # In a real implementation, this would come from a UI or API
    case_id = state.get("case_id", "unknown")
    file_paths = state.get("file_paths", [])

    if not file_paths:
        logger.warning("No file paths provided for ingestion")
        state["error_message"] = "No documents to ingest"
        state["current_node"] = "ingest"
        return state

    # Process each document
    processed_documents = []
    metadata_list = []

    for file_path in file_paths:
        try:
            logger.info(f"Ingesting: {file_path}")

            # Ingest document with metadata extraction
            doc_data = pipeline.ingest_document(
                file_path=file_path,
                case_id=case_id,
                user_metadata=state.get("user_metadata", {})
            )

            processed_documents.append(doc_data)
            metadata_list.append(doc_data["metadata"])

            logger.info(
                f"Successfully ingested: {file_path} "
                f"(type: {doc_data['type']}, date: {doc_data['date']})"
            )

        except Exception as e:
            logger.error(f"Failed to ingest {file_path}: {e}")
            # Continue processing other documents
            state.setdefault("error_messages", []).append({
                "file": file_path,
                "error": str(e)
            })

    # Update state
    state["documents"] = processed_documents
    state["document_metadata"] = metadata_list
    state["current_node"] = "ingest"
    state["timestamp"] = datetime.now()

    logger.info(
        f"[INGEST NODE] Completed. Processed {len(processed_documents)} documents"
    )

    return state
