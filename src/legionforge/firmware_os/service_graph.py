from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  FIRMWARE OS :: DETERMINISTIC SERVICE GRAPH
"""

from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Sequence


@dataclass(slots=True, frozen=True)
class ServiceNode:
    name: str
    depends_on: tuple[str, ...] = ()
    critical: bool = True
    startup_timeout_s: float = 30.0


def resolve_start_order(nodes: Sequence[ServiceNode]) -> tuple[str, ...]:
    if not nodes:
        raise ValueError("nodes must not be empty")

    node_map: dict[str, ServiceNode] = {}
    for node in nodes:
        name = node.name.strip()
        if not name:
            raise ValueError("service node name must not be empty")
        if name in node_map:
            raise ValueError(f"duplicate service node: {name}")
        node_map[name] = node

    indegree: dict[str, int] = {name: 0 for name in node_map}
    outgoing: dict[str, list[str]] = {name: [] for name in node_map}

    for name, node in node_map.items():
        deps = sorted(set(dep.strip() for dep in node.depends_on if dep.strip()))
        for dep in deps:
            if dep not in node_map:
                raise ValueError(f"service dependency missing: {name} -> {dep}")
            indegree[name] += 1
            outgoing[dep].append(name)

    heap: list[str] = []
    for name, degree in indegree.items():
        if degree == 0:
            heappush(heap, name)

    order: list[str] = []
    while heap:
        current = heappop(heap)
        order.append(current)
        for nxt in sorted(outgoing[current]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                heappush(heap, nxt)

    if len(order) != len(node_map):
        unresolved = sorted(name for name, degree in indegree.items() if degree > 0)
        raise ValueError(f"cyclic service dependencies detected: {', '.join(unresolved)}")
    return tuple(order)
