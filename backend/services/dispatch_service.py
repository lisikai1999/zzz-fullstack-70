from algorithms.space_time_astar import (
    space_time_astar, manhattan_distance, build_reservation_table,
    build_edge_set_from_adjacency, prune_expired_reservations,
)
from algorithms.deadlock import (
    detect_deadlocks, resolve_deadlock, safe_plan_path, compute_yield_cost,
)
from algorithms.charging import (
    schedule_charging, update_charging_agvs, ChargingQueue,
)
from services import map_service, agv_service, task_service
from config import BATTERY_DRAIN_PER_STEP
from database import get_db
import json


class DispatchState:
    """
    Persistent engine state. Paths, reservation table, and step indices
    survive across ticks — only refreshed on engine start or explicit reset.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.agv_paths: dict[int, list[tuple[int, int, int]]] = {}
        self.current_step_index: dict[int, int] = {}
        self.reservation_table: dict[tuple[int, int, int], int] = {}
        self.timestep: int = 0
        self.agvs: list[dict] = []
        self.chargers: list[dict] = []
        self.adjacency: dict = {}
        self.edge_set: set[tuple[int, int, int, int]] = set()
        self.events_buffer: list[dict] = []
        self.charging_targets: dict[int, tuple[int, int]] = {}
        self.charging_queue: ChargingQueue = ChargingQueue()

    def load_volatile_state(self):
        """Reload AGV positions and charger occupancy from DB each tick (volatile).
        Paths and reservation table are NOT reset — they persist."""
        self.agvs = agv_service.get_all_agvs()
        self.chargers = map_service.get_chargers()

    def load_map(self):
        """Reload map topology. Call on start or when map changes."""
        self.adjacency, _, _ = map_service.build_adjacency()
        self.edge_set = build_edge_set_from_adjacency(self.adjacency)

    def sync_reservations_to_db(self):
        """Persist current reservation table to SQLite for crash recovery."""
        with get_db() as conn:
            conn.execute("DELETE FROM reservations")
            batch = [
                (agv_id, x, y, t)
                for (x, y, t), agv_id in self.reservation_table.items()
            ]
            conn.executemany(
                "INSERT INTO reservations (agv_id, x, y, timestep) VALUES (?, ?, ?, ?)",
                batch,
            )
            conn.commit()

    def restore_reservations_from_db(self):
        """Load reservation table from DB on engine restart."""
        with get_db() as conn:
            rows = conn.execute("SELECT agv_id, x, y, timestep FROM reservations").fetchall()
            for row in rows:
                self.reservation_table[(row["x"], row["y"], row["timestep"])] = row["agv_id"]


def tick(state: DispatchState) -> dict:
    """Execute one dispatch tick. Returns delta for WebSocket broadcast."""
    state.load_volatile_state()
    state.timestep += 1
    delta = {"timestep": state.timestep, "agv_updates": [], "task_updates": [], "events": []}

    # Prune expired reservations (past timesteps no longer relevant)
    prune_expired_reservations(state.reservation_table, state.timestep - 1)

    # Reserve current positions of all AGVs at current AND next timestep
    _reserve_current_positions(state)

    # 1. Assign pending tasks to idle AGVs (with banker's safety check)
    _assign_tasks(state, delta)

    # 2. Movement phase: advance all AGVs one step
    arrivals = _advance_agvs(state, delta)

    # 3. Post-movement: re-reserve all current positions so arrival replanning sees them
    _reserve_current_positions(state)

    # 4. Arrival phase: handle arrivals (replanning pickup→dropoff transitions)
    for agv in arrivals:
        _handle_arrival(state, agv, delta)

    # 5. Deadlock detection as safety net (prevention should catch most cases)
    _check_deadlocks(state, delta)

    # 6. Charging with priority queue
    _handle_charging(state, delta)

    # 7. Persist AGV state changes
    _persist_state(state)

    # 8. Log events
    _log_events(state, delta)

    # 9. Periodic reservation sync to DB (every 10 ticks)
    if state.timestep % 10 == 0:
        state.sync_reservations_to_db()

    return delta


def _reserve_current_positions(state: DispatchState):
    """Reserve each AGV's current cell at the current and next few timesteps."""
    for agv in state.agvs:
        aid = agv["id"]
        for dt in range(3):
            pos_key = (agv["x"], agv["y"], state.timestep + dt)
            existing = state.reservation_table.get(pos_key)
            if existing is None or existing == aid:
                state.reservation_table[pos_key] = aid


