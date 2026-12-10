import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from data_loader import get_store
from inference.engine import get_engine
from capture.cicflowmeter_bridge import flow_events

router = APIRouter(tags=["live"])

SIMULATE_INTERVAL_SECONDS = 1.5


def _event_from_record(record):
    return {
        "connection_idx": record.connection_idx,
        "scenario": "Benign" if record.predicted_category == "Benign" else "Malicious",
        "predicted_attack_type": record.predicted_category,
        "source_port": record.source_port,
        "destination_port": record.destination_port,
        "protocol": record.protocol,
        "status": (
            "correct" if record.true_category is not None and record.true_category == record.predicted_category
            else ("incorrect" if record.true_category is not None else None)
        ),
        "has_reports": bool(record.reports),
    }


def _protocol_for(store, connection_idx):
    matches = store.report_df[store.report_df["connection_idx"] == connection_idx]
    if matches.empty:
        return "Unknown"
    return matches.iloc[0]["Protocol"]


async def _simulate_loop(websocket: WebSocket):
    store = get_store()
    engine = get_engine()
    test_idx = list(engine.split_indices["test"])
    i = 0
    while True:
        conn_idx = int(test_idx[i % len(test_idx)])
        conn = engine.connections[conn_idx]
        sp_node, dp_node = conn["sp"], conn["dp"]

        source_port = int(engine.node_features_raw[sp_node, 1])
        destination_port = int(engine.node_features_raw[dp_node, 1])
        sp_features = {
            f: float(engine.node_features_raw[sp_node, 2 + j])
            for j, f in enumerate(engine.selected_features)
        }
        dp_features = {
            f: float(engine.node_features_raw[dp_node, 2 + j])
            for j, f in enumerate(engine.selected_features)
        }
        true_category = engine.category_encoder.inverse_transform([conn["label"]])[0]
        protocol = _protocol_for(store, conn_idx)

        record = engine.score(
            source_port, destination_port, protocol, sp_features, dp_features=dp_features,
            true_category=true_category, connection_idx=conn_idx, source="simulate",
        )
        await websocket.send_json(_event_from_record(record))
        i += 1
        await asyncio.sleep(SIMULATE_INTERVAL_SECONDS)


@router.websocket("/ws/live/simulate")
async def live_simulate(websocket: WebSocket):
    await websocket.accept()
    try:
        await _simulate_loop(websocket)
    except WebSocketDisconnect:
        return


@router.websocket("/ws/live/capture")
async def live_capture(websocket: WebSocket):
    await websocket.accept()
    engine = get_engine()
    try:
        async for flow in flow_events():
            record = engine.score(
                flow.source_port, flow.destination_port, flow.protocol, flow.features,
                true_category=None, source="live",
            )
            await websocket.send_json(_event_from_record(record))
    except WebSocketDisconnect:
        return
