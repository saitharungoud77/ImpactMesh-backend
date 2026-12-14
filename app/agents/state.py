"""Shared LangGraph state for one investigation."""
import operator
from typing import Annotated, TypedDict


class InvestigationState(TypedDict, total=False):
    inv_id: str
    prompt: str
    scope: list[str]                                    # subset of ["database", "api", "pipeline"]
    findings: Annotated[list[dict], operator.add]       # appended by the three detection agents
    stats: Annotated[dict, lambda a, b: {**a, **b}]     # per-agent counters
    root_cause: dict
    fixes: list[dict]
    source: dict                                        # public view of the data source investigated
    source_id: int                                      # optional: investigate this source, not the active one
