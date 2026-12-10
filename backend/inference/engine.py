import json
import os
import pickle
import threading
from functools import lru_cache

import numpy as np
import scipy.sparse as sp
import torch
import torch.nn as nn
from torch_geometric.nn import SAGEConv

DATA_DIR = os.environ.get(
    "KLAGE_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "processed"),
)

SP_ROLE = -1
DP_ROLE = -2


def _path(name):
    return os.path.join(DATA_DIR, name)


def _load_pkl(name):
    with open(_path(name), "rb") as f:
        return pickle.load(f)


def _load_json(name):
    with open(_path(name)) as f:
        return json.load(f)


class GraphSAGEEncoder(nn.Module):
    def __init__(self, in_dim, hidden_dim, out_dim):
        super().__init__()
        self.conv1 = SAGEConv(in_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, out_dim)

    def forward(self, x, edge_index):
        h = torch.relu(self.conv1(x, edge_index))
        h = self.conv2(h, edge_index)
        return h


class GraphSAGEClassifier(nn.Module):
    def __init__(self, in_dim, hidden_dim, embed_dim, num_classes):
        super().__init__()
        self.encoder = GraphSAGEEncoder(in_dim, hidden_dim, embed_dim)
        self.classifier = nn.Linear(embed_dim * 2, num_classes)

    def forward(self, x, edge_index, sp_idx, dp_idx):
        h = self.encoder(x, edge_index)
        embed = torch.cat([h[sp_idx], h[dp_idx]], dim=1)
        return self.classifier(embed)


class LiveConnectionRecord:

    def __init__(self, connection_idx, source_port, destination_port, protocol,
                 sp_features, dp_features, predicted_category, confidence,
                 true_category=None, source="live"):
        self.connection_idx = connection_idx
        self.source_port = source_port
        self.destination_port = destination_port
        self.protocol = protocol
        self.sp_features = sp_features
        self.dp_features = dp_features
        self.raw_features = sp_features
        self.predicted_category = predicted_category
        self.confidence = confidence
        self.true_category = true_category
        self.source = source
        self.explanation = None
        self.reports = {}

    def as_connection_dict(self):
        status = None
        if self.true_category is not None:
            status = "correct" if self.true_category == self.predicted_category else "incorrect"
        return {
            "Source_Port": self.source_port,
            "Destination_Port": self.destination_port,
            "Protocol": self.protocol,
            "True_Attack_Type": self.true_category,
            "Predicted_Attack_Type": self.predicted_category,
            "Scenario": "Benign" if self.predicted_category == "Benign" else "Malicious",
            "Status": status,
        }


