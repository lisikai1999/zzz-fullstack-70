"""
Deadlock prevention via banker's algorithm (full execution simulation)
and min-cost yielding for resolution.
"""
from typing import Optional
from algorithms.space_time_astar import space_time_astar, manhattan_distance


def compute_yield_cost(
    agv: dict,
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
) -> float:
    """
    Cost of making this AGV yield. Lower = cheaper to reroute.
    Factors: remaining path (short = expensive), priority (high = expensive), battery (low = expensive).
    """
    aid = agv["id"]
    path = agv_paths.get(aid, [])
    idx = current_step_index.get(aid, 0)
    remaining = len(path) - idx

    if remaining <= 1:
        return float("inf")

    # Inverse remaining: almost-done AGV is most expensive to disrupt
    path_cost = 1.0 / remaining

    task_priority = agv.get("_task_priority", 5)
    priority_cost = (10 - task_priority) / 10.0

    battery_cost = (100 - agv.get("battery_level", 100)) / 200.0

    return path_cost + priority_cost + battery_cost


def is_safe_state(
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    reservation_table: dict[tuple[int, int, int], int],
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    current_timestep: int,
    edge_set: set | None = None,
) -> bool:
    """
    Banker's algorithm: simulate the COMPLETE execution sequence.

    Simulate all AGVs advancing along their planned paths tick-by-tick.
    At each simulated tick:
      - Advance AGVs whose next cell is free (not blocked by others at that timestep)
      - An AGV that reaches its goal is "finished" and releases all future reservations
    State is safe if ALL moving AGVs eventually finish within bounded time.
    """
    moving = [(a["id"], a) for a in agvs
              if a["status"] == "moving" and a["id"] in agv_paths]
    if not moving:
        return True

    # Copy state for simulation
    sim_index = dict(current_step_index)
    sim_finished = set()
    max_sim_ticks = 0
    for aid, _ in moving:
        path = agv_paths.get(aid, [])
        remaining = len(path) - sim_index.get(aid, 0)
        max_sim_ticks = max(max_sim_ticks, remaining)

    # Cap simulation to prevent infinite loops
    max_sim_ticks = min(max_sim_ticks + 10, 300)

    for tick in range(max_sim_ticks):
        if len(sim_finished) == len(moving):
            return True

        all_blocked = True

        for aid, agv in moving:
            if aid in sim_finished:
                continue

            path = agv_paths.get(aid, [])
            idx = sim_index.get(aid, 0)

            # Already at end of path -> finished
            if idx >= len(path) - 1:
                sim_finished.add(aid)
                continue

            next_wp = path[idx + 1]

            # Check if next cell is blocked by another unfinished AGV
            blocker = reservation_table.get(next_wp)
            blocked = (blocker is not None and blocker != aid and blocker not in sim_finished)

            if not blocked:
                # Also check: is another AGV physically sitting on next_wp at this sim step?
                physically_blocked = False
                for other_id, other_agv in moving:
                    if other_id == aid or other_id in sim_finished:
                        continue
                    other_path = agv_paths.get(other_id, [])
                    other_idx = sim_index.get(other_id, 0)
                    if other_idx < len(other_path):
                        other_pos = other_path[other_idx]
                        if (other_pos[0], other_pos[1]) == (next_wp[0], next_wp[1]):
                            # Check timestep overlap
                            if other_pos[2] == next_wp[2]:
                                physically_blocked = True
                                break
                if physically_blocked:
                    blocked = True

            if not blocked:
                sim_index[aid] = idx + 1
                all_blocked = False
                # Check if reached goal
                if idx + 1 >= len(path) - 1:
                    sim_finished.add(aid)

        # If no AGV could advance, check if remaining ones are all deadlocked
        if all_blocked and len(sim_finished) < len(moving):
            # Try one more time allowing wait-through
            # Check if any remaining AGV's blocker is itself finished
            still_stuck = True
            for aid, _ in moving:
                if aid in sim_finished:
                    continue
                path = agv_paths.get(aid, [])
                idx = sim_index.get(aid, 0)
                if idx >= len(path) - 1:
                    sim_finished.add(aid)
                    still_stuck = False
            if still_stuck:
                return False

    # All finished or timed out
    return len(sim_finished) == len(moving)


def check_path_safety(
    new_path: list[tuple[int, int, int]],
    agv_id: int,
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    reservation_table: dict[tuple[int, int, int], int],
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    current_timestep: int,
    edge_set: set | None = None,
) -> bool:
    """
    Before committing a path, simulate the full system with this path added.
    Reject if the resulting state is unsafe (would lead to deadlock).
    """
    # Build temporary state with the candidate path
    temp_paths = dict(agv_paths)
    temp_index = dict(current_step_index)
    temp_table = dict(reservation_table)

    # Clear any old reservations for this AGV
    old_path = temp_paths.get(agv_id, [])
    old_idx = temp_index.get(agv_id, 0)
    for wp in old_path[old_idx:]:
        if temp_table.get(wp) == agv_id:
            del temp_table[wp]

    # Insert new path
    temp_paths[agv_id] = new_path
    temp_index[agv_id] = 0
    for wp in new_path:
        temp_table[wp] = agv_id

    return is_safe_state(
        agvs, temp_paths, temp_index, temp_table,
        adjacency, current_timestep, edge_set,
    )


