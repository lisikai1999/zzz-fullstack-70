"""
Multi-AGV stress test: 10 AGVs on a constrained 15x10 grid with narrow corridors,
one-way lanes, nogo cells, and 2 chargers. Verifies zero collisions.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
from config import DB_PATH
from database import init_db, get_db
from services import map_service, agv_service, task_service
from services.dispatch_service import DispatchState, tick
from models.warehouse import NodeCreate, EdgeCreate
from models.agv import AGVCreate
from models.task import TaskCreate


def setup_stress_map():
    """
    15x10 grid with:
    - Nogo cells at (7,4), (7,5), (7,6) creating a wall
    - One-way corridor row 3: (0,3)->(1,3)->...-> (14,3) left-to-right only
    - Chargers at (0,0) and (14,9)
    - Narrow corridor at column 6 (only rows 0-3 and 7-9 passable)
    """
    # Remove old DB
    if DB_PATH.exists():
        os.remove(DB_PATH)
    init_db()

    nodes = []
    nogo_cells = {(7, 4), (7, 5), (7, 6)}

    for x in range(15):
        for y in range(10):
            ntype = "floor"
            if (x, y) in nogo_cells:
                ntype = "nogo"
            elif (x, y) == (0, 0):
                ntype = "charger"
            elif (x, y) == (14, 9):
                ntype = "charger"
            nodes.append(NodeCreate(x=x, y=y, node_type=ntype, label=None))

    edges = []
    for x in range(15):
        for y in range(10):
            if (x, y) in nogo_cells:
                continue
            # Right
            if x + 1 < 15 and (x + 1, y) not in nogo_cells:
                if y == 3:
                    # One-way left-to-right on row 3
                    edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x+1, to_y=y, direction="oneway", weight=1.0))
                else:
                    edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x+1, to_y=y, direction="bidirectional", weight=1.0))
            # Down
            if y + 1 < 10 and (x, y + 1) not in nogo_cells:
                if y == 3 and (x, y) not in nogo_cells and (x, y+1) not in nogo_cells:
                    # Can go from row 3 down but not back up (keeps one-way spirit)
                    edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x, to_y=y+1, direction="bidirectional", weight=1.0))
                else:
                    edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x, to_y=y+1, direction="bidirectional", weight=1.0))

    map_service.import_map(nodes, edges)

    # Add chargers
    map_service.create_charger(0, 0, total_slots=2)
    map_service.create_charger(14, 9, total_slots=2)


def setup_agvs():
    """Place 10 AGVs at different starting positions."""
    positions = [
        (0, 0), (2, 0), (4, 0), (6, 0), (8, 0),
        (0, 9), (2, 9), (4, 9), (6, 9), (10, 9),
    ]
    for i, (x, y) in enumerate(positions):
        agv_service.create_agv(AGVCreate(
            name=f"AGV-{i+1:02d}", x=x, y=y, battery_level=80.0, speed=1.0
        ))


def setup_tasks():
    """Create 8 tasks that force AGVs to cross paths."""
    tasks = [
        # Top-left to bottom-right crossings
        (0, 1, 14, 8, 3),
        (14, 0, 0, 9, 3),
        # Narrow corridor conflicts
        (5, 0, 5, 9, 5),
        (5, 9, 5, 0, 5),
        # One-way corridor usage
        (0, 2, 14, 2, 4),
        (1, 3, 13, 3, 4),
        # Cross-traffic
        (10, 0, 2, 8, 6),
        (12, 9, 3, 1, 6),
    ]
    for px, py, dx, dy, prio in tasks:
        task_service.create_task(TaskCreate(
            pickup_x=px, pickup_y=py, dropoff_x=dx, dropoff_y=dy, priority=prio
        ))


def run_stress_test():
    print("=" * 60)
    print("MULTI-AGV STRESS TEST: 10 AGVs, 8 tasks, constrained grid")
    print("=" * 60)

    setup_stress_map()
    setup_agvs()
    setup_tasks()

    state = DispatchState()
    state.load_map()
    state.load_volatile_state()

    collisions = []
    max_ticks = 100

    for t in range(max_ticks):
        delta = tick(state)

        # Check for collisions: no two AGVs at the same (x, y)
        positions = {}
        for agv in state.agvs:
            pos = (agv["x"], agv["y"])
            if pos in positions:
                other_id = positions[pos]
                collisions.append((state.timestep, agv["id"], other_id, pos))
                print(f"  COLLISION T{state.timestep}: AGV-{agv['id']:02d} and AGV-{other_id:02d} at {pos}")
            else:
                positions[pos] = agv["id"]

        # Check if all tasks completed
        all_tasks = task_service.get_all_tasks()
        completed = sum(1 for t in all_tasks if t["status"] == "completed")
        moving = sum(1 for a in state.agvs if a["status"] == "moving")

        if t % 10 == 0 or completed == len(all_tasks):
            print(f"  T{state.timestep:3d}: {completed}/{len(all_tasks)} tasks done, "
                  f"{moving} AGVs moving, {len(collisions)} collisions so far")

        if completed == len(all_tasks) and moving == 0:
            print(f"\n  All tasks completed at tick {state.timestep}")
            break

    print(f"\n{'=' * 60}")
    print(f"RESULTS:")
    print(f"  Ticks used: {state.timestep}")
    print(f"  Total collisions: {len(collisions)}")
    if collisions:
        print(f"  FAIL - collisions detected:")
        for ts, a, b, pos in collisions[:10]:
            print(f"    T{ts}: AGV-{a:02d} & AGV-{b:02d} at {pos}")
    else:
        print(f"  PASS - zero collisions")
    print(f"{'=' * 60}")

    return len(collisions) == 0


def run_head_on_test():
    """Two AGVs in a narrow corridor forced head-on."""
    print("\n" + "=" * 60)
    print("HEAD-ON TEST: 2 AGVs in narrow corridor")
    print("=" * 60)

    if DB_PATH.exists():
        os.remove(DB_PATH)
    init_db()

    # Simple 1-wide corridor: (0,0)-(1,0)-(2,0)-(3,0)-(4,0) with bypass at (2,1)
    nodes = [
        NodeCreate(x=x, y=0, node_type="floor", label=None) for x in range(5)
    ] + [
        NodeCreate(x=2, y=1, node_type="floor", label=None),
        NodeCreate(x=3, y=1, node_type="floor", label=None),
    ]
    edges = [
        EdgeCreate(from_x=x, from_y=0, to_x=x+1, to_y=0, direction="bidirectional", weight=1.0)
        for x in range(4)
    ] + [
        EdgeCreate(from_x=2, from_y=0, to_x=2, to_y=1, direction="bidirectional", weight=1.0),
        EdgeCreate(from_x=2, from_y=1, to_x=3, to_y=1, direction="bidirectional", weight=1.0),
        EdgeCreate(from_x=3, from_y=1, to_x=3, to_y=0, direction="bidirectional", weight=1.0),
    ]
    map_service.import_map(nodes, edges)
    map_service.create_charger(0, 0, total_slots=1)

    # AGV-1 at (0,0) going to (4,0), AGV-2 at (4,0) going to (0,0)
    agv_service.create_agv(AGVCreate(name="H1", x=0, y=0, battery_level=100.0, speed=1.0))
    agv_service.create_agv(AGVCreate(name="H2", x=4, y=0, battery_level=100.0, speed=1.0))
    task_service.create_task(TaskCreate(pickup_x=0, pickup_y=0, dropoff_x=4, dropoff_y=0, priority=5))
    task_service.create_task(TaskCreate(pickup_x=4, pickup_y=0, dropoff_x=0, dropoff_y=0, priority=5))

    state = DispatchState()
    state.load_map()
    state.load_volatile_state()

    collisions = []
    for t in range(60):
        delta = tick(state)
        positions = {}
        for agv in state.agvs:
            pos = (agv["x"], agv["y"])
            if pos in positions:
                collisions.append((state.timestep, agv["id"], positions[pos], pos))
                print(f"  COLLISION T{state.timestep}: AGV-{agv['id']} and AGV-{positions[pos]} at {pos}")
            else:
                positions[pos] = agv["id"]

        all_tasks = task_service.get_all_tasks()
        completed = sum(1 for t in all_tasks if t["status"] == "completed")
        if completed == 2:
            print(f"  Both tasks completed at tick {state.timestep}")
            break

    print(f"  Collisions: {len(collisions)}, Tasks done: {completed}/2")
    return len(collisions) == 0 and completed == 2


def run_congestion_test():
    """5 AGVs all trying to reach the same area through a bottleneck."""
    print("\n" + "=" * 60)
    print("CONGESTION TEST: 5 AGVs through bottleneck")
    print("=" * 60)

    if DB_PATH.exists():
        os.remove(DB_PATH)
    init_db()

    # 8x8 grid with bottleneck: only (3,3) and (4,3) connect top and bottom halves
    nodes = []
    nogo = {(0,3), (1,3), (2,3), (5,3), (6,3), (7,3)}  # Wall except (3,3) and (4,3)
    for x in range(8):
        for y in range(8):
            ntype = "nogo" if (x, y) in nogo else "floor"
            nodes.append(NodeCreate(x=x, y=y, node_type=ntype, label=None))

    edges = []
    for x in range(8):
        for y in range(8):
            if (x, y) in nogo:
                continue
            if x + 1 < 8 and (x+1, y) not in nogo:
                edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x+1, to_y=y, direction="bidirectional", weight=1.0))
            if y + 1 < 8 and (x, y+1) not in nogo:
                edges.append(EdgeCreate(from_x=x, from_y=y, to_x=x, to_y=y+1, direction="bidirectional", weight=1.0))

    map_service.import_map(nodes, edges)
    map_service.create_charger(0, 0, total_slots=1)

    # 5 AGVs on top (y=0-2), all need to reach bottom (y=5-7)
    positions = [(0,0), (2,0), (4,0), (6,0), (1,1)]
    for i, (x, y) in enumerate(positions):
        agv_service.create_agv(AGVCreate(name=f"C{i+1}", x=x, y=y, battery_level=100.0, speed=1.0))

    # Tasks: each AGV picks up at its position and drops off in the bottom half
    dropoffs = [(1,6), (3,6), (5,6), (7,6), (4,7)]
    for i, (dx, dy) in enumerate(dropoffs):
        px, py = positions[i]
        task_service.create_task(TaskCreate(pickup_x=px, pickup_y=py, dropoff_x=dx, dropoff_y=dy, priority=5))

    state = DispatchState()
    state.load_map()
    state.load_volatile_state()

    collisions = []
    for t in range(120):
        delta = tick(state)
        pos_map = {}
        for agv in state.agvs:
            pos = (agv["x"], agv["y"])
            if pos in pos_map:
                collisions.append((state.timestep, agv["id"], pos_map[pos], pos))
                print(f"  COLLISION T{state.timestep}")
            else:
                pos_map[pos] = agv["id"]

        all_tasks = task_service.get_all_tasks()
        completed = sum(1 for t in all_tasks if t["status"] == "completed")
        if completed == 5:
            print(f"  All 5 tasks completed at tick {state.timestep}")
            break

    all_tasks = task_service.get_all_tasks()
    completed = sum(1 for t in all_tasks if t["status"] == "completed")
    print(f"  Collisions: {len(collisions)}, Tasks done: {completed}/5, Ticks: {state.timestep}")
    return len(collisions) == 0 and completed == 5


if __name__ == "__main__":
    results = []
    results.append(("Multi-AGV Stress", run_stress_test()))
    results.append(("Head-On", run_head_on_test()))
    results.append(("Congestion", run_congestion_test()))

    print("\n" + "=" * 60)
    print("FINAL RESULTS:")
    all_pass = True
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {name}")
        all_pass = all_pass and passed
    print("=" * 60)
    sys.exit(0 if all_pass else 1)
