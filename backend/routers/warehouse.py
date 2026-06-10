from fastapi import APIRouter, HTTPException
from models.warehouse import NodeCreate, NodeOut, EdgeCreate, EdgeOut, MapData, ChargerCreate, ChargerOut
from services import map_service

router = APIRouter(tags=["warehouse"])


@router.get("/map")
def get_map():
    nodes = map_service.get_all_nodes()
    edges = map_service.get_all_edges()
    chargers = map_service.get_chargers()
    return {"nodes": nodes, "edges": edges, "chargers": chargers}


@router.post("/map/nodes")
def create_node(node: NodeCreate):
    map_service.create_node(node)
    return {"status": "ok"}


@router.delete("/map/nodes/{node_id}")
def delete_node(node_id: int):
    map_service.delete_node(node_id)
    return {"status": "ok"}


@router.post("/map/edges")
def create_edge(edge: EdgeCreate):
    map_service.create_edge(edge)
    return {"status": "ok"}


@router.delete("/map/edges/{edge_id}")
def delete_edge(edge_id: int):
    map_service.delete_edge(edge_id)
    return {"status": "ok"}


@router.post("/map/import")
def import_map(data: MapData):
    map_service.import_map(data.nodes, data.edges)
    return {"status": "ok", "nodes": len(data.nodes), "edges": len(data.edges)}


@router.get("/map/export")
def export_map():
    nodes = map_service.get_all_nodes()
    edges = map_service.get_all_edges()
    return {"nodes": nodes, "edges": edges}


@router.get("/chargers")
def get_chargers():
    return map_service.get_chargers()


@router.post("/chargers")
def create_charger(charger: ChargerCreate):
    map_service.create_charger(charger.x, charger.y, charger.total_slots)
    return {"status": "ok"}
