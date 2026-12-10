from fastapi import APIRouter

from data_loader import get_store

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

GENERAL_CRITERIA = ["informativeness", "quality", "coherence", "attributability", "overall_performance"]
DOMAIN_CRITERIA = [
    "attack_confirmation", "attack_start_time", "attack_origin",
    "affected_nodes", "periodic_pattern", "targeted_services",
]


@router.get("/baseline")
def baseline_comparison():
    store = get_store()
    df = store.baseline_comparison.reset_index().rename(columns={"index": "model"})
    return df.to_dict("records")


@router.get("/confusion-matrix")
def confusion_matrix():
    store = get_store()
    df = store.confusion_matrix
    return {"labels": list(df.columns), "matrix": df.values.tolist()}


@router.get("/pruning")
def pruning_summary():
    return get_store().pruning_summary


@router.get("/ablation")
def ablation_summary():
    store = get_store()
    df = store.ablation_summary.reset_index().rename(columns={"index": "mode"})
    return df.to_dict("records")


@router.get("/judge")
def judge_summary():
    store = get_store()
    if store.judge_summary is None:
        return {"available": False, "general_criteria": GENERAL_CRITERIA, "domain_criteria": DOMAIN_CRITERIA, "items": []}
    df = store.judge_summary.reset_index().rename(columns={"index": "mode"})
    return {
        "available": True,
        "general_criteria": [c for c in GENERAL_CRITERIA if c in df.columns],
        "domain_criteria": [c for c in DOMAIN_CRITERIA if c in df.columns],
        "items": df.to_dict("records"),
    }
