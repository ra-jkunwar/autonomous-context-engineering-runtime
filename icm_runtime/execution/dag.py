"""
Stage Dependency Graph and Topological Sorter.
"""

from __future__ import annotations
from typing import Dict, List, Set
from icm_runtime.core.models import StageContract, ContextLayer


class StageDAG:
    """Computes dependency relationships and topological execution ordering for stages."""

    @classmethod
    def build_dependency_graph(cls, stages: Dict[str, StageContract]) -> Dict[str, List[str]]:
        """
        Builds a mapping from stage_id -> list of upstream stage_ids it depends on.
        Discovered by analyzing inputs pointing to '../<upstream_stage>/output/'.
        """
        graph: Dict[str, List[str]] = {sid: [] for sid in stages}

        for sid, contract in stages.items():
            for inp in contract.inputs:
                if inp.layer == ContextLayer.L4_WORKING:
                    # Check if path references another stage e.g. ../01_research/output/
                    for other_sid in stages:
                        if other_sid != sid and other_sid in inp.path:
                            if other_sid not in graph[sid]:
                                graph[sid].append(other_sid)

        return graph

    @classmethod
    def get_execution_order(cls, stages: Dict[str, StageContract]) -> List[str]:
        """
        Computes valid execution order respecting declared dependencies
        and fallback numerical order (order property).
        """
        graph = cls.build_dependency_graph(stages)
        visited = set()
        ordered = []

        # Sort candidate stages primarily by order
        sorted_stages = sorted(stages.keys(), key=lambda k: stages[k].order)

        def visit(node: str, path: Set[str]):
            if node in path:
                raise ValueError(f"Cyclic dependency detected involving stage '{node}'")
            if node not in visited:
                path.add(node)
                for dep in graph.get(node, []):
                    if dep in stages:
                        visit(dep, path)
                path.remove(node)
                visited.add(node)
                ordered.append(node)

        for sid in sorted_stages:
            if sid not in visited:
                visit(sid, set())

        return ordered
