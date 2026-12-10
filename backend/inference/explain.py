from functools import lru_cache

import numpy as np
from lime.lime_tabular import LimeTabularExplainer
import shap

NUM_FEATURES = 5
NUM_LIME_SAMPLES = 500
NUM_SHAP_SAMPLES = 200


@lru_cache(maxsize=1)
def _background(engine):
    feat_slice = slice(2, 2 + engine.num_features)
    train_idx = np.concatenate([engine.split_indices["train"], engine.split_indices["val"]])
    sp_idx_all = np.array([c["sp"] for c in engine.connections])
    dp_idx_all = np.array([c["dp"] for c in engine.connections])

    x_flat_train = np.hstack([
        engine.node_features_raw[sp_idx_all[train_idx]][:, feat_slice],
        engine.node_features_raw[dp_idx_all[train_idx]][:, feat_slice],
    ]).astype(np.float32)

    feature_names = ["sp_" + f for f in engine.selected_features] + ["dp_" + f for f in engine.selected_features]
    class_names = list(engine.category_encoder.classes_)

    explainer = LimeTabularExplainer(
        x_flat_train, feature_names=feature_names, class_names=class_names,
        mode="classification", discretize_continuous=True, random_state=42,
    )

    rng = np.random.RandomState(42)
    bg_size = min(50, len(x_flat_train))
    bg_idx = rng.choice(len(x_flat_train), size=bg_size, replace=False)
    shap_background = x_flat_train[bg_idx]

    return explainer, shap_background, feature_names


def explain(engine, source_port, destination_port, features, dp_features=None):
    explainer, shap_background, feature_names = _background(engine)

    sp_vec = np.array([features[f] for f in engine.selected_features], dtype=np.float32)
    dp_source = dp_features if dp_features is not None else features
    dp_vec = np.array([dp_source[f] for f in engine.selected_features], dtype=np.float32)
    x_instance = np.concatenate([sp_vec, dp_vec])
    predict_fn = engine.predict_fn_for(source_port, destination_port)

    exp = explainer.explain_instance(
        x_instance, predict_fn, num_features=NUM_FEATURES, num_samples=NUM_LIME_SAMPLES, top_labels=1,
    )
    label_explained = list(exp.local_exp.keys())[0]
    lime_result = {
        "top_features": [{"feature": f, "weight": float(w)} for f, w in exp.as_list(label=label_explained)],
    }

    shap_explainer = shap.KernelExplainer(predict_fn, shap_background)
    sv = shap_explainer.shap_values(x_instance.reshape(1, -1), nsamples=NUM_SHAP_SAMPLES, silent=True)
    if isinstance(sv, list):
        class_shap = np.array(sv[label_explained])[0]
    else:
        arr = np.array(sv)
        class_shap = arr[0, :, label_explained] if arr.ndim == 3 else arr[0]
    shap_order = np.argsort(-np.abs(class_shap))[:NUM_FEATURES]
    shap_result = {
        "top_features": [{"feature": feature_names[i], "weight": float(class_shap[i])} for i in shap_order],
    }

    return {"lime": lime_result, "shap": shap_result}