def _assign_tasks(state: DispatchState, delta: dict):
    pending = task_service.get_all_tasks(status="pending")
    idle_agvs = [a for a in state.agvs if a["status"] == "idle"]

    for task in pending:
        if not idle_agvs:
            break

        pickup = (task["pickup_x"], task["pickup_y"])
        dropoff = (task["dropoff_x"], task["dropoff_y"])
        if pickup not in state.adjacency:
            continue

        best_agv = min(idle_agvs, key=lambda a: manhattan_distance((a["x"], a["y"]), pickup))

        # If AGV is already at pickup, plan directly to dropoff
        if (best_agv["x"], best_agv["y"]) == pickup:
            path = safe_plan_path(
                state.adjacency, pickup, dropoff,
                state.timestep, state.reservation_table,
                agv_id=best_agv["id"], agvs=state.agvs, agv_paths=state.agv_paths,
                current_step_index=state.current_step_index,
                current_timestep=state.timestep, edge_set=state.edge_set,
            )
            if path:
                state.agv_paths[best_agv["id"]] = path
                state.current_step_index[best_agv["id"]] = 0
                for wp in path:
                    state.reservation_table[wp] = best_agv["id"]
                best_agv["status"] = "moving"
                best_agv["current_task_id"] = task["id"]
                best_agv["_task_priority"] = task["priority"]
                task_service.assign_task(task["id"], best_agv["id"])
                with get_db() as conn:
                    conn.execute("UPDATE tasks SET status = 'in_progress' WHERE id = ?", (task["id"],))
                    conn.commit()
                idle_agvs.remove(best_agv)
                delta["task_updates"].append({
                    "id": task["id"], "status": "in_progress",
                    "assigned_agv_id": best_agv["id"]
                })
            continue

        # Use safe path planning (banker's check before committing)
        path = safe_plan_path(
            state.adjacency,
            (best_agv["x"], best_agv["y"]),
            pickup,
            state.timestep,
            state.reservation_table,
            agv_id=best_agv["id"],
            agvs=state.agvs,
            agv_paths=state.agv_paths,
            current_step_index=state.current_step_index,
            current_timestep=state.timestep,
            edge_set=state.edge_set,
        )

        if path:
            state.agv_paths[best_agv["id"]] = path
            state.current_step_index[best_agv["id"]] = 0
            for wp in path:
                state.reservation_table[wp] = best_agv["id"]

            best_agv["status"] = "moving"
            best_agv["current_task_id"] = task["id"]
            best_agv["_task_priority"] = task["priority"]
            task_service.assign_task(task["id"], best_agv["id"])
            idle_agvs.remove(best_agv)

            delta["task_updates"].append({
                "id": task["id"], "status": "assigned",
                "assigned_agv_id": best_agv["id"]
            })


def _hold_position(state: DispatchState, agv: dict, hold_ticks: int = 20):
    """Reserve an idle/charging AGV's cell for the near future to prevent routing through it."""
    aid = agv["id"]
    for dt in range(hold_ticks):
        key = (agv["x"], agv["y"], state.timestep + dt)
        existing = state.reservation_table.get(key)
        if existing is None or existing == aid:
            state.reservation_table[key] = aid


