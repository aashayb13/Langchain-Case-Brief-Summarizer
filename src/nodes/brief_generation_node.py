"""
Role-Specific Brief Generation Node: Create tailored briefs for each stakeholder.

Generates 4 role-specific briefs:
1. Probation Officer (PO): Compliance and behavior focus
2. Clinician: Mental health and therapeutic progress
3. Court: Legal compliance and recommendations
4. Family: Plain language, positive framing
"""

import logging
from typing import Dict, Any
import textstat

from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

from src.utils.state import SummarizerState, ROLE_DEFINITIONS
from src.config import settings

logger = logging.getLogger(__name__)


def brief_generation_node(state: SummarizerState) -> SummarizerState:
    """
    Generate role-specific briefs with appropriate content, tone, and sensitivity.

    This node creates 4 different briefs:
    - PO Brief: Compliance, behavior, program participation
    - Clinician Brief: Mental health, trauma, therapeutic progress
    - Court Brief: Legal compliance, case progress, recommendations
    - Family Brief: Positive progress, plain language, encouraging

    Args:
        state: Current workflow state with narrative and risk/needs

    Returns:
        Updated state with generated briefs
    """
    logger.info("[BRIEF GENERATION NODE] Generating role-specific briefs")

    # Initialize LLM
    llm = ChatAnthropic(
        model=settings.primary_llm_model,
        temperature=settings.llm_temperature_creative  # 0.4 for varied phrasing
    )

    # Get data from state
    case_narrative = state.get("case_narrative", "")
    risk_needs = state.get("risk_needs_checklist", {})
    case_id = state.get("case_id", "Unknown")

    if not case_narrative:
        logger.warning("No case narrative available for brief generation")
        state["briefs"] = {}
        return state

    briefs = {}

    # Generate brief for each role
    for role, role_def in ROLE_DEFINITIONS.items():
        logger.info(f"Generating brief for: {role}")

        try:
            brief = generate_role_brief(
                llm=llm,
                role=role,
                role_def=role_def,
                case_narrative=case_narrative,
                risk_needs=risk_needs,
                case_id=case_id
            )

            # Validate readability for Family brief
            if role == "Family":
                grade_level = textstat.flesch_kincaid_grade(brief)
                logger.info(f"Family brief reading level: {grade_level}")

                if grade_level > settings.family_brief_max_grade_level:
                    logger.warning(
                        f"Family brief exceeds target reading level "
                        f"({grade_level} > {settings.family_brief_max_grade_level}). "
                        f"Attempting simplification..."
                    )
                    brief = simplify_family_brief(llm, brief, grade_level)

            briefs[role] = brief
            logger.info(f"Generated {role} brief ({len(brief)} chars)")

        except Exception as e:
            logger.error(f"Failed to generate {role} brief: {e}")
            briefs[role] = f"[Error generating brief: {e}]"

    state["briefs"] = briefs
    state["current_node"] = "brief_generation"

    logger.info(
        f"[BRIEF GENERATION NODE] Completed. Generated {len(briefs)} briefs"
    )

    return state


