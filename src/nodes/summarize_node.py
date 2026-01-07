"""
Summarize Node: Create comprehensive summary of case developments.

Implements map-reduce strategy for large document sets:
- Map: Summarize each document individually
- Reduce: Combine into chronological narrative
- Maintains source citations for all facts
"""

import logging
from typing import List, Dict, Any
from datetime import datetime

from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

from src.utils.state import SummarizerState
from src.config import settings

logger = logging.getLogger(__name__)


def summarize_node(state: SummarizerState) -> SummarizerState:
    """
    Summarize case documents with map-reduce strategy.

    This node:
    1. Maps: Summarizes each document individually with citations
    2. Reduces: Combines summaries into chronological narrative
    3. Extracts key facts, events, and changes
    4. Maintains source citations for all claims

    Args:
        state: Current workflow state with documents

    Returns:
        Updated state with extracted facts and summary
    """
    logger.info("[SUMMARIZE NODE] Starting document summarization")

    # Initialize LLM
    llm = ChatAnthropic(
        model=settings.primary_llm_model,
        temperature=settings.llm_temperature_factual  # 0.3 for factual consistency
    )

    documents = state.get("documents", [])

    if not documents:
        logger.warning("No documents to summarize")
        state["extracted_facts"] = []
        return state

    # MAP PHASE: Summarize each document
    logger.info(f"MAP PHASE: Summarizing {len(documents)} documents individually")
    document_summaries = []

    map_prompt = ChatPromptTemplate.from_template("""Summarize the following case document, focusing on:
1. Key developments and events
2. Progress or setbacks
3. Current status
4. Any concerns or needs identified

Document Type: {doc_type}
Document Date: {doc_date}
Document:
{document_text}

For EVERY fact, include the source citation in parentheses: ({doc_name}, {doc_date})

Use clear, professional juvenile justice terminology. Be objective and factual.

Summary:""")

    for doc in documents:
        doc_text = doc.get("text", "")
        doc_name = doc.get("path", "unknown").split("/")[-1]
        doc_type = doc.get("type", "unknown")
        doc_date = doc.get("date", "unknown")

        # Truncate if very long
        if len(doc_text) > 15000:
            doc_text = doc_text[:15000] + "...[truncated]"

        try:
            response = llm.invoke(
                map_prompt.format_messages(
                    doc_type=doc_type,
                    doc_date=doc_date,
                    doc_name=doc_name,
                    document_text=doc_text
                )
            )
            summary = response.content
            document_summaries.append({
                "document": doc_name,
                "date": doc_date,
                "type": doc_type,
                "summary": summary
            })
            logger.info(f"Summarized: {doc_name}")
        except Exception as e:
            logger.error(f"Failed to summarize {doc_name}: {e}")

    # REDUCE PHASE: Combine summaries
    logger.info("REDUCE PHASE: Combining summaries into chronological narrative")

    # Sort by date
    document_summaries.sort(
        key=lambda x: x.get("date", ""),
        reverse=False  # Chronological order
    )

    # Combine summaries
    combined_text = "\n\n---\n\n".join([
        f"**{s['document']}** ({s['date']}, {s['type']})\n{s['summary']}"
        for s in document_summaries
    ])

    reduce_prompt = ChatPromptTemplate.from_template("""Combine these document summaries into a comprehensive chronological case narrative.

Requirements:
1. Organize chronologically by date
2. Remove redundancy while preserving all unique facts
3. Maintain ALL source citations (document name, date)
4. Identify themes across documents (progress areas, setbacks, emerging needs)
5. Create a coherent narrative of case developments

Document Summaries:
{summaries}

Case Narrative:""")

    try:
        response = llm.invoke(
            reduce_prompt.format_messages(summaries=combined_text)
        )
        case_narrative = response.content
        logger.info("Successfully created combined case narrative")
    except Exception as e:
        logger.error(f"Failed to combine summaries: {e}")
        # Fallback to concatenated summaries
        case_narrative = combined_text

    # EXTRACT KEY FACTS
    logger.info("Extracting key facts from narrative")

    extract_prompt = ChatPromptTemplate.from_template("""Extract key facts from this case narrative.

For each fact, provide:
- fact: The factual statement
- category: One of [event, progress, setback, status, concern, need]
- date: When it occurred (if mentioned)
- source: Citation (document name, date)
- importance: high/medium/low

Narrative:
{narrative}

Respond with JSON array of objects. Example:
[
  {{
    "fact": "Youth completed 10 community service hours",
    "category": "progress",
    "date": "2024-03-15",
    "source": "Progress Report, 3/15/24",
    "importance": "medium"
  }}
]

Respond with ONLY valid JSON, no other text.
""")

    try:
        response = llm.invoke(
            extract_prompt.format_messages(narrative=case_narrative)
        )
        import json
        extracted_facts = json.loads(response.content)
        logger.info(f"Extracted {len(extracted_facts)} key facts")
    except Exception as e:
        logger.error(f"Failed to extract facts: {e}")
        extracted_facts = []

    # Update state
    state["case_narrative"] = case_narrative
    state["document_summaries"] = document_summaries
    state["extracted_facts"] = extracted_facts
    state["current_node"] = "summarize"

    logger.info(
        f"[SUMMARIZE NODE] Completed. "
        f"Created narrative from {len(documents)} documents, "
        f"extracted {len(extracted_facts)} facts"
    )

    return state