def _advance_agvs(state: DispatchState, delta: dict) -> list[dict]:
    """Advance all moving AGVs one step. Returns list of AGVs that arrived (end of path)."""
    arrivals = []

    # Build full occupancy map — ALL AGVs start at their current position
    current_positions: dict[tuple[int, int], int] = {}
    for agv in state.agvs:
        current_positions[(agv["x"], agv["y"])] = agv["id"]

    # Determine intended next positions for all moving AGVs
    move_intents: list[tuple[dict, int, int]] = []
    stationary_ids: set[int] = set()
    for agv in state.agvs:
        if agv["status"] != "moving":
            stationary_ids.add(agv["id"])
            continue
        aid = agv["id"]
        path = state.agv_paths.get(aid)
        if not path:
            stationary_ids.add(aid)
            continue
        idx = state.current_step_index.get(aid, 0)
        if idx + 1 < len(path):
            next_wp = path[idx + 1]
            move_intents.append((agv, next_wp[0], next_wp[1]))
        else:
            arrivals.append(agv)
            stationary_ids.add(agv["id"])

    # Resolve moves iteratively: an AGV can move only if its target cell
    # is being vacated by another AGV (chain resolution) or is empty.
    moved: dict[int, tuple[int, int]] = {}  # aid -> new position
    blocked: list[dict] = []

    # Mark cells held by stationary AGVs (idle, charging, arrived)
    held_cells: set[tuple[int, int]] = set()
    for agv in state.agvs:
        if agv["id"] in stationary_ids:
            held_cells.add((agv["x"], agv["y"]))

    # Build intent map: target -> list of AGVs wanting to go there
    target_map: dict[tuple[int, int], list[dict]] = {}
    for agv, nx, ny in move_intents:
        target_map.setdefault((nx, ny), []).append(agv)

    # Iteratively resolve: allow moves where target is free or will be freed
    pending = list(move_intents)
    changed = True
    while changed:
        changed = False
        next_pending = []
        for agv, nx, ny in pending:
            aid = agv["id"]
            if aid in moved:
                continue
            target = (nx, ny)
            # Can move if: target is held by a stationary AGV → blocked
            if target in held_cells:
                next_pending.append((agv, nx, ny))
                continue
            # Check if another moving AGV is at target and hasn't vacated it
            occupant_at_target = current_positions.get(target)
            if occupant_at_target is not None and occupant_at_target != aid:
                # Occupant is still there if it hasn't moved, or moved to same cell (wait)
                if occupant_at_target not in moved or moved[occupant_at_target] == target:
                    next_pending.append((agv, nx, ny))
                    continue
            # Check if another AGV already claimed this target
            if target in moved.values() and target != (agv["x"], agv["y"]):
                # Another AGV already moving here
                already_claimed = any(v == target for k, v in moved.items() if k != aid)
                if already_claimed:
                    next_pending.append((agv, nx, ny))
                    continue
            # Target is free — move
            moved[aid] = target
            changed = True
        pending = next_pending

    # Execute moves and block the rest
    for agv, nx, ny in move_intents:
        aid = agv["id"]
        if aid in moved:
            idx = state.current_step_index.get(aid, 0)
            state.current_step_index[aid] = idx + 1
            agv["x"] = nx
            agv["y"] = ny
            agv["battery_level"] = max(0, agv["battery_level"] - BATTERY_DRAIN_PER_STEP)
            delta["agv_updates"].append({
                "id": aid, "x": agv["x"], "y": agv["y"],
                "battery": agv["battery_level"], "status": "moving"
            })
        else:
            _trigger_replan(state, agv)
            delta["agv_updates"].append({
                "id": aid, "x": agv["x"], "y": agv["y"],
                "battery": agv["battery_level"], "status": "moving"
            })

    return arrivals


def _trigger_replan(state: DispatchState, agv: dict):
    """Replan path for an AGV blocked by unexpected occupant."""
    aid = agv["id"]
    path = state.agv_paths.get(aid)
    if not path:
        return

    # Determine actual goal: from task if available, else from path endpoint
    goal = _get_agv_goal(state, agv)
    if goal is None:
        return

    # If blocked by an idle AGV at our goal, displace it
    goal_occupant = _find_agv_at(state, goal)
    if goal_occupant and goal_occupant["id"] != aid and goal_occupant["status"] == "idle":
        _displace_idle_agv(state, goal_occupant)

    # Clear future reservations
    idx = state.current_step_index.get(aid, 0)
    for wp in path[idx + 1:]:
        if state.reservation_table.get(wp) == aid:
            del state.reservation_table[wp]

    new_path = space_time_astar(
        state.adjacency, (agv["x"], agv["y"]), goal,
        state.timestep, state.reservation_table,
        agv_id=aid, edge_set=state.edge_set,
    )
    if new_path:
        state.agv_paths[aid] = new_path
        state.current_step_index[aid] = 0
        for wp in new_path:
            state.reservation_table[wp] = aid
    else:
        # Wait in place — but keep goal at end so future replans know the destination
        wait_path = [(agv["x"], agv["y"], state.timestep + dt) for dt in range(5)]
        wait_path.append((goal[0], goal[1], state.timestep + 5))
        state.agv_paths[aid] = wait_path
        state.current_step_index[aid] = 0
        for wp in wait_path[:-1]:
            existing = state.reservation_table.get(wp)
            if existing is None or existing == aid:
                state.reservation_table[wp] = aid