class InferenceEngine:
    def __init__(self):
        self.node_features_raw = _load_pkl("node_features.pkl")
        dense_adjacency = _load_pkl("adjacency_matrix.pkl")
        self.adjacency_matrix = sp.csr_matrix(dense_adjacency.astype(np.float32))
        del dense_adjacency
        self.connections = _load_pkl("connections.pkl")
        self.split_indices = _load_pkl("split_indices.pkl")
        self.scaler = _load_pkl("feature_scaler.pkl")
        self.encoders = _load_pkl("cicids2017_encoders.pkl")
        self.feat_cfg = _load_json("cicids2017_selected_features.json")
        self.gs_config = _load_json("graphsage_config.json")

        self.category_encoder = self.encoders["category"]
        self.proto_encoder = self.encoders["proto"]
        self.selected_features = self.feat_cfg["selected_features"]
        self.num_features = len(self.selected_features)

        self.N = self.node_features_raw.shape[0]
        self.x_size = self.gs_config["in_dim"]

        node_features_scaled = self.scaler.transform(self.node_features_raw)
        n, f = node_features_scaled.shape
        if f < self.x_size:
            pad = np.zeros((n, self.x_size - f), dtype=node_features_scaled.dtype)
            self.node_features_padded = np.hstack([node_features_scaled, pad]).astype(np.float32)
        else:
            self.node_features_padded = node_features_scaled[:, :self.x_size].astype(np.float32)

        coo = self.adjacency_matrix.tocoo()
        base_edges = torch.stack([torch.from_numpy(coo.row).long(), torch.from_numpy(coo.col).long()])
        self_loops = torch.arange(self.N, dtype=torch.long)
        self.edge_index = torch.cat([base_edges, torch.stack([self_loops, self_loops])], dim=1)

        self.model = GraphSAGEClassifier(
            self.gs_config["in_dim"], self.gs_config["hidden_dim"],
            self.gs_config["embed_dim"], self.gs_config["num_classes"],
        )
        state_dict = torch.load(_path("graphsage_model.pth"), map_location="cpu")
        self.model.load_state_dict(state_dict)
        self.model.eval()

        self.node_index = {}
        for i in range(self.N):
            role = int(self.node_features_raw[i, 0])
            port = int(self.node_features_raw[i, 1])
            if role in (SP_ROLE, DP_ROLE):
                self.node_index[(role, port)] = i

        self._lock = threading.Lock()
        self.live_connections = {}
        self._next_id = 10_000_000

    def _lookup_node(self, role, port):
        return self.node_index.get((role, port))

    def _build_rows(self, role, port, feat_batch):
        n = feat_batch.shape[0]
        raw = np.zeros((n, 2 + self.num_features), dtype=np.float32)
        raw[:, 0] = role
        raw[:, 1] = port
        raw[:, 2:] = feat_batch
        scaled = self.scaler.transform(raw)
        f = scaled.shape[1]
        if f < self.x_size:
            pad = np.zeros((n, self.x_size - f), dtype=scaled.dtype)
            return np.hstack([scaled, pad]).astype(np.float32)
        return scaled[:, :self.x_size].astype(np.float32)

    MAX_NEIGHBORS_PER_TEMP_NODE = 200

    def _neighbors_of(self, node_idx):
        row = self.adjacency_matrix.getrow(node_idx)
        neighbors = row.indices
        if len(neighbors) > self.MAX_NEIGHBORS_PER_TEMP_NODE:
            rng = np.random.RandomState(42)
            neighbors = rng.choice(neighbors, size=self.MAX_NEIGHBORS_PER_TEMP_NODE, replace=False)
        return neighbors

    def _forward_batch(self, source_port, destination_port, sp_feat_batch, dp_feat_batch):
        n = sp_feat_batch.shape[0]
        sp_base_idx = self._lookup_node(SP_ROLE, source_port)
        dp_base_idx = self._lookup_node(DP_ROLE, destination_port)

        sp_rows = self._build_rows(SP_ROLE, source_port, sp_feat_batch)
        dp_rows = self._build_rows(DP_ROLE, destination_port, dp_feat_batch)
        x_ext = np.vstack([self.node_features_padded, sp_rows, dp_rows])

        new_sp_idx = np.arange(self.N, self.N + n)
        new_dp_idx = np.arange(self.N + n, self.N + 2 * n)
        all_new = np.concatenate([new_sp_idx, new_dp_idx])

        edge_parts = [self.edge_index, torch.LongTensor(np.vstack([all_new, all_new]))]
        for base_idx, new_idx in ((sp_base_idx, new_sp_idx), (dp_base_idx, new_dp_idx)):
            if base_idx is None:
                continue
            neighbors = self._neighbors_of(base_idx)
            if len(neighbors) == 0:
                continue
            for ni in new_idx:
                src = np.full(len(neighbors), ni)
                edge_parts.append(torch.LongTensor(np.vstack([neighbors, src])))

        edge_index_ext = torch.cat(edge_parts, dim=1)
        with torch.no_grad():
            logits = self.model(
                torch.FloatTensor(x_ext), edge_index_ext,
                torch.LongTensor(new_sp_idx), torch.LongTensor(new_dp_idx),
            )
            probs = torch.softmax(logits, dim=1).numpy()
        return probs

    def predict_fn_for(self, source_port, destination_port):
        def predict_fn(x):
            x = np.asarray(x, dtype=np.float32)
            sp_batch = x[:, :self.num_features]
            dp_batch = x[:, self.num_features:]
            return self._forward_batch(source_port, destination_port, sp_batch, dp_batch)
        return predict_fn

    def score(self, source_port, destination_port, protocol, features, dp_features=None,
              true_category=None, connection_idx=None, source="live"):
        sp_vec = np.array([[features[f] for f in self.selected_features]], dtype=np.float32)
        dp_source = dp_features if dp_features is not None else features
        dp_vec = np.array([[dp_source[f] for f in self.selected_features]], dtype=np.float32)
        probs = self._forward_batch(source_port, destination_port, sp_vec, dp_vec)[0]
        pred_idx = int(np.argmax(probs))
        predicted_category = self.category_encoder.inverse_transform([pred_idx])[0]
        confidence = float(probs[pred_idx])

        with self._lock:
            if connection_idx is None:
                connection_idx = self._next_id
                self._next_id += 1
            record = LiveConnectionRecord(
                connection_idx, source_port, destination_port, protocol,
                dict(features), dict(dp_source), predicted_category, confidence,
                true_category=true_category, source=source,
            )
            self.live_connections[connection_idx] = record
        return record

    def get_live_connection(self, connection_idx):
        return self.live_connections.get(connection_idx)


@lru_cache(maxsize=1)
def get_engine():
    return InferenceEngine()
