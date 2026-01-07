"""
Risk/Needs Checklist Node: Extract and track risk factors and criminogenic needs.

Implements YLS/CMI (Youth Level of Service/Case Management Inventory) framework:
- Prior and Current Offenses
- Family Circumstances/Parenting
- Education/Employment
- Peer Relations
- Substance Abuse
- Leisure/Recreation
- Personality/Behavior
- Attitudes/Orientation
"""

import logging
from typing import Dict, Any
import json

from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

from src.utils.state import SummarizerState
from src.config import settings

logger = logging.getLogger(__name__)

# YLS/CMI Domains
YLS_CMI_DOMAINS = [
    "Prior and Current Offenses",
    "Family Circumstances/Parenting",
    "Education/Employment",
    "Peer Relations",
    "Substance Abuse",
    "Leisure/Recreation",
    "Personality/Behavior",
    "Attitudes/Orientation"
]


def risk_needs_node(state: SummarizerState) -> SummarizerState:
    """
    Extract risk factors and criminogenic needs using YLS/CMI framework.

    This node:
    1. Analyzes case documents for risk indicators
    2. Identifies criminogenic needs requiring intervention
    3. Tracks changes over time (compared to prior assessments)
    4. Identifies protective factors
    5. Flags items needing attention

    Args:
        state: Current workflow state with case narrative

    Returns:
        Updated state with risk/needs checklist
    """
    logger.info("[RISK/NEEDS NODE] Analyzing risk factors and criminogenic needs")

    # Initialize LLM
    llm = ChatAnthropic(
        model=settings.primary_llm_model,
        temperature=settings.llm_temperature_factual
    )

    # Get case narrative from previous node
    case_narrative = state.get("case_narrative", "")
    extracted_facts = state.get("extracted_facts", [])

    if not case_narrative:
        logger.warning("No case narrative available for risk/needs analysis")
        state["risk_needs_checklist"] = {}
        return state

    # Construct context from narrative and facts
    facts_text = "\n".join([
        f"- {fact['fact']} ({fact.get('source', 'unknown')})"
        for fact in extracted_facts
    ])

    # YLS/CMI Analysis Prompt
    prompt = ChatPromptTemplate.from_template("""Based on the following case documents, identify risk factors and criminogenic needs
using the YLS/CMI (Youth Level of Service/Case Management Inventory) framework.

Case Narrative:
{narrative}

Key Facts:
{facts}

For each of the following domains, extract:
1. Risk factors present (with evidence from docs)
2. Current interventions addressing this domain
3. Change since last assessment (improved/worsened/stable/unknown)
4. Protective factors (strengths)
5. Needs (what interventions are needed)
6. Source citations for each point

Domains to analyze:
{domains}

Output structured JSON with this format for each domain:
{{
  "domain": "Domain Name",
  "risk_factors": [
    {{
      "factor": "Description of risk factor",
      "evidence": "Specific evidence from documents",
      "source": "Document citation"
    }}
  ],
  "interventions": ["List of current interventions"],
  "change": "IMPROVED/WORSENED/STABLE/UNKNOWN",
  "change_evidence": "Evidence of change",
  "protective_factors": ["List of strengths"],
  "needs": ["List of needed interventions"],
  "priority": "HIGH/MEDIUM/LOW"
}}

Respond with ONLY valid JSON (array of domain objects), no other text.
""")

    try:
        response = llm.invoke(
            prompt.format_messages(
                narrative=case_narrative,
                facts=facts_text,
                domains=", ".join(YLS_CMI_DOMAINS)
            )
        )

        risk_needs_data = json.loads(response.content)
        logger.info(f"Analyzed {len(risk_needs_data)} YLS/CMI domains")

        # Structure the results
        risk_needs_checklist = {
            "framework": "YLS/CMI",
            "assessment_date": state.get("timestamp", "").isoformat() if state.get("timestamp") else None,
            "domains": {item["domain"]: item for item in risk_needs_data},
            "summary": {
                "high_priority_needs": [],
                "protective_factors": [],
                "overall_change": "STABLE"
            }
        }

        # Extract high-priority needs and protective factors
        for domain_data in risk_needs_data:
            if domain_data.get("priority") == "HIGH":
                risk_needs_checklist["summary"]["high_priority_needs"].extend(
                    domain_data.get("needs", [])
                )
            risk_needs_checklist["summary"]["protective_factors"].extend(
                domain_data.get("protective_factors", [])
            )

        # Determine overall change trend
        changes = [d.get("change", "UNKNOWN") for d in risk_needs_data]
        if changes.count("IMPROVED") > changes.count("WORSENED"):
            risk_needs_checklist["summary"]["overall_change"] = "IMPROVED"
        elif changes.count("WORSENED") > changes.count("IMPROVED"):
            risk_needs_checklist["summary"]["overall_change"] = "WORSENED"

        state["risk_needs_checklist"] = risk_needs_checklist

        logger.info(
            f"[RISK/NEEDS NODE] Completed. "
            f"Overall change: {risk_needs_checklist['summary']['overall_change']}, "
            f"High-priority needs: {len(risk_needs_checklist['summary']['high_priority_needs'])}"
        )

        # Flag if significant negative change
        if risk_needs_checklist["summary"]["overall_change"] == "WORSENED":
            logger.warning("Significant negative change detected - supervisor alert recommended")
            state["requires_supervisor_alert"] = True

    except Exception as e:
        logger.error(f"Failed to analyze risk/needs: {e}")
        state["risk_needs_checklist"] = {
            "framework": "YLS/CMI",
            "error": str(e),
            "domains": {}
        }

    state["current_node"] = "risk_needs"
    return state
