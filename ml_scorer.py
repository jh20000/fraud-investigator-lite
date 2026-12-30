"""Inference for the trained LightGBM model; no heuristic fallback."""
import gzip
import json
from pathlib import Path
from functools import lru_cache

import lightgbm as lgb
import numpy as np
import pandas as pd

ASSETS = Path(__file__).resolve().parent / "model_assets"


@lru_cache(maxsize=1)
def load_schema():
    with (ASSETS / "feature_schema.json").open(encoding="utf-8") as f:
        schema = json.load(f)
    features = schema["features"]
    if len(features) != len(set(features)) or not 0 < schema["threshold"] < 1:
        raise ValueError("Invalid feature schema")
    return schema


@lru_cache(maxsize=1)
def load_model():
    plain = ASSETS / "model.txt"
    compressed = ASSETS / "model.txt.gz"
    if plain.is_file():
        booster = lgb.Booster(model_file=str(plain))
    else:
        with gzip.open(compressed, "rt", encoding="utf-8") as f:
            booster = lgb.Booster(model_str=f.read())
    schema = load_schema()
    if booster.feature_name() != schema["features"]:
        raise ValueError("Model features do not match feature_schema.json")
    if booster.current_iteration() != schema["best_iteration"]:
        raise ValueError("Model iteration count does not match feature schema")
    return booster


def prepare_features(frame):
    names = load_schema()["features"]
    if not frame.columns.is_unique:
        raise ValueError("Duplicate input columns")
    missing = [name for name in names if name not in frame.columns]
    if missing:
        raise ValueError(f"Required features missing: {missing}")
    x = frame.loc[:, names].apply(pd.to_numeric, errors="raise").astype("float32")
    if np.isinf(x.to_numpy()).any():
        raise ValueError("Infinite features are not supported")
    codes = x["category_code"].dropna()
    limit = len(load_schema()["category_values"])
    if ((codes != np.floor(codes)) | (codes < -1) | (codes >= limit)).any():
        raise ValueError("Invalid category_code")
    return x


def predict_scores(frame):
    x = prepare_features(frame)
    return np.asarray(load_model().predict(x, num_threads=2), dtype=float)


def get_ml_score(transaction):
    """Compute a score from all 16 precomputed features, not a stored score."""
    return float(predict_scores(pd.DataFrame([dict(transaction)]))[0])


def explain_score(frame):
    x = prepare_features(frame)
    values = np.asarray(load_model().predict(x, pred_contrib=True, num_threads=2))
    return pd.DataFrame(values[:, :-1], columns=x.columns, index=x.index)
