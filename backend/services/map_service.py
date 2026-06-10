from database import get_db
from models.warehouse import NodeCreate, EdgeCreate


def get_all_nodes():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM nodes").fetchall()
        return [dict(r) for r in rows]


def get_all_edges():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM edges").fetchall()
        return [dict(r) for r in rows]


def create_node(node: NodeCreate):
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO nodes (x, y, node_type, label) VALUES (?, ?, ?, ?)",
            (node.x, node.y, node.node_type, node.label),
        )
        conn.commit()


def delete_node(node_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
        conn.commit()


def create_edge(edge: EdgeCreate):
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO edges (from_x, from_y, to_x, to_y, direction, weight) VALUES (?, ?, ?, ?, ?, ?)",
            (edge.from_x, edge.from_y, edge.to_x, edge.to_y, edge.direction, edge.weight),
        )
        if edge.direction == "bidirectional":
            conn.execute(
                "INSERT OR REPLACE INTO edges (from_x, from_y, to_x, to_y, direction, weight) VALUES (?, ?, ?, ?, ?, ?)",
                (edge.to_x, edge.to_y, edge.from_x, edge.from_y, edge.direction, edge.weight),
            )
        conn.commit()


def delete_edge(edge_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
        conn.commit()


def import_map(nodes: list[NodeCreate], edges: list[EdgeCreate]):
    with get_db() as conn:
        conn.execute("DELETE FROM edges")
        conn.execute("DELETE FROM nodes")
        for node in nodes:
            conn.execute(
                "INSERT OR REPLACE INTO nodes (x, y, node_type, label) VALUES (?, ?, ?, ?)",
                (node.x, node.y, node.node_type, node.label),
            )
        for edge in edges:
            conn.execute(
                "INSERT OR IGNORE INTO edges (from_x, from_y, to_x, to_y, direction, weight) VALUES (?, ?, ?, ?, ?, ?)",
                (edge.from_x, edge.from_y, edge.to_x, edge.to_y, edge.direction, edge.weight),
            )
            if edge.direction == "bidirectional":
                conn.execute(
                    "INSERT OR IGNORE INTO edges (from_x, from_y, to_x, to_y, direction, weight) VALUES (?, ?, ?, ?, ?, ?)",
                    (edge.to_x, edge.to_y, edge.from_x, edge.from_y, edge.direction, edge.weight),
                )
        conn.commit()


def build_adjacency():
    """Build adjacency dict from edges. Key: (x,y), Value: list of (nx, ny)."""
    nodes = get_all_nodes()
    edges = get_all_edges()

    node_set = {(n["x"], n["y"]) for n in nodes}
    nogo = {(n["x"], n["y"]) for n in nodes if n["node_type"] == "nogo"}

    adj = {pos: [] for pos in node_set if pos not in nogo}

    for e in edges:
        src = (e["from_x"], e["from_y"])
        dst = (e["to_x"], e["to_y"])
        if src in adj and dst not in nogo:
            adj[src].append(dst)

    return adj, node_set, nogo


def get_chargers():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM chargers").fetchall()
        return [dict(r) for r in rows]


def create_charger(x: int, y: int, total_slots: int = 1):
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO chargers (x, y, total_slots, occupied_slots) VALUES (?, ?, ?, 0)",
            (x, y, total_slots),
        )
        conn.commit()
