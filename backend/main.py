import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from data_loader import DATA_DIR, get_store
from inference.engine import get_engine
from routers import connections, graph, live, metrics

app = FastAPI(title="KLAGE-Lite Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graph.router)
app.include_router(connections.router)
app.include_router(metrics.router)
app.include_router(live.router)

if os.path.isdir(DATA_DIR):
    app.mount("/static", StaticFiles(directory=DATA_DIR), name="static")


@app.on_event("startup")
def warm_up():
    get_store()
    get_engine()


@app.get("/api/health")
def health():
    store = get_store()
    engine = get_engine()
    return {
        "status": "ok",
        "nodes": int(store.node_features.shape[0]),
        "connections": len(store.connections),
        "test_connections": len(store.report_df),
        "live_connections_scored": len(engine.live_connections),
    }
