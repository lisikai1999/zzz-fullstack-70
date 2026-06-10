"""
Charging scheduler with priority queue.
AGVs queue for chargers sorted by urgency (battery level, task criticality).
Critical battery AGVs preempt lower-priority ones in queue.
"""
from algorithms.space_time_astar import space_time_astar, manhattan_distance
from config import (
    BATTERY_LOW_THRESHOLD,
    BATTERY_CRITICAL_THRESHOLD,
    BATTERY_DRAIN_PER_STEP,
    CHARGE_RATE_PER_TICK,
    MIN_OPERATIONAL_RATIO,
)
import heapq


class ChargingQueue:
    """Priority queue for charging station slots."""

    def __init__(self):
        # {charger_key: [(priority, agv_id), ...]}
        self.queues: dict[tuple[int, int], list[tuple[float, int]]] = {}
        # agv_id -> charger_key being queued for
        self.agv_queue_map: dict[int, tuple[int, int]] = {}

    def enqueue(self, charger_pos: tuple[int, int], agv_id: int, priority: float):
        """Add AGV to charger queue. Lower priority number = higher urgency."""
        if agv_id in self.agv_queue_map:
            self.dequeue_agv(agv_id)
        if charger_pos not in self.queues:
            self.queues[charger_pos] = []
        heapq.heappush(self.queues[charger_pos], (priority, agv_id))
        self.agv_queue_map[agv_id] = charger_pos

    def dequeue_agv(self, agv_id: int):
        """Remove AGV from whatever queue it's in."""
        pos = self.agv_queue_map.pop(agv_id, None)
        if pos and pos in self.queues:
            self.queues[pos] = [(p, a) for p, a in self.queues[pos] if a != agv_id]
            heapq.heapify(self.queues[pos])

    def peek_next(self, charger_pos: tuple[int, int]) -> int | None:
        """Get highest-priority AGV waiting for this charger."""
        q = self.queues.get(charger_pos, [])
        return q[0][1] if q else None

    def pop_next(self, charger_pos: tuple[int, int]) -> int | None:
        """Pop highest-priority AGV from queue."""
        q = self.queues.get(charger_pos, [])
        if not q:
            return None
        _, agv_id = heapq.heappop(q)
        self.agv_queue_map.pop(agv_id, None)
        return agv_id

    def get_queue_position(self, agv_id: int) -> int:
        """Get AGV's position in its queue (0-indexed). -1 if not queued."""
        pos = self.agv_queue_map.get(agv_id)
        if pos is None:
            return -1
        q = self.queues.get(pos, [])
        sorted_q = sorted(q)
        for i, (_, aid) in enumerate(sorted_q):
            if aid == agv_id:
                return i
        return -1

    def is_queued(self, agv_id: int) -> bool:
        return agv_id in self.agv_queue_map

    def queue_size(self, charger_pos: tuple[int, int]) -> int:
        return len(self.queues.get(charger_pos, []))


def compute_charge_priority(agv: dict) -> float:
    """
    Compute charging priority. Lower = more urgent.
    Critical battery: priority 0-10
    Low battery: priority 10-20
    Normal (preemptive): priority 20+
    """
    battery = agv.get("battery_level", 100)
    if battery < BATTERY_CRITICAL_THRESHOLD:
        # 0 to 10 range, lower battery = lower number = higher priority
        return battery
    elif battery < BATTERY_LOW_THRESHOLD:
        return 10 + battery
    else:
        return 20 + battery


