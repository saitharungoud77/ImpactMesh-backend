"""LangGraph workflow: plan -> (database | api | pipeline in parallel) -> rca -> resolution."""
from langgraph.graph import END, START, StateGraph

from app.agents import api_agent, database_agent, pipeline_agent, rca_agent, resolution_agent
from app.agents.state import InvestigationState
from app.core import sources, systems
from app.core.events import publish

KEYWORDS = {
    "database": ("database", "table", "duplicate", "null", "email", "customer", "schema", "data type", "sql"),
    "api": ("api", "endpoint", "request", "latency", "502", "500", "auth", "payment"),
    "pipeline": ("pipeline", "etl", "job", "load", "file", "ingest", "schema change"),
}


def plan(state: InvestigationState) -> dict:
    """Use the scope the user picked; otherwise infer it from the prompt (all agents if unclear)."""
    text = state["prompt"].lower()
    inferred = [a for a, words in KEYWORDS.items() if any(w in text for w in words)]
    scope = state.get("scope") or (list(KEYWORDS) if "root cause" in text or not inferred else inferred)
    chosen = sources.get(state["source_id"]) if state.get("source_id") is not None else None
    src = sources.public(chosen or sources.active())
    allowed = systems.agents_for(src)  # API / Pipeline only where an API or pipeline is linked
    dropped = [a for a in scope if a not in allowed]
    scope = [a for a in scope if a in allowed] or ["database"]
    if dropped:
        publish(state["inv_id"], "orchestrator", "log",
                f"Skipped {', '.join(dropped)}: nothing of that kind is linked to {src['name']}.")
    publish(state["inv_id"], "orchestrator", "log",
            f"Plan: run {', '.join(scope)} agents on {src['name']} ({src['schema']}), then root cause and resolution.")
    return {"scope": scope, "source": src}


def build():
    g = StateGraph(InvestigationState)
    g.add_node("plan", plan)
    g.add_node("database", database_agent.run)
    g.add_node("api", api_agent.run)
    g.add_node("pipeline", pipeline_agent.run)
    g.add_node("rca", rca_agent.run)
    g.add_node("resolution", resolution_agent.run)
    g.add_edge(START, "plan")
    for agent in ("database", "api", "pipeline"):
        g.add_edge("plan", agent)
        g.add_edge(agent, "rca")
    g.add_edge("rca", "resolution")
    g.add_edge("resolution", END)
    return g.compile()


workflow = build()
