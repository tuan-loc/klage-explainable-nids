import pandas as pd
from fastapi import APIRouter, HTTPException

from data_loader import get_store
from inference.engine import get_engine

router = APIRouter(prefix="/api/graph", tags=["graph"])


def _sp_id(port):
    return f"sp_{port}"


def _dp_id(port):
    return f"dp_{port}"


def _at_id(category):
    return f"at_{category}"


def _build_graph(triples_df):
    nodes = {}
    edges = []
    edge_seen = set()

    for row in triples_df.itertuples(index=False):
        at, sp, dp = _at_id(row.category), _sp_id(row.sport), _dp_id(row.dport)
        nodes.setdefault(at, {"id": at, "type": "at", "label": row.category})
        nodes.setdefault(sp, {"id": sp, "type": "sp", "label": str(row.sport)})
        nodes.setdefault(dp, {"id": dp, "type": "dp", "label": str(row.dport)})

        key1 = (at, sp, "caused")
        if key1 not in edge_seen:
            edge_seen.add(key1)
            edges.append({"source": at, "target": sp, "relation": "caused"})

        key2 = (sp, dp, "connected")
        if key2 not in edge_seen:
            edge_seen.add(key2)
            edges.append({"source": sp, "target": dp, "relation": "connected"})

    return {"nodes": list(nodes.values()), "edges": edges}


@router.get("/overview")
def graph_overview(limit: int = 300, seed: int = 42):
    store = get_store()
    unique_triples = store.triples[["category", "sport", "dport"]].drop_duplicates()
    if len(unique_triples) > limit:
        unique_triples = unique_triples.sample(n=limit, random_state=seed)
    return _build_graph(unique_triples)


@router.get("/connection/{connection_idx}")
def graph_for_connection(connection_idx: int, context_limit: int = 12):
    store = get_store()
    engine = get_engine()

    record = engine.get_live_connection(connection_idx)
    if record is not None:
        category = record.predicted_category
        sport, dport = record.source_port, record.destination_port
    elif 0 <= connection_idx < len(store.connections):
        row = store.triples.iloc[connection_idx]
        category, sport, dport = row["category"], row["sport"], row["dport"]
    else:
        raise HTTPException(status_code=404, detail="connection not found")

    context = store.triples[
        (store.triples["sport"] == sport) | (store.triples["dport"] == dport)
    ]
    if len(context) > context_limit:
        context = context.sample(n=context_limit, random_state=42)
    focus_row = pd.DataFrame([{"category": category, "sport": sport, "dport": dport}])
    context = pd.concat([context, focus_row], ignore_index=True).drop_duplicates()

    graph = _build_graph(context[["category", "sport", "dport"]])
    graph["focus"] = {
        "at": _at_id(category),
        "sp": _sp_id(sport),
        "dp": _dp_id(dport),
    }
    return graph