def _get_agv_goal(state: DispatchState, agv: dict) -> tuple[int, int] | None:
    """Determine the AGV's actual destination from its task."""
    aid = agv["id"]
    task_id = agv.get("current_task_id")
    if task_id:
        task = task_service.get_task(task_id)
        if task:
            if task["status"] == "assigned":
                return (task["pickup_x"], task["pickup_y"])
            elif task["status"] == "in_progress":
                return (task["dropoff_x"], task["dropoff_y"])

    # Charging target
    charging_target = state.charging_targets.get(aid)
    if charging_target:
        return charging_target

    # Fallback: path endpoint
    path = state.agv_paths.get(aid)
    if path:
        return (path[-1][0], path[-1][1])
    return None


def _find_agv_at(state: DispatchState, pos: tuple[int, int]) -> dict | None:
    for agv in state.agvs:
        if (agv["x"], agv["y"]) == pos:
            return agv
    return None


def _displace_idle_agv(state: DispatchState, agv: dict):
    """Move an idle AGV to an adjacent free cell to clear a destination."""
    aid = agv["id"]
    pos = (agv["x"], agv["y"])

    # Clear any hold-position reservations for this AGV
    keys_to_clear = [k for k, v in state.reservation_table.items() if v == aid]
    for k in keys_to_clear:
        del state.reservation_table[k]

    # Find nearest free adjacent cell
    neighbors = state.adjacency.get(pos, [])
    occupied_cells = {(a["x"], a["y"]) for a in state.agvs if a["id"] != aid}

    for nx, ny in neighbors:
        if (nx, ny) not in occupied_cells:
            # Plan a short path to move there
            move_path = [(pos[0], pos[1], state.timestep), (nx, ny, state.timestep + 1)]
            state.agv_paths[aid] = move_path
            state.current_step_index[aid] = 0
            agv["status"] = "moving"
            for wp in move_path:
                state.reservation_table[wp] = aid
            return

    # No free neighbor — just hold position
    _hold_position(state, agv)


def _handle_arrival(state: DispatchState, agv: dict, delta: dict):
    aid = agv["id"]
    task_id = agv.get("current_task_id")

    # Check if this is a charging trip
    charging_target = state.charging_targets.get(aid)
    if charging_target and (agv["x"], agv["y"]) == charging_target:
        agv["status"] = "charging"
        del state.charging_targets[aid]
        delta["agv_updates"].append({
            "id": aid, "x": agv["x"], "y": agv["y"],
            "battery": agv["battery_level"], "status": "charging"
        })
        state.agv_paths.pop(aid, None)
        state.current_step_index.pop(aid, None)
        _hold_position(state, agv)
        return

    if not task_id:
        agv["status"] = "idle"
        state.agv_paths.pop(aid, None)
        state.current_step_index.pop(aid, None)
        _hold_position(state, agv)
        delta["agv_updates"].append({
            "id": aid, "x": agv["x"], "y": agv["y"],
            "battery": agv["battery_level"], "status": "idle"
        })
        return

    task = task_service.get_task(task_id)
    if not task:
        agv["status"] = "idle"
        agv["current_task_id"] = None
        state.agv_paths.pop(aid, None)
        state.current_step_index.pop(aid, None)
        return

    if task["status"] == "assigned" and (agv["x"], agv["y"]) == (task["pickup_x"], task["pickup_y"]):
        # Arrived at pickup — clear old path, plan to dropoff
        # Clear old reservations first (but preserve current position)
        for wp in state.agv_paths.get(aid, []):
            if state.reservation_table.get(wp) == aid:
                if (wp[0], wp[1]) == (agv["x"], agv["y"]) and wp[2] >= state.timestep:
                    continue
                del state.reservation_table[wp]
        state.agv_paths.pop(aid, None)
        state.current_step_index.pop(aid, None)

        dropoff = (task["dropoff_x"], task["dropoff_y"])
        path = safe_plan_path(
            state.adjacency, (agv["x"], agv["y"]), dropoff,
            state.timestep, state.reservation_table,
            agv_id=aid, agvs=state.agvs, agv_paths=state.agv_paths,
            current_step_index=state.current_step_index,
            current_timestep=state.timestep, edge_set=state.edge_set,
        )
        if path:
            state.agv_paths[aid] = path
            state.current_step_index[aid] = 0
            for wp in path:
                state.reservation_table[wp] = aid
            with get_db() as conn:
                conn.execute("UPDATE tasks SET status = 'in_progress' WHERE id = ?", (task_id,))
                conn.commit()
            delta["task_updates"].append({"id": task_id, "status": "in_progress"})
        else:
            # Can't plan yet — wait in place with goal marker for correct replan targeting
            dropoff = (task["dropoff_x"], task["dropoff_y"])
            wait_path = [(agv["x"], agv["y"], state.timestep + dt) for dt in range(5)]
            wait_path.append((dropoff[0], dropoff[1], state.timestep + 5))
            state.agv_paths[aid] = wait_path
            state.current_step_index[aid] = 0
            for wp in wait_path[:-1]:
                existing = state.reservation_table.get(wp)
                if existing is None or existing == aid:
                    state.reservation_table[wp] = aid

    elif task["status"] == "in_progress" and (agv["x"], agv["y"]) == (task["dropoff_x"], task["dropoff_y"]):
        task_service.complete_task(task_id, aid)
        agv["status"] = "idle"
        agv["current_task_id"] = None
        state.agv_paths.pop(aid, None)
        state.current_step_index.pop(aid, None)
        _hold_position(state, agv)
        delta["task_updates"].append({"id": task_id, "status": "completed"})
        delta["agv_updates"].append({
            "id": aid, "x": agv["x"], "y": agv["y"],
            "battery": agv["battery_level"], "status": "idle"
        })


