"""Optional simplified NetworkX drainage network propagation demonstration.

IMPORTANT: This is a simplified graph-based demonstration model showing relative
upstream backwater and downstream flow reduction. It is NOT a real municipal
hydraulic or hydrodynamic (e.g., SWMM) model.
"""

from __future__ import annotations

import networkx as nx

from .schemas import NetworkSegmentState, NetworkSimulationResult


def build_demo_drainage_graph() -> nx.DiGraph:
    """Construct a small directed acyclic graph (DAG) of connected drain segments."""
    graph = nx.DiGraph()
    segments = [
        ("DRAIN-A1", {"name": "Market Street Catch Basin A1", "role": "inlet", "catchment_factor": 0.65}),
        ("DRAIN-A2", {"name": "School Lane Inlet A2", "role": "inlet", "catchment_factor": 0.55}),
        ("DRAIN-SL1", {"name": "Old Bazaar Open Drain SL1 (Sensorless)", "role": "inlet", "catchment_factor": 0.50}),
        ("DRAIN-M1", {"name": "North Collector M1", "role": "collector", "catchment_factor": 0.35}),
        ("DRAIN-B2", {"name": "Station Road Culvert B2", "role": "trunk", "catchment_factor": 0.40}),
        ("DRAIN-C3", {"name": "Riverbank Underpass C3", "role": "outfall", "catchment_factor": 0.25}),
    ]
    graph.add_nodes_from(segments)
    graph.add_edges_from(
        [
            ("DRAIN-A1", "DRAIN-M1"),
            ("DRAIN-A2", "DRAIN-M1"),
            ("DRAIN-M1", "DRAIN-B2"),
            ("DRAIN-SL1", "DRAIN-B2"),
            ("DRAIN-B2", "DRAIN-C3"),
        ]
    )
    return graph


def simulate_network_propagation(
    blocked_segment_id: str = "DRAIN-M1",
    blockage_factor: float = 0.70,
    rainfall_mm_hr: float = 28.0,
) -> NetworkSimulationResult:
    """Demonstrate how a blockage in one segment affects connected upstream & downstream segments.

    Labeled explicitly as a simplified simulation, not a real municipal hydraulic model.
    """
    graph = build_demo_drainage_graph()
    if blocked_segment_id not in graph:
        blocked_segment_id = "DRAIN-M1"

    clamped_blockage = max(0.0, min(1.0, float(blockage_factor)))
    affected_downstream = sorted(nx.descendants(graph, blocked_segment_id))
    affected_upstream = sorted(nx.ancestors(graph, blocked_segment_id))

    # Compute baseline (unblocked) flows and blocked flows in topological order
    baseline_out: dict[str, float] = {}
    actual_out: dict[str, float] = {}
    local_inflows: dict[str, float] = {}

    for node in nx.topological_sort(graph):
        attrs = graph.nodes[node]
        local_runoff = round(8.0 + rainfall_mm_hr * attrs["catchment_factor"], 2)
        local_inflows[node] = local_runoff

        preds = list(graph.predecessors(node))
        base_in = local_runoff + sum(baseline_out[p] for p in preds)
        actual_in = local_runoff + sum(actual_out[p] for p in preds)

        seg_blockage = clamped_blockage if node == blocked_segment_id else 0.0
        baseline_out[node] = round(base_in, 2)
        actual_out[node] = round(actual_in * (1.0 - seg_blockage), 2)

    segments: list[NetworkSegmentState] = []
    for node in nx.topological_sort(graph):
        attrs = graph.nodes[node]
        seg_blockage = clamped_blockage if node == blocked_segment_id else 0.0
        deficit = round(max(0.0, baseline_out[node] - actual_out[node]), 2)

        if node == blocked_segment_id and clamped_blockage > 0.0:
            backwater = round(min(1.0, clamped_blockage * 0.95), 3)
            status = "blocked"
        elif node in affected_upstream and clamped_blockage > 0.0:
            dist = nx.shortest_path_length(graph, node, blocked_segment_id)
            backwater = round(min(1.0, clamped_blockage * (0.75 ** dist)), 3)
            status = "surcharged" if backwater >= 0.30 else "normal"
        elif node in affected_downstream and deficit > 0.5:
            backwater = 0.05
            status = "starved_downstream"
        else:
            backwater = 0.0
            status = "normal"

        segments.append(
            NetworkSegmentState(
                segment_id=node,
                name=attrs["name"],
                role=attrs["role"],
                blockage_factor=seg_blockage,
                local_inflow_lps=local_inflows[node],
                effective_outflow_lps=actual_out[node],
                upstream_backwater_risk=backwater,
                downstream_flow_deficit_lps=deficit,
                status=status,
            )
        )

    return NetworkSimulationResult(
        simulation_label="SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL",
        blocked_segment_id=blocked_segment_id,
        blockage_factor=clamped_blockage,
        rainfall_mm_hr=rainfall_mm_hr,
        segments=segments,
        affected_downstream_segments=affected_downstream,
        affected_upstream_segments=affected_upstream,
        is_simulated=True,
    )