def generate_role_brief(
    llm: ChatAnthropic,
    role: str,
    role_def: Dict[str, Any],
    case_narrative: str,
    risk_needs: Dict[str, Any],
    case_id: str
) -> str:
    """Generate a brief for a specific role."""

    # Role-specific prompts
    if role == "Family":
        prompt = ChatPromptTemplate.from_template("""Create a case update brief for the youth's family.

Case ID: {case_id}

Case Summary:
{narrative}

Risk/Needs Info:
{risk_needs}

Guidelines:
- Use plain, supportive language (6th-8th grade reading level)
- Focus on positive progress and achievements
- Explain next steps in simple terms
- NO clinical diagnoses or jargon (use plain language: "attention difficulties" not "ADHD")
- NO victim details or legal specifics
- NO technical legal or medical terms
- Encourage family involvement
- Cite sources for key facts (in plain language)
- Be encouraging and hopeful

Structure:
1. **Recent Progress** - What's going well
2. **Current Activities** - School, programs, counseling (in simple terms)
3. **Areas for Growth** - Challenges with positive framing
4. **Next Steps** - Upcoming events, what to expect
5. **How Families Can Help** - Specific, actionable suggestions

Write in a warm, supportive tone. Remember: this is for family members who love this young person.

Family Brief:""")

    elif role == "PO":
        prompt = ChatPromptTemplate.from_template("""Create a case update brief for the Probation Officer.

Case ID: {case_id}

Case Summary:
{narrative}

Risk/Needs Assessment:
{risk_needs}

Focus Areas:
- Compliance with probation conditions
- Behavior and conduct
- Program participation and attendance
- Court dates and legal obligations
- Violations or concerns
- Progress toward case goals

Structure:
1. **Compliance Status**
2. **Behavioral Observations**
3. **Program Participation**
4. **Risk/Needs Update**
5. **Upcoming Obligations**
6. **Recommendations**

Tone: Professional, objective, focused on supervision and accountability.
Include source citations for all factual claims.

Probation Officer Brief:""")

    elif role == "Clinician":
        prompt = ChatPromptTemplate.from_template("""Create a case update brief for the Clinician.

Case ID: {case_id}

Case Summary:
{narrative}

Risk/Needs Assessment:
{risk_needs}

Focus Areas:
- Mental health status and diagnoses
- Trauma history and PTSD symptoms
- Treatment progress and therapeutic interventions
- Medication compliance and effectiveness
- Behavioral health concerns
- Therapeutic recommendations

Structure:
1. **Clinical Summary**
2. **Diagnoses and Treatment**
3. **Therapeutic Progress**
4. **Behavioral Health Status**
5. **Risk Factors** (suicide, self-harm, aggression)
6. **Clinical Recommendations**

Tone: Clinical, professional, DSM-5 aligned. Use appropriate clinical terminology.
Include source citations for all clinical observations.

Clinician Brief:""")

    else:  # Court
        prompt = ChatPromptTemplate.from_template("""Create a case update brief for the Court.

Case ID: {case_id}

Case Summary:
{narrative}

Risk/Needs Assessment:
{risk_needs}

Focus Areas:
- Legal compliance and court order adherence
- Charge details and case progress
- Program completion and requirements
- Risk assessment
- Restitution and community service status
- Recommendations for disposition or modification

Structure:
1. **Case Status**
2. **Compliance with Court Orders**
3. **Program Progress**
4. **Risk Assessment Summary**
5. **Mitigating and Aggravating Factors**
6. **Recommendations**

Tone: Formal, legal, comprehensive. Appropriate for judicial review.
Include source citations for all factual claims.

Court Brief:""")

    # Format risk/needs for inclusion
    risk_needs_text = format_risk_needs_for_role(risk_needs, role)

    # Generate brief
    response = llm.invoke(
        prompt.format_messages(
            case_id=case_id,
            narrative=case_narrative,
            risk_needs=risk_needs_text
        )
    )

    return response.content


def format_risk_needs_for_role(risk_needs: Dict[str, Any], role: str) -> str:
    """Format risk/needs data appropriately for each role."""

    if not risk_needs or "domains" not in risk_needs:
        return "No risk/needs assessment available."

    domains = risk_needs.get("domains", {})
    summary = risk_needs.get("summary", {})

    if role == "Family":
        # Simplified, strength-based
        protective = summary.get("protective_factors", [])
        return f"Strengths: {', '.join(protective[:5]) if protective else 'Showing progress in multiple areas'}"

    elif role in ["PO", "Court"]:
        # Full risk/needs with focus on supervision
        lines = [f"Overall Change: {summary.get('overall_change', 'Unknown')}"]
        lines.append(f"High-Priority Needs: {', '.join(summary.get('high_priority_needs', [])[:3])}")

        for domain_name, domain_data in list(domains.items())[:4]:
            lines.append(f"\n{domain_name}: {domain_data.get('change', 'Unknown')}")
            if domain_data.get("risk_factors"):
                lines.append(f"  - {domain_data['risk_factors'][0].get('factor', '')}")

        return "\n".join(lines)

    else:  # Clinician
        # Full clinical detail
        lines = []
        for domain_name, domain_data in domains.items():
            if domain_name in ["Personality/Behavior", "Substance Abuse", "Family Circumstances/Parenting"]:
                lines.append(f"\n{domain_name}:")
                for rf in domain_data.get("risk_factors", [])[:2]:
                    lines.append(f"  - {rf.get('factor', '')}")
                for interv in domain_data.get("interventions", [])[:2]:
                    lines.append(f"  - Current: {interv}")

        return "\n".join(lines) if lines else "See full risk/needs assessment."


def simplify_family_brief(llm: ChatAnthropic, brief: str, current_grade: float) -> str:
    """Simplify family brief to meet reading level requirement."""

    simplify_prompt = ChatPromptTemplate.from_template("""This family brief has a reading level of {grade} which is too high.
Please rewrite it to be at a 6th-8th grade reading level.

Guidelines:
- Use shorter sentences
- Replace complex words with simple ones
- Remove jargon
- Keep the same information and tone
- Stay positive and encouraging

Original Brief:
{brief}

Simplified Brief:""")

    response = llm.invoke(
        simplify_prompt.format_messages(
            grade=current_grade,
            brief=brief
        )
    )

    simplified = response.content

    # Verify improvement
    new_grade = textstat.flesch_kincaid_grade(simplified)
    logger.info(f"Simplified from grade {current_grade} to {new_grade}")

    return simplified
