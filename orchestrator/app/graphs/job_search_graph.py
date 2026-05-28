from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from motor.motor_asyncio import AsyncIOMotorCollection

from app.nodes.browser_agent_node import build_browser_agent_node
from app.nodes.decision_node import build_decision_node
from app.nodes.extract_node import build_extract_node
from app.nodes.memory_check_node import build_memory_check_node
from app.nodes.memory_store_node import build_memory_store_node
from app.nodes.navigate_node import build_navigate_node
from app.nodes.save_node import build_save_node
from app.nodes.validation_node import build_validation_node, validation_router


class JobSearchState(TypedDict, total=False):
    job_id: str
    url: str
    status: str
    page_title: str
    page_content: str
    page_structure: str
    error: str
    browser_launch_duration_seconds: float
    retry_count: int
    memory_context: str
    page_knowledge: dict | None
    similar_workflows: list
    execution_strategy: str
    use_session: bool
    decision_reason: str
    validation_passed: bool
    duration_seconds: float


def build_job_search_graph(
    results_collection: AsyncIOMotorCollection,
    checkpointer,
    node_duration_histogram,
    checkpoint_counter,
):
    legacy_nodes = {
        "navigate_node": build_navigate_node(node_duration_histogram, checkpoint_counter),
        "extract_node": build_extract_node(node_duration_histogram, checkpoint_counter),
        "save_node": build_save_node(
            results_collection, node_duration_histogram, checkpoint_counter
        ),
    }

    graph = StateGraph(JobSearchState)
    graph.add_node(
        "memory_check_node",
        build_memory_check_node(node_duration_histogram, checkpoint_counter),
    )
    graph.add_node(
        "decision_node",
        build_decision_node(node_duration_histogram, checkpoint_counter),
    )
    graph.add_node(
        "browser_agent_node",
        build_browser_agent_node(
            node_duration_histogram, checkpoint_counter, legacy_nodes
        ),
    )
    graph.add_node(
        "validation_node",
        build_validation_node(node_duration_histogram, checkpoint_counter),
    )
    graph.add_node(
        "memory_store_node",
        build_memory_store_node(
            results_collection, node_duration_histogram, checkpoint_counter
        ),
    )

    graph.add_edge(START, "memory_check_node")
    graph.add_edge("memory_check_node", "decision_node")
    graph.add_edge("decision_node", "browser_agent_node")
    graph.add_edge("browser_agent_node", "validation_node")
    graph.add_conditional_edges(
        "validation_node",
        validation_router,
        {
            "browser_agent_node": "browser_agent_node",
            "memory_store_node": "memory_store_node",
        },
    )
    graph.add_edge("memory_store_node", END)

    return graph.compile(checkpointer=checkpointer)
