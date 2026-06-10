import heapq
from typing import Optional


def manhattan_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def build_edge_set_from_adjacency(
    adjacency: dict[tuple[int, int], list[tuple[int, int]]]
) -> set[tuple[int, int, int, int]]:
    """Build directed edge set from adjacency. This is the single source of truth for one-way."""
    edges = set()
    for (fx, fy), neighbors in adjacency.items():
        for (tx, ty) in neighbors:
            edges.add((fx, fy, tx, ty))
    return edges


def space_time_astar(
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    start: tuple[int, int],
    goal: tuple[int, int],
    start_time: int,
    reservation_table: dict[tuple[int, int, int], int],
    agv_id: int = -1,
    max_time: int = 200,
    edge_set: set[tuple[int, int, int, int]] | None = None,
) -> Optional[list[tuple[int, int, int]]]:
    """
    Space-Time A* with one-way enforcement at expansion time.

    One-way filtering happens DURING neighbor expansion — never post-hoc.
    If edge_set is provided, only edges in edge_set are traversable.
    If edge_set is None, adjacency alone determines reachability.
    """
    if start not in adjacency:
        return None
    if goal not in adjacency:
        return None

    initial = (start[0], start[1], start_time)
    g_score = {initial: 0}
    came_from: dict[tuple[int, int, int], tuple[int, int, int]] = {}

    counter = 0
    open_set = [(manhattan_distance(start, goal), counter, initial)]
    counter += 1
    closed = set()

    while open_set:
        _, _, current = heapq.heappop(open_set)
        if current in closed:
            continue
        closed.add(current)

        cx, cy, ct = current

        if (cx, cy) == goal:
            path = []
            node = current
            while node in came_from:
                path.append(node)
                node = came_from[node]
            path.append(node)
            path.reverse()
            return path

        if ct - start_time >= max_time:
            continue

        # Expand neighbors: ONLY those reachable via directed edges
        if edge_set is not None:
            # Use edge_set as the authoritative one-way filter
            neighbors = [(nx, ny) for (nx, ny) in adjacency.get((cx, cy), [])
                         if (cx, cy, nx, ny) in edge_set]
        else:
            neighbors = list(adjacency.get((cx, cy), []))

        # Wait-in-place is always a valid action
        neighbors.append((cx, cy))

        for nx, ny in neighbors:
            nt = ct + 1
            next_state = (nx, ny, nt)

            if next_state in closed:
                continue

            # Vertex conflict: cell occupied by another AGV at timestep nt
            occupant = reservation_table.get((nx, ny, nt))
            if occupant is not None and occupant != agv_id:
                continue

            # Edge conflict (swap): two AGVs crossing each other's cells
            if (nx, ny) != (cx, cy):
                swap_occupant = reservation_table.get((cx, cy, nt))
                if swap_occupant is not None and swap_occupant != agv_id:
                    if reservation_table.get((nx, ny, ct)) == swap_occupant:
                        continue

            tentative_g = g_score[current] + 1
            if next_state not in g_score or tentative_g < g_score[next_state]:
                g_score[next_state] = tentative_g
                h = manhattan_distance((nx, ny), goal)
                f = tentative_g + h
                came_from[next_state] = current
                heapq.heappush(open_set, (f, counter, next_state))
                counter += 1

    return None


def build_reservation_table(
    agv_paths: dict[int, list[tuple[int, int, int]]]
) -> dict[tuple[int, int, int], int]:
    """Build reservation table from all planned paths."""
    table: dict[tuple[int, int, int], int] = {}
    for agv_id, path in agv_paths.items():
        for waypoint in path:
            table[waypoint] = agv_id
    return table


def prune_expired_reservations(
    reservation_table: dict[tuple[int, int, int], int],
    current_timestep: int,
):
    """Remove reservations for past timesteps."""
    expired = [k for k in reservation_table if k[2] < current_timestep]
    for k in expired:
        del reservation_table[k]
