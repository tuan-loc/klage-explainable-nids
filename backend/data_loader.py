import json
import os
import pickle
from functools import lru_cache

import numpy as np
import pandas as pd

DATA_DIR = os.environ.get(
    "KLAGE_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "data", "processed"),
)


def _path(name):
    return os.path.join(DATA_DIR, name)


def _load_pkl(name):
    with open(_path(name), "rb") as f:
        return pickle.load(f)


def _load_json(name):
    with open(_path(name)) as f:
        return json.load(f)


class Store:
    def __init__(self):
        self.node_features = _load_pkl("node_features.pkl")
        self.adjacency_matrix = _load_pkl("adjacency_matrix.pkl")
        self.connections = _load_pkl("connections.pkl")
        self.node_list = _load_json("node_list.json")
        self.split_indices = _load_pkl("split_indices.pkl")
        self.encoders = _load_pkl("cicids2017_encoders.pkl")
        self.feat_cfg = _load_json("cicids2017_selected_features.json")
        self.lime_explanations = _load_json("lime_explanations.json")
        self.llm_reports = _load_json("llm_reports.json")

        self.report_df = pd.read_csv(_path("connections_predicted.csv"))
        self.report_df.insert(0, "connection_idx", [int(i) for i in self.split_indices["test"]])

        self.baseline_comparison = pd.read_csv(_path("baseline_comparison.csv"), index_col=0)
        self.confusion_matrix = pd.read_csv(_path("confusion_matrix.csv"), index_col=0)
        self.pruning_summary = _load_json("pruning_summary.json")
        self.ablation_summary = pd.read_csv(_path("ablation_summary.csv"), index_col=0)

        judge_path = _path("llm_judge_summary.csv")
        self.judge_summary = pd.read_csv(judge_path, index_col=0) if os.path.exists(judge_path) else None

        self.category_encoder = self.encoders["category"]
        self.selected_features = self.feat_cfg["selected_features"]

        self.reports_by_connection = {}
        for r in self.llm_reports:
            self.reports_by_connection.setdefault(r["connection_idx"], {})[r["mode"]] = r["report"]

        rows = []
        for idx, conn in enumerate(self.connections):
            category = self.category_encoder.inverse_transform([conn["label"]])[0]
            rows.append({
                "connection_idx": idx,
                "category": category,
                "sport": self.node_port(conn["sp"]),
                "dport": self.node_port(conn["dp"]),
            })
        self.triples = pd.DataFrame(rows)

    def node_type(self, index):
        raw_type = self.node_features[index, 0]
        if raw_type == -3:
            return "at"
        if raw_type == -1:
            return "sp"
        return "dp"

    def node_port(self, index):
        return int(self.node_features[index, 1])

    def connection_context(self, connection_idx):
        conn = self.connections[connection_idx]
        sp_port = self.node_port(conn["sp"])
        dp_port = self.node_port(conn["dp"])
        category = self.category_encoder.inverse_transform([conn["label"]])[0]

        traffic_metrics = {
            f: round(float(self.node_features[conn["sp"], 2 + i]), 4)
            for i, f in enumerate(self.selected_features)
        }

        return {
            "connection_idx": connection_idx,
            "source_port": sp_port,
            "destination_port": dp_port,
            "category": category,
            "traffic_metrics": traffic_metrics,
            "has_explanation": str(connection_idx) in self.lime_explanations,
            "has_reports": connection_idx in self.reports_by_connection,
        }


@lru_cache(maxsize=1)
def get_store():
    return Store()
