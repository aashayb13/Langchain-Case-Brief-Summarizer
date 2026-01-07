"""
Document ingestion pipeline for case documents.
Handles loading, metadata extraction, and parent-child chunking.
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
    UnstructuredPDFLoader,
    JSONLoader,
    CSVLoader,
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_anthropic import ChatAnthropic

from src.config import settings

logger = logging.getLogger(__name__)


class DocumentIngestionPipeline:
    """
    Handles document loading, metadata extraction, and text splitting.

    Supports multiple document types:
    - PDF (regular and OCR for scanned documents)
    - Word documents (.docx)
    - Text files
    - JSON/CSV for structured data
    """

    def __init__(self):
        self.llm = ChatAnthropic(
            model=settings.fallback_llm_model,  # Use Haiku for metadata extraction
            temperature=0.2
        )
        self.supported_extensions = {
            '.pdf': self._load_pdf,
            '.docx': self._load_docx,
            '.txt': self._load_text,
            '.json': self._load_json,
            '.csv': self._load_csv,
        }

    def ingest_document(
        self,
        file_path: str,
        case_id: str,
        user_metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Ingest a single document: load, extract metadata, validate.

        Args:
            file_path: Path to the document
            case_id: Case identifier
            user_metadata: Optional user-provided metadata

        Returns:
            Dict with document data and extracted metadata
        """
        logger.info(f"Ingesting document: {file_path}")

        # Validate file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document not found: {file_path}")

        # Identify document type
        file_ext = Path(file_path).suffix.lower()
        if file_ext not in self.supported_extensions:
            raise ValueError(f"Unsupported file type: {file_ext}")

        # Load document
        loader_func = self.supported_extensions[file_ext]
        try:
            documents = loader_func(file_path)
        except Exception as e:
            logger.error(f"Failed to load document {file_path}: {e}")
            raise

        # Extract metadata using LLM if not provided
        metadata = self._extract_metadata(documents, file_path, user_metadata)
        metadata["case_id"] = case_id
        metadata["file_path"] = file_path
        metadata["file_extension"] = file_ext
        metadata["ingestion_timestamp"] = datetime.now().isoformat()

        # Combine document text
        full_text = "\n\n".join([doc.page_content for doc in documents])

        return {
            "path": file_path,
            "type": metadata.get("document_type", "other"),
            "date": metadata.get("document_date"),
            "author": metadata.get("author"),
            "text": full_text,
            "metadata": metadata,
            "raw_documents": documents
        }

    def _load_pdf(self, file_path: str) -> List[Document]:
        """Load PDF document, with OCR fallback for scanned PDFs."""
        try:
            # Try regular PDF loader first
            loader = PyPDFLoader(file_path)
            documents = loader.load()

            # Check if extraction was successful (not empty or very short)
            if documents and len(documents[0].page_content.strip()) > 50:
                logger.info(f"Loaded PDF with PyPDFLoader: {file_path}")
                return documents
            else:
                # Fallback to OCR for scanned documents
                logger.warning(f"PDF appears scanned, using OCR: {file_path}")
                return self._load_pdf_with_ocr(file_path)

        except Exception as e:
            logger.warning(f"PyPDFLoader failed, trying OCR: {e}")
            return self._load_pdf_with_ocr(file_path)

    def _load_pdf_with_ocr(self, file_path: str) -> List[Document]:
        """Load scanned PDF using OCR."""
        loader = UnstructuredPDFLoader(file_path, mode="elements")
        documents = loader.load()
        logger.info(f"Loaded PDF with OCR: {file_path}")
        return documents

    def _load_docx(self, file_path: str) -> List[Document]:
        """Load Word document."""
        loader = Docx2txtLoader(file_path)
        documents = loader.load()
        logger.info(f"Loaded DOCX: {file_path}")
        return documents

    def _load_text(self, file_path: str) -> List[Document]:
        """Load plain text file."""
        loader = TextLoader(file_path, encoding="utf-8")
        documents = loader.load()
        logger.info(f"Loaded TXT: {file_path}")
        return documents

    def _load_json(self, file_path: str) -> List[Document]:
        """Load JSON file (for structured data like drug tests)."""
        loader = JSONLoader(file_path, jq_schema=".", text_content=False)
        documents = loader.load()
        logger.info(f"Loaded JSON: {file_path}")
        return documents

    def _load_csv(self, file_path: str) -> List[Document]:
        """Load CSV file (for structured data like program reports)."""
        loader = CSVLoader(file_path)
        documents = loader.load()
        logger.info(f"Loaded CSV: {file_path}")
        return documents

    def _extract_metadata(
        self,
        documents: List[Document],
        file_path: str,
        user_metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Extract metadata from document content using LLM.

        Metadata includes:
        - document_type: case_note, transcript, assessment, etc.
        - document_date: When the document was created or refers to
        - author: Who wrote it
        - sensitivity: public, staff, clinical, court_only
        """
        # Start with user-provided metadata
        metadata = user_metadata.copy() if user_metadata else {}

        # Extract from filename if standardized
        filename = Path(file_path).stem
        metadata["filename"] = filename

        # If key metadata already provided, return early
        if all(k in metadata for k in ["document_type", "document_date", "author"]):
            return metadata

        # Use LLM to extract metadata from content
        sample_text = "\n".join([doc.page_content for doc in documents[:3]])[:2000]

        prompt = f"""Analyze this document excerpt and extract metadata.

Document Excerpt:
{sample_text}

Extract the following in JSON format:
- document_type: One of [case_note, transcript, clinical_assessment, school_report, program_report, drug_test, family_meeting_notes, other]
- document_date: The date this document was created or refers to (YYYY-MM-DD format, or null)
- author: Who wrote this document (name/role, or null if not mentioned)
- sensitivity: One of [public, staff, clinical, court_only]

Respond with ONLY valid JSON, no other text.
"""

        try:
            response = self.llm.invoke(prompt)
            import json
            extracted = json.loads(response.content)
            metadata.update(extracted)
            logger.info(f"Extracted metadata via LLM: {extracted}")
        except Exception as e:
            logger.warning(f"Failed to extract metadata via LLM: {e}")
            # Set defaults
            metadata.setdefault("document_type", "other")
            metadata.setdefault("sensitivity", "staff")

        return metadata


def create_parent_child_splitter() -> tuple:
    """
    Create parent and child text splitters for parent-child chunking.

    Parent chunks: 1500 tokens (full context for summaries)
    Child chunks: 300 tokens (precise retrieval for citations)

    Returns:
        Tuple of (parent_splitter, child_splitter)
    """
    # Parent splitter - larger chunks for context
    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.parent_chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    # Child splitter - smaller chunks for precise retrieval
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.child_chunk_size,
        chunk_overlap=50,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    logger.info(
        f"Created parent-child splitters: "
        f"parent={settings.parent_chunk_size}, child={settings.child_chunk_size}"
    )

    return parent_splitter, child_splitter


def split_documents_parent_child(
    documents: List[Document]
) -> tuple[List[Document], List[Document]]:
    """
    Split documents using parent-child strategy.

    Args:
        documents: List of documents to split

    Returns:
        Tuple of (parent_chunks, child_chunks)
    """
    parent_splitter, child_splitter = create_parent_child_splitter()

    # Create parent chunks
    parent_chunks = parent_splitter.split_documents(documents)

    # Create child chunks from each parent
    child_chunks = []
    for i, parent in enumerate(parent_chunks):
        children = child_splitter.split_documents([parent])
        # Link children to parent via metadata
        for child in children:
            child.metadata["parent_id"] = i
        child_chunks.extend(children)

    logger.info(
        f"Split into {len(parent_chunks)} parent chunks "
        f"and {len(child_chunks)} child chunks"
    )

    return parent_chunks, child_chunks
