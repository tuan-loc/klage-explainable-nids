from fastapi import APIRouter, HTTPException

from data_loader import get_store
from inference.engine import get_engine
from inference import explain as explain_module
from inference import llm_report

router = APIRouter(prefix="/api/connections", tags=["connections"])


@router.get("")
def list_connections(limit: int = 50, offset: int = 0, category: str | None = None, status: str | None = None):
    store = get_store()
    df = store.report_df
    if category:
        df = df[df["Predicted_Attack_Type"] == category]
    if status:
        df = df[df["Status"] == status]
    total = len(df)
    page = df.iloc[offset:offset + limit]
    return {"total": total, "offset": offset, "limit": limit, "items": page.to_dict("records")}


def _live_detail(connection_idx):
    engine = get_engine()
    record = engine.get_live_connection(connection_idx)
    if record is None:
        return None
    return {
        "connection": record.as_connection_dict(),
        "explanation": record.explanation,
        "reports": record.reports or None,
    }


@router.get("/{connection_idx}")
def get_connection(connection_idx: int):
    live_detail = _live_detail(connection_idx)
    if live_detail is not None:
        return live_detail

    store = get_store()
    matches = store.report_df[store.report_df["connection_idx"] == connection_idx]
    if not matches.empty:
        row = matches.iloc[0].to_dict()
        key = str(connection_idx)
        return {
            "connection": row,
            "explanation": store.lime_explanations.get(key),
            "reports": store.reports_by_connection.get(connection_idx),
        }

    raise HTTPException(status_code=404, detail="connection not found")


@router.post("/{connection_idx}/explain")
def explain_connection(connection_idx: int):
    engine = get_engine()
    record = engine.get_live_connection(connection_idx)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail="on-demand explain is only available for live/simulated connections scored by this session",
        )
    if record.explanation is None:
        record.explanation = explain_module.explain(
            engine, record.source_port, record.destination_port,
            record.sp_features, dp_features=record.dp_features,
        )
    return record.explanation


@router.post("/{connection_idx}/report")
def generate_report(connection_idx: int, mode: str = "adv"):
    if mode not in ("base", "int", "adv"):
        raise HTTPException(status_code=400, detail="mode must be one of: base, int, adv")

    engine = get_engine()
    record = engine.get_live_connection(connection_idx)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail="on-demand report is only available for live/simulated connections scored by this session",
        )
    if mode not in record.reports:
        try:
            record.reports[mode] = llm_report.generate_report(record, mode=mode, explanation=record.explanation)
        except Exception as e:
            raise HTTPException(status_code=503, detail=str(e))
    return {"mode": mode, "report": record.reports[mode]}