def safe_plan_path(
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    start: tuple[int, int],
    goal: tuple[int, int],
    start_time: int,
    reservation_table: dict[tuple[int, int, int], int],
    agv_id: int,
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    current_timestep: int,
    edge_set: set | None = None,
    max_time: int = 200,
) -> Optional[list[tuple[int, int, int]]]:
    """
    Plan path + banker's safety check.
    If shortest path is unsafe, try delayed starts (wait-then-go).
    """
    path = space_time_astar(
        adjacency, start, goal, start_time, reservation_table,
        agv_id=agv_id, max_time=max_time, edge_set=edge_set,
    )
    if path is None:
        return None

    if check_path_safety(
        path, agv_id, agvs, agv_paths, current_step_index,
        reservation_table, adjacency, current_timestep, edge_set,
    ):
        return path

    # Try delayed starts: wait 1..8 ticks then replan
    for delay in range(1, 9):
        wait_prefix = [(start[0], start[1], start_time + d) for d in range(delay)]
        # Check wait cells are free
        wait_ok = all(
            reservation_table.get(wp) in (None, agv_id) for wp in wait_prefix
        )
        if not wait_ok:
            continue

        alt_path = space_time_astar(
            adjacency, start, goal, start_time + delay, reservation_table,
            agv_id=agv_id, max_time=max_time, edge_set=edge_set,
        )
        if alt_path is None:
            continue

        full_path = wait_prefix + alt_path
        if check_path_safety(
            full_path, agv_id, agvs, agv_paths, current_step_index,
            reservation_table, adjacency, current_timestep, edge_set,
        ):
            return full_path

    # Fallback: return shortest path (runtime detection will catch issues)
    return path


# --- Runtime detection (safety net) ---

def build_wait_for_graph(
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    reservation_table: dict[tuple[int, int, int], int],
) -> dict[int, set[int]]:
    """Build wait-for graph for deadlock detection."""
    graph: dict[int, set[int]] = {}
    for agv in agvs:
        if agv["status"] != "moving":
            continue
        aid = agv["id"]
        path = agv_paths.get(aid)
        if not path:
            continue
        idx = current_step_index.get(aid, 0)
        if idx + 1 >= len(path):
            continue
        next_wp = path[idx + 1]
        blocker = reservation_table.get(next_wp)
        if blocker is not None and blocker != aid:
            graph.setdefault(aid, set()).add(blocker)
    return graph


def find_cycles(graph: dict[int, set[int]]) -> list[list[int]]:
    """Detect cycles via iterative DFS."""
    visited = set()
    rec_stack = set()
    cycles = []

    def dfs(node: int, path: list[int]):
        visited.add(node)
        rec_stack.add(node)
        path.append(node)
        for neighbor in graph.get(node, set()):
            if neighbor not in visited:
                dfs(neighbor, path)
            elif neighbor in rec_stack:
                idx = path.index(neighbor)
                cycles.append(path[idx:].copy())
        path.pop()
        rec_stack.discard(node)

    for node in graph:
        if node not in visited:
            dfs(node, [])
    return cycles


def detect_deadlocks(
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    reservation_table: dict[tuple[int, int, int], int],
) -> list[list[int]]:
    """Runtime deadlock detection."""
    graph = build_wait_for_graph(agvs, agv_paths, current_step_index, reservation_table)
    return find_cycles(graph)


def resolve_deadlock(
    cycle: list[int],
    agvs: list[dict],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    reservation_table: dict[tuple[int, int, int], int],
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    current_timestep: int,
    edge_set: set | None = None,
) -> Optional[int]:
    """
    Resolve by yielding the MIN COST AGV in the cycle.
    Tries each candidate from cheapest to most expensive.
    """
    candidates = []
    for aid in cycle:
        agv = next((a for a in agvs if a["id"] == aid), None)
        if agv is None:
            continue
        cost = compute_yield_cost(agv, agv_paths, current_step_index)
        candidates.append((cost, aid, agv))

    candidates.sort(key=lambda c: c[0])

    for _, victim_id, victim in candidates:
        path = agv_paths.get(victim_id, [])
        idx = current_step_index.get(victim_id, 0)

        # Clear victim's future reservations
        cleared = []
        for wp in path[idx + 1:]:
            if reservation_table.get(wp) == victim_id:
                del reservation_table[wp]
                cleared.append(wp)

        goal = path[-1] if path else None
        if goal is None:
            for wp in cleared:
                reservation_table[wp] = victim_id
            continue

        # Replan
        new_path = space_time_astar(
            adjacency, (victim["x"], victim["y"]), (goal[0], goal[1]),
            current_timestep, reservation_table,
            agv_id=victim_id, edge_set=edge_set,
        )

        if new_path:
            agv_paths[victim_id] = new_path
            current_step_index[victim_id] = 0
            for wp in new_path:
                reservation_table[wp] = victim_id
            return victim_id

        # Try wait then replan
        for wait in range(1, 10):
            wait_wps = [(victim["x"], victim["y"], current_timestep + t) for t in range(1, wait + 1)]
            conflict = any(
                reservation_table.get(wp) not in (None, victim_id) for wp in wait_wps
            )
            if conflict:
                continue

            retry = space_time_astar(
                adjacency, (victim["x"], victim["y"]), (goal[0], goal[1]),
                current_timestep + wait, reservation_table,
                agv_id=victim_id, edge_set=edge_set,
            )
            if retry:
                full = wait_wps + retry
                agv_paths[victim_id] = full
                current_step_index[victim_id] = 0
                for wp in full:
                    reservation_table[wp] = victim_id
                return victim_id

        # Failed — restore and try next candidate
        for wp in cleared:
            reservation_table[wp] = victim_id

    return None