def schedule_charging(
    agvs: list[dict],
    chargers: list[dict],
    adjacency: dict[tuple[int, int], list[tuple[int, int]]],
    reservation_table: dict[tuple[int, int, int], int],
    agv_paths: dict[int, list[tuple[int, int, int]]],
    current_step_index: dict[int, int],
    current_timestep: int,
    charging_queue: ChargingQueue | None = None,
    edge_set: set | None = None,
    charging_targets: dict[int, tuple[int, int]] | None = None,
) -> tuple[list[dict], ChargingQueue]:
    """
    Schedule AGVs for charging with priority queue.
    Returns (events, updated_charging_queue).
    """
    events = []
    total = len(agvs)
    if total == 0:
        return events, charging_queue or ChargingQueue()

    if charging_queue is None:
        charging_queue = ChargingQueue()

    if charging_targets is None:
        charging_targets = {}

    operational = sum(1 for a in agvs if a["status"] in ("idle", "moving"))
    min_operational = int(total * MIN_OPERATIONAL_RATIO)

    needs_charge = [
        a for a in agvs
        if a["battery_level"] < BATTERY_LOW_THRESHOLD
        and a["status"] not in ("charging", "error")
        and a["id"] not in charging_queue.agv_queue_map
        and a["id"] not in charging_targets
    ]
    needs_charge.sort(key=lambda a: a["battery_level"])

    # Enqueue AGVs that need charging
    for agv in needs_charge:
        if operational <= min_operational:
            if agv["battery_level"] >= BATTERY_CRITICAL_THRESHOLD:
                break

        # Find best charger (nearest with shortest queue)
        best_charger = _select_best_charger(agv, chargers, charging_queue)
        if best_charger is None:
            events.append({
                "event_type": "low_battery",
                "description": f"AGV {agv['id']} needs charge but no chargers available",
                "involved_agv_ids": str([agv["id"]]),
            })
            continue

        priority = compute_charge_priority(agv)
        charger_pos = (best_charger["x"], best_charger["y"])
        charging_queue.enqueue(charger_pos, agv["id"], priority)

    # Process queues: dispatch AGVs to chargers with available slots
    for charger in chargers:
        charger_pos = (charger["x"], charger["y"])
        while charger["occupied_slots"] < charger["total_slots"]:
            next_agv_id = charging_queue.pop_next(charger_pos)
            if next_agv_id is None:
                break

            agv = next((a for a in agvs if a["id"] == next_agv_id), None)
            if agv is None or agv["status"] in ("charging", "error"):
                continue

            # Check if AGV can reach charger
            distance = manhattan_distance((agv["x"], agv["y"]), charger_pos)
            battery_needed = distance * BATTERY_DRAIN_PER_STEP
            if agv["battery_level"] - battery_needed < 0:
                agv["status"] = "error"
                events.append({
                    "event_type": "low_battery",
                    "description": f"AGV {agv['id']} cannot reach charger - emergency stop",
                    "involved_agv_ids": str([agv["id"]]),
                })
                continue

            # Plan path to charger
            path = space_time_astar(
                adjacency,
                (agv["x"], agv["y"]),
                charger_pos,
                current_timestep,
                reservation_table,
                agv_id=agv["id"],
                edge_set=edge_set,
            )

            if path:
                # Clear old reservations
                old_path = agv_paths.get(agv["id"], [])
                old_idx = current_step_index.get(agv["id"], 0)
                for wp in old_path[old_idx + 1:]:
                    if reservation_table.get(wp) == agv["id"]:
                        del reservation_table[wp]

                agv_paths[agv["id"]] = path
                current_step_index[agv["id"]] = 0
                for wp in path:
                    reservation_table[wp] = agv["id"]

                agv["status"] = "moving"
                # Register intent IMMEDIATELY to prevent duplicate dispatch
                charging_targets[agv["id"]] = charger_pos
                charger["occupied_slots"] += 1
                operational -= 1

                events.append({
                    "event_type": "charging_started",
                    "description": f"AGV {agv['id']} dispatched to charger at {charger_pos} (priority: {compute_charge_priority(agv):.1f})",
                    "involved_agv_ids": str([agv["id"]]),
                })
            else:
                # Re-enqueue with slight penalty
                priority = compute_charge_priority(agv) + 0.1
                charging_queue.enqueue(charger_pos, agv["id"], priority)

    return events, charging_queue


def _select_best_charger(
    agv: dict,
    chargers: list[dict],
    charging_queue: ChargingQueue,
) -> dict | None:
    """
    Select best charger considering distance and queue length.
    Score = distance + queue_length * 3 (weighted to prefer shorter queues).
    """
    if not chargers:
        return None

    scored = []
    for c in chargers:
        pos = (c["x"], c["y"])
        dist = manhattan_distance((agv["x"], agv["y"]), pos)
        q_len = charging_queue.queue_size(pos)
        available_slots = c["total_slots"] - c["occupied_slots"]
        # Prefer chargers with open slots, then shortest combined cost
        slot_penalty = 0 if available_slots > 0 else 10
        score = dist + q_len * 3 + slot_penalty
        scored.append((score, c))

    scored.sort(key=lambda x: x[0])
    return scored[0][1] if scored else None


def update_charging_agvs(agvs: list[dict], chargers: list[dict]) -> list[dict]:
    """Increment battery for AGVs currently at a charger. Returns events."""
    events = []
    charger_positions = {(c["x"], c["y"]): c for c in chargers}

    for agv in agvs:
        if agv["status"] == "charging":
            agv["battery_level"] = min(100.0, agv["battery_level"] + CHARGE_RATE_PER_TICK)
            if agv["battery_level"] >= 100.0:
                agv["status"] = "idle"
                pos = (agv["x"], agv["y"])
                if pos in charger_positions:
                    charger_positions[pos]["occupied_slots"] = max(0, charger_positions[pos]["occupied_slots"] - 1)
                events.append({
                    "event_type": "charging_complete",
                    "description": f"AGV {agv['id']} fully charged",
                    "involved_agv_ids": str([agv["id"]]),
                })

    return events
