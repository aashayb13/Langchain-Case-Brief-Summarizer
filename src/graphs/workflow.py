"""
LangGraph Workflow Definition for Case Brief Summarizer.

This module defines the complete workflow graph with:
- 7 processing nodes
- Conditional routing based on state
- Human-in-the-loop approval (interrupt)
- PostgreSQL checkpointing for persistence
"""

import logging
from typing import Literal

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver

from src.utils.state import SummarizerState
from src.nodes import (
    ingest_node,
    deidentification_node,
    summarize_node,
    risk_needs_node,
    brief_generation_node,
    human_approval_node,
    distribution_node,
)
from src.config import settings

logger = logging.getLogger(__name__)


def create_case_brief_workflow(checkpointer=None):
    """
    Create the LangGraph workflow for case brief summarization.

    Workflow Structure:
    START → ingest → deidentification → summarize → risk_needs →
    brief_generation → human_approval → [conditional] → distribution/regenerate → END

    Args:
        checkpointer: Optional checkpointer for state persistence (PostgresSaver)

    Returns:
        Compiled StateGraph ready for execution
    """
    logger.info("Creating Case Brief Summarizer workflow")

    # Initialize the state graph
    workflow = StateGraph(SummarizerState)

    # Add all nodes to the graph
    workflow.add_node("ingest", ingest_node)
    workflow.add_node("deidentification", deidentification_node)
    workflow.add_node("summarize", summarize_node)
    workflow.add_node("risk_needs", risk_needs_node)
    workflow.add_node("brief_generation", brief_generation_node)
    workflow.add_node("human_approval", human_approval_node)
    workflow.add_node("distribution", distribution_node)

    # Define the workflow edges
    # Linear flow through processing nodes
    workflow.add_edge("ingest", "deidentification")
    workflow.add_edge("deidentification", "summarize")
    workflow.add_edge("summarize", "risk_needs")
    workflow.add_edge("risk_needs", "brief_generation")
    workflow.add_edge("brief_generation", "human_approval")

    # Conditional routing after human approval
    workflow.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "distribution": "distribution",      # If approved
            "regenerate": "brief_generation"      # If rejected
        }
    )

    # Distribution is the final step
    workflow.add_edge("distribution", END)

    # Set entry point
    workflow.set_entry_point("ingest")

    # Compile the graph
    if checkpointer:
        logger.info("Compiling workflow with PostgreSQL checkpointer")
        compiled_workflow = workflow.compile(checkpointer=checkpointer)
    else:
        logger.info("Compiling workflow without checkpointer (in-memory only)")
        compiled_workflow = workflow.compile()

    logger.info("Workflow compilation complete")

    return compiled_workflow


def route_after_approval(
    state: SummarizerState
) -> Literal["distribution", "regenerate"]:
    """
    Conditional routing after human approval.

    Routes to:
    - "distribution" if approved
    - "regenerate" if rejected (loops back to brief generation)

    Args:
        state: Current workflow state

    Returns:
        Next node name
    """
    approved = state.get("human_approved", False)

    if approved:
        logger.info("Routing to distribution (briefs approved)")
        return "distribution"
    else:
        rejection_reason = state.get("rejection_reason", "No reason provided")
        logger.warning(f"Routing to regenerate (briefs rejected: {rejection_reason})")
        return "regenerate"


def create_checkpointer():
    """
    Create a PostgreSQL checkpointer for workflow state persistence.

    This enables:
    - Workflow resumption after interrupts
    - Audit trail of workflow execution
    - Time-travel to see AI-generated vs staff-edited versions

    Returns:
        PostgresSaver instance
    """
    try:
        from psycopg import Connection

        # Create connection
        connection_string = settings.postgres_url
        conn = Connection.connect(connection_string, autocommit=True)

        # Create checkpointer
        checkpointer = PostgresSaver(conn)

        # Initialize database schema
        checkpointer.setup()

        logger.info(f"PostgreSQL checkpointer initialized: {settings.postgres_host}")
        return checkpointer

    except Exception as e:
        logger.error(f"Failed to create PostgreSQL checkpointer: {e}")
        logger.warning("Proceeding without checkpointing (in-memory only)")
        return None


def visualize_workflow(workflow):
    """
    Generate a visualization of the workflow graph.

    Useful for documentation and debugging.

    Args:
        workflow: Compiled workflow graph

    Returns:
        Mermaid diagram string
    """
    try:
        # Get Mermaid diagram
        diagram = workflow.get_graph().draw_mermaid()
        logger.info("Generated workflow visualization")
        return diagram
    except Exception as e:
        logger.error(f"Failed to generate visualization: {e}")
        return None


# Example workflow configuration for different use cases
WORKFLOW_CONFIGS = {
    "standard": {
        "description": "Standard workflow with full processing and human approval",
        "skip_nodes": [],
        "auto_approve": False,
    },
    "testing": {
        "description": "Testing mode with auto-approval (NO HUMAN REVIEW - DEV ONLY)",
        "skip_nodes": [],
        "auto_approve": True,
    },
    "quick_summary": {
        "description": "Quick summary without risk/needs analysis",
        "skip_nodes": ["risk_needs"],
        "auto_approve": False,
    }
}


def create_workflow_for_config(config_name: str = "standard"):
    """
    Create a workflow with a specific configuration.

    Args:
        config_name: One of ["standard", "testing", "quick_summary"]

    Returns:
        Compiled workflow
    """
    config = WORKFLOW_CONFIGS.get(config_name)

    if not config:
        logger.warning(f"Unknown config: {config_name}, using standard")
        config = WORKFLOW_CONFIGS["standard"]

    logger.info(f"Creating workflow with config: {config_name} - {config['description']}")

    # For now, just create standard workflow
    # In production, you could modify the graph based on config
    checkpointer = create_checkpointer()
    workflow = create_case_brief_workflow(checkpointer)

    return workflow


if __name__ == "__main__":
    # Test workflow creation
    workflow = create_workflow_for_config("standard")
    print("Workflow created successfully")

    # Visualize
    diagram = visualize_workflow(workflow)
    if diagram:
        print("\nWorkflow Diagram (Mermaid):")
        print(diagram)