def _check_deadlocks(state: DispatchState, delta: dict):
    """Runtime safety net: detect and resolve any deadlocks that prevention missed."""
    cycles = detect_deadlocks(
        state.agvs, state.agv_paths, state.current_step_index, state.reservation_table
    )
    for cycle in cycles:
        state.events_buffer.append({
            "event_type": "deadlock_detected",
            "description": f"Safety net: circular wait AGVs {cycle}",
            "involved_agv_ids": json.dumps(cycle),
        })
        delta["events"].append({"type": "deadlock_alert", "agv_ids": cycle, "resolved": False})

        victim = resolve_deadlock(
            cycle, state.agvs, state.agv_paths, state.current_step_index,
            state.reservation_table, state.adjacency, state.timestep,
            edge_set=state.edge_set,
        )
        if victim is not None:
            state.events_buffer.append({
                "event_type": "deadlock_resolved",
                "description": f"AGV {victim} yielded (min cost) to resolve deadlock",
                "involved_agv_ids": json.dumps(cycle),
            })
            delta["events"].append({"type": "deadlock_alert", "agv_ids": cycle, "resolved": True})


def _handle_charging(state: DispatchState, delta: dict):
    charge_events = update_charging_agvs(state.agvs, state.chargers)
    for evt in charge_events:
        state.events_buffer.append(evt)
        delta["events"].append({"type": "battery_alert", "event": evt})

    sched_events, state.charging_queue = schedule_charging(
        state.agvs, state.chargers, state.adjacency,
        state.reservation_table, state.agv_paths, state.current_step_index,
        state.timestep, state.charging_queue, state.edge_set, state.charging_targets,
    )
    for evt in sched_events:
        state.events_buffer.append(evt)
        delta["events"].append({"type": "battery_alert", "event": evt})

    # charging_targets is now written directly by schedule_charging


def _persist_state(state: DispatchState):
    for agv in state.agvs:
        data = {k: v for k, v in agv.items() if not k.startswith("_")}
        agv_service.update_agv_dict(agv["id"], data)


def _log_events(state: DispatchState, delta: dict):
    if state.events_buffer:
        with get_db() as conn:
            for evt in state.events_buffer:
                conn.execute(
                    "INSERT INTO events (event_type, description, involved_agv_ids) VALUES (?, ?, ?)",
                    (evt["event_type"], evt.get("description"), evt.get("involved_agv_ids")),
                )
            conn.commit()
        state.events_buffer.clear()
