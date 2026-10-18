#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
s5_evaluate_isc_final_v5_2_2_s2_scale_patch.py

Premium ISC/Springer Stage-5 evaluation and figure-generation script for the
miRNA-RNA interaction-strength manuscript.

Run from VS Code with no command-line arguments. The script is designed for the
project layout:
    <project_root>/codes/Version 4/s5_evaluate_isc_final.py
    <project_root>/config.json
    <project_root>/dataset/processed_for_dl/*.npz
    <project_root>/experiments/<experiment_id>/models/*.keras
    <project_root>/experiments/<experiment_id>/evaluation/

Main safeguards:
- No figure-visible use of "affinity", "affinity-like", "ground truth", MAE, or RMSE.
- p-values are never displayed as p=0.
- Metrics are computed from row-level predictions when available or from the model/test tensors when needed.
- predictions_and_residuals.csv, metrics_summary.csv, performance_metrics.csv,
  metrics_bootstrap_ci.csv, calibration_bins.csv, and manifest.json are exported.
- Main figures and supplementary figures are exported as PDF, SVG, PNG, and JPG.

For perfect reproducibility, run this after the final model and final processed test tensors are fixed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import types
import traceback
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.collections import LineCollection

from scipy import stats
from scipy.stats import pearsonr, spearmanr, jarque_bera, linregress

from sklearn.metrics import (
    r2_score,
    mean_squared_error,
    mean_absolute_error,
    roc_curve,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score,
)

# -----------------------------------------------------------------------------
# Manuscript-safe labels
# -----------------------------------------------------------------------------
REF_LABEL = "Reference interaction-strength label"
PRED_LABEL = "Predicted interaction-strength score"
SCORE_LABEL = "Empirical interaction-strength score"
BIN_LABEL = "Interaction-strength bin"
DECILE_LABEL = "Reference-label decile"
RESID_LABEL = "Residual (reference - predicted)"
ABS_RESID_LABEL = "Absolute residual"
AVG_LABEL = "Mean of reference and predicted scores"
DIFF_LABEL = "Difference (reference - predicted)"
DENSITY_LABEL = "Relative density"
COUNT_LABEL = "Count"

BANNED_VISIBLE_TERMS = [
    "affinity", "affinity-like", "binding affinity", "ground truth",
    "decision-ready", "practical interchangeability", "p=0", "p = 0",
    "MAE", "RMSE", "N = 40.000", "N=40.000"
]

DEFAULT_PROJECT_ROOT = Path(r"E:/1. Github/1. miRNA-RNA-Deep-Learning-Model")
DEFAULT_OUTPUT_SUBDIR = Path("figures_isc_final_v5_2_2")
RNG_SEED = 2026

# Metrics are retained in CSVs but not displayed in figure annotations.
DISPLAY_MAE_RMSE_IN_FIGURES = False

# -----------------------------------------------------------------------------
# Utility helpers
# -----------------------------------------------------------------------------
def fmt_p(p: Any) -> str:
    """Format p-values without ever displaying p=0."""
    try:
        if p is None:
            return "p not interpreted"
        p = float(p)
        if np.isnan(p):
            return "p not interpreted"
        if p == 0 or p < 1e-300:
            return "p < machine precision"
        if p < 0.001:
            return f"p = {p:.2e}"
        return f"p = {p:.3f}"
    except Exception:
        return "p not interpreted"


def fmt_n(n: Any) -> str:
    try:
        return f"{int(n):,}"
    except Exception:
        return str(n)


def fmt_float(x: Any, digits: int = 3) -> str:
    try:
        x = float(x)
        if not np.isfinite(x):
            return "not interpreted"
        return f"{x:.{digits}f}"
    except Exception:
        return "not interpreted"


def set_premium_style(dpi: int = 600) -> None:
    """Style-lock settings to mimic the premium legacy figures."""
    mpl.rcParams.update({
        "figure.dpi": 145,
        "savefig.dpi": dpi,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.035,
        "font.family": "DejaVu Sans",
        "font.size": 10.0,
        "axes.labelsize": 11.4,
        "axes.titlesize": 14.4,
        "axes.titleweight": "regular",
        "axes.linewidth": 1.15,
        "xtick.labelsize": 9.8,
        "ytick.labelsize": 9.8,
        "legend.fontsize": 9.2,
        "legend.frameon": True,
        "legend.framealpha": 0.88,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "axes.grid": True,
        "grid.color": "#D9DEE8",
        "grid.linewidth": 0.55,
        "grid.alpha": 0.55,
        "axes.facecolor": "#FCFCFD",
        "figure.facecolor": "white",
        "axes.edgecolor": "#111827",
        "xtick.color": "#111827",
        "ytick.color": "#111827",
        "axes.labelcolor": "#111827",
        "axes.titlepad": 9,
    })


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_figure(fig: plt.Figure, out_base: Path, formats: Iterable[str], dpi: int = 600) -> List[str]:
    paths: List[str] = []
    for ext in formats:
        ext = ext.lower().strip(".")
        out = out_base.with_suffix(f".{ext}")
        kwargs: Dict[str, Any] = {"bbox_inches": "tight", "pad_inches": 0.045}
        if ext in {"png", "jpg", "jpeg"}:
            kwargs.update({"dpi": dpi, "facecolor": "white"})
        if ext in {"jpg", "jpeg"}:
            kwargs.update({"pil_kwargs": {"quality": 95}})
        fig.savefig(out, **kwargs)
        paths.append(str(out))
    plt.close(fig)
    return paths


def panel_label(ax: plt.Axes, label: str) -> None:
    ax.text(-0.125, 1.055, label, transform=ax.transAxes, ha="left", va="bottom",
            fontsize=14.5, fontweight="regular", color="#000000")


def stats_box(ax: plt.Axes, text: str, loc: str = "upper left", fontsize: float = 8.2) -> None:
    """Legacy-style annotation box: white fill, strong border, compact padding."""
    locs = {
        "upper left": (0.028, 0.972, "left", "top"),
        "upper right": (0.972, 0.972, "right", "top"),
        "lower left": (0.028, 0.035, "left", "bottom"),
        "lower right": (0.972, 0.035, "right", "bottom"),
        "center right": (0.972, 0.50, "right", "center"),
        "center left": (0.028, 0.50, "left", "center"),
    }
    x, y, ha, va = locs.get(loc, locs["upper left"])
    ax.text(x, y, text, transform=ax.transAxes, ha=ha, va=va, fontsize=fontsize,
            color="#111111", linespacing=1.18,
            bbox=dict(boxstyle="square,pad=0.34", facecolor="white", edgecolor="#111111", alpha=0.92, linewidth=1.05))


def subset_indices(n: int, max_n: int, seed: int = RNG_SEED) -> np.ndarray:
    if n <= max_n:
        return np.arange(n)
    rng = np.random.default_rng(seed)
    return np.sort(rng.choice(n, size=max_n, replace=False))


def norm01(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    mn, mx = np.nanmin(v), np.nanmax(v)
    if not np.isfinite(mn) or not np.isfinite(mx) or abs(mx - mn) < 1e-12:
        return np.full_like(v, 0.5, dtype=float)
    return (v - mn) / (mx - mn)
def relative_point_density(x: np.ndarray, y: np.ndarray, bins: int = 170) -> np.ndarray:
    """Approximate local point density normalized to 0-1, matching legacy relative-density colorbars."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    mask = np.isfinite(x) & np.isfinite(y)
    out = np.zeros_like(x, dtype=float)
    if mask.sum() < 5:
        return out
    xx, yy = x[mask], y[mask]
    H, xe, ye = np.histogram2d(xx, yy, bins=bins)
    xi = np.clip(np.searchsorted(xe, xx, side="right") - 1, 0, H.shape[0]-1)
    yi = np.clip(np.searchsorted(ye, yy, side="right") - 1, 0, H.shape[1]-1)
    d = H[xi, yi]
    out[mask] = norm01(d)
    return out


def colored_line(ax: plt.Axes, x: np.ndarray, y: np.ndarray, c: np.ndarray, cmap: LinearSegmentedColormap,
                 lw: float = 2.4, alpha: float = 0.98, zorder: int = 3) -> LineCollection:
    x = np.asarray(x, float); y = np.asarray(y, float); c = np.asarray(c, float)
    pts = np.array([x, y]).T.reshape(-1, 1, 2)
    segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
    lc = LineCollection(segs, cmap=cmap, norm=plt.Normalize(np.nanmin(c), np.nanmax(c)),
                        linewidth=lw, alpha=alpha, zorder=zorder)
    lc.set_array(c[:-1] if len(c) == len(x) else c)
    ax.add_collection(lc)
    return lc


def legacy_title(ax: plt.Axes, title: str) -> None:
    ax.set_title(title, fontsize=14.8, fontweight="regular", color="#111111", pad=10)


def soften_axes(ax: plt.Axes) -> None:
    ax.grid(True, color="#D9DEE8", linewidth=0.55, alpha=0.55)
    for spine in ax.spines.values():
        spine.set_linewidth(1.05)
        spine.set_color("#111111")


def format_metric_box_value(name: str, value: float, digits: int = 3) -> str:
    return f"{name} = {value:.{digits}f}"


def project_cmap(name: str = "isc") -> LinearSegmentedColormap:
    """Reference-style premium colormaps."""
    palettes = {
        # Low density magenta/red -> orange/yellow -> green/teal -> blue/purple, close to legacy density maps.
        "density": ["#A00044", "#E84A2A", "#FDBF6F", "#F7F7A1", "#7FCDBB", "#2C7FB8", "#253494"],
        # Absolute residual / difference: deep blue -> cyan -> green -> yellow -> orange -> red.
        "absres": ["#302A78", "#3366CC", "#2DD4BF", "#7CFC00", "#FFE94A", "#FF8C22", "#9F0000"],
        # Q-Q residual value: black/purple -> magenta -> orange -> pale yellow.
        "qq": ["#050505", "#2B0B67", "#8B1D99", "#E84A5F", "#FFAD60", "#FFF7B2"],
        # Distribution heat: black/purple -> magenta -> coral -> peach/yellow.
        "heat": ["#000000", "#2B0052", "#7A0177", "#D01C8B", "#F768A1", "#FDBE85", "#FFF7BC"],
        # Tolerance / recall gradient: purple -> blue -> teal -> green -> yellow.
        "slope": ["#481567", "#2D708E", "#21918C", "#35B779", "#B8DE29", "#FDE725"],
        # PR/F1 gradient: violet -> blue -> cyan -> green -> yellow -> orange -> red.
        "f1": ["#7400FF", "#3155FF", "#16C7FF", "#58F29B", "#F4E85E", "#FF8B38", "#F00000"],
        "cal": ["#6A00FF", "#00B6FF", "#72FFB0", "#F4F06A", "#FF8C38", "#F00000"],
        "count": ["#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725"],
        "hist": ["#B0004B", "#F0603B", "#FDBF71", "#F6F7A6", "#7CD7B3", "#3389C9", "#4B3F99"],
    }
    colors = palettes.get(name, palettes["density"])
    return LinearSegmentedColormap.from_list(name, colors)

# -----------------------------------------------------------------------------
# Project/data loading
# -----------------------------------------------------------------------------
def load_json(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def infer_project_root(explicit: Optional[str] = None) -> Path:
    if explicit:
        p = Path(explicit).expanduser()
        if p.exists():
            return p.resolve()
    script_dir = Path(__file__).resolve().parent
    if script_dir.name.lower() == "version 4" and script_dir.parent.name.lower() == "codes":
        root = script_dir.parent.parent
        if root.exists():
            return root.resolve()
    if DEFAULT_PROJECT_ROOT.exists():
        return DEFAULT_PROJECT_ROOT.resolve()
    # Walk upwards looking for config + dataset or experiments.
    for d in [script_dir, *script_dir.parents, Path.cwd(), *Path.cwd().parents]:
        if (d / "config.json").exists() and ((d / "dataset").exists() or (d / "experiments").exists()):
            return d.resolve()
    return Path.cwd().resolve()


def find_config(root: Path, explicit: Optional[str] = None) -> Path:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if p.exists():
            return p
        raise FileNotFoundError(f"Config file not found: {p}")
    candidates = [root / "config.json", Path(__file__).resolve().parent / "config.json", Path.cwd() / "config.json"]
    seen = set()
    for p in candidates:
        try:
            rp = p.resolve()
        except Exception:
            rp = p
        if str(rp).lower() in seen:
            continue
        seen.add(str(rp).lower())
        if rp.exists():
            return rp
    raise FileNotFoundError("config.json not found at project root or beside script.")


def resolve_experiment_dirs(root: Path, cfg: Dict[str, Any]) -> Tuple[Path, Path, Path]:
    exp_id = cfg.get("experiment_id", "exp_001_initial_run")
    exp_dir = root / "experiments" / exp_id
    eval_dir = exp_dir / "evaluation"
    model_dir = exp_dir / cfg.get("output_folders", {}).get("main_models_folder", "models")
    return exp_dir, eval_dir, model_dir


def detect_columns(df: pd.DataFrame) -> Tuple[str, str, Optional[str]]:
    cols = {c.lower(): c for c in df.columns}
    true_candidates = [
        "reference_interaction_strength_label", "reference", "y_true", "true", "observed", "obs",
        "reference_label", "interaction_score", "actual", "label"
    ]
    pred_candidates = [
        "predicted_interaction_strength_score", "predicted", "y_pred", "pred", "prediction",
        "model_prediction", "pred_score"
    ]
    resid_candidates = [
        "residual_reference_minus_predicted", "residual", "resid", "error", "difference"
    ]
    true_col = next((cols[c] for c in true_candidates if c in cols), None)
    pred_col = next((cols[c] for c in pred_candidates if c in cols), None)
    resid_col = next((cols[c] for c in resid_candidates if c in cols), None)
    if true_col is None or pred_col is None:
        raise ValueError(f"Could not detect true/prediction columns in {list(df.columns)}")
    return true_col, pred_col, resid_col


def load_prediction_csv(path: Path) -> Tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    df = pd.read_csv(path)
    tcol, pcol, _ = detect_columns(df)
    y_true = pd.to_numeric(df[tcol], errors="coerce").to_numpy(dtype=float)
    y_pred = pd.to_numeric(df[pcol], errors="coerce").to_numpy(dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    if mask.sum() != len(df):
        df = df.loc[mask].copy()
        y_true = y_true[mask]
        y_pred = y_pred[mask]
    return y_true.ravel(), y_pred.ravel(), df


def latest_file(paths: Iterable[Path]) -> Optional[Path]:
    good = [p for p in paths if p.exists()]
    if not good:
        return None
    return max(good, key=lambda p: p.stat().st_mtime)


def find_existing_predictions(eval_dir: Path, explicit: Optional[str] = None) -> Optional[Path]:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if p.exists():
            return p
        raise FileNotFoundError(f"Prediction-level CSV not found: {p}")
    candidates = []
    if eval_dir.exists():
        candidates.extend(eval_dir.rglob("predictions_and_residuals.csv"))
        candidates.extend(eval_dir.rglob("*predictions*residuals*.csv"))
        candidates.extend(eval_dir.rglob("*prediction_level*.csv"))
    return latest_file(candidates)


def load_npz_array(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        if "data" in z.files:
            return z["data"]
        if len(z.files) == 1:
            return z[z.files[0]]
        raise KeyError(f"Cannot infer array key in {path}; keys={z.files}")


def load_test_tensors(data_dir: Path) -> Tuple[Dict[str, np.ndarray], np.ndarray]:
    x_files = sorted(data_dir.glob("X_test_*.npz"))
    if not x_files:
        raise FileNotFoundError(f"No X_test_*.npz found in {data_dir}")
    y_path = data_dir / "y_test.npz"
    if not y_path.exists():
        raise FileNotFoundError(f"Missing y_test.npz in {data_dir}")
    X: Dict[str, np.ndarray] = {}
    for f in x_files:
        key = f.name.replace("X_test_", "").replace(".npz", "")
        X[key] = load_npz_array(f)
    y = load_npz_array(y_path).ravel()
    return X, y


def inverse_transform(y: np.ndarray, mode: str) -> np.ndarray:
    y = np.asarray(y, dtype=float).ravel()
    mode = (mode or "square").lower()
    if mode in {"none", "identity", "raw"}:
        return y
    if mode in {"square", "squared"}:
        return np.square(y)
    if mode in {"exp", "expm1"}:
        return np.expm1(y) if mode == "expm1" else np.exp(y)
    raise ValueError(f"Unsupported inverse transform: {mode}")


def build_custom_objects(project_root: Path):
    import tensorflow as tf
    for import_dir in [project_root / "codes" / "Version 4", project_root / "codes", project_root]:
        if import_dir.exists() and str(import_dir) not in sys.path:
            sys.path.insert(0, str(import_dir))
    custom_objects: Dict[str, Any] = {}
    try:
        from s3b_build_model import PositionalEncoding as PE  # type: ignore
        custom_objects["PositionalEncoding"] = PE
        print("[INFO] Loaded PositionalEncoding from s3b_build_model.py")
    except Exception as e:
        print(f"[WARN] Could not import s3b_build_model.PositionalEncoding ({e}). Using compatible fallback.")

        @tf.keras.utils.register_keras_serializable(name="PositionalEncoding")
        class PositionalEncoding(tf.keras.layers.Layer):  # type: ignore
            def __init__(self, max_len=500, embed_dim=5, **kwargs):
                super().__init__(**kwargs)
                self.max_len = int(max_len)
                self.embed_dim = int(embed_dim)

            def get_config(self):
                cfg = super().get_config()
                cfg.update({"max_len": self.max_len, "embed_dim": self.embed_dim})
                return cfg

            def _encoding(self, max_len, embed_dim):
                pos = tf.cast(tf.range(max_len)[:, tf.newaxis], tf.float32)
                i = tf.cast(tf.range(embed_dim)[tf.newaxis, :], tf.float32)
                angle_rates = 1.0 / tf.pow(10000.0, (2 * tf.floor(i / 2)) / tf.cast(embed_dim, tf.float32))
                angle_rads = pos * angle_rates
                sines = tf.sin(angle_rads[:, 0::2])
                coses = tf.cos(angle_rads[:, 1::2])
                if embed_dim % 2 == 0:
                    pe = tf.reshape(tf.stack([sines, coses], axis=-1), (max_len, embed_dim))
                else:
                    # Interleave as far as possible, then append final sine channel.
                    min_dim = tf.shape(coses)[1]
                    pair = tf.reshape(tf.stack([sines[:, :min_dim], coses], axis=-1), (max_len, min_dim * 2))
                    pe = tf.concat([pair, sines[:, min_dim:]], axis=1)
                return pe[tf.newaxis, :, :]

            def call(self, x):
                length = tf.shape(x)[1]
                pe = self._encoding(self.max_len, self.embed_dim)[:, :length, :]
                return x + tf.cast(pe, x.dtype)

        custom_objects["PositionalEncoding"] = PositionalEncoding
        # Module shim helps legacy Keras references to module='s3b_build_model'.
        shim = types.ModuleType("s3b_build_model")
        shim.PositionalEncoding = PositionalEncoding
        sys.modules.setdefault("s3b_build_model", shim)
    return custom_objects


def load_model_predictions(root: Path, cfg: Dict[str, Any], config_path: Path, inverse_mode: str) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any], Path, Path]:
    import tensorflow as tf
    exp_dir, eval_dir, model_dir = resolve_experiment_dirs(root, cfg)
    data_dir = root / cfg.get("data_folders", {}).get("main_dataset_folder", "dataset") / cfg.get("data_folders", {}).get("processed_for_dl_subfolder", "processed_for_dl")
    eval_params = cfg.get("evaluation_parameters", {})
    model_path = model_dir / eval_params.get("model_to_evaluate", "best_supreme_model.keras")
    history_path = model_dir / eval_params.get("history_to_load", "history_supreme_model.json")
    if not model_path.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    if not history_path.exists():
        raise FileNotFoundError(f"History file not found: {history_path}")
    print(f"[INFO] Loading tensors from: {data_dir}")
    X, y_raw = load_test_tensors(data_dir)
    y_true = inverse_transform(y_raw, inverse_mode)
    print(f"[INFO] Loading model: {model_path}")
    custom_objects = build_custom_objects(root)
    try:
        model = tf.keras.models.load_model(model_path, custom_objects=custom_objects, compile=False, safe_mode=False)
    except TypeError:
        model = tf.keras.models.load_model(model_path, custom_objects=custom_objects, compile=False)
    input_names = [inp.name.split(":")[0] for inp in model.inputs]
    feed: Dict[str, np.ndarray] = {}
    for name in input_names:
        short = name.replace("_input", "")
        candidates = [name, short]
        if name.endswith("_input"):
            candidates.append(name[:-6])
        matched = None
        for c in candidates:
            if c in X:
                matched = c
                break
        if matched is None:
            # tolerant substring matching
            for k in X:
                if k in name or name in k:
                    matched = k
                    break
        if matched is None:
            raise KeyError(f"Could not match model input '{name}' to test tensor keys {list(X)}")
        feed[name] = X[matched]
        print(f"[INFO] Matched input {name} <- {matched} {X[matched].shape}")
    pred_raw = model.predict(feed, batch_size=int(cfg.get("training_parameters", {}).get("batch_size", 256)), verbose=1).ravel()
    y_pred = inverse_transform(pred_raw, inverse_mode)
    history = load_json(history_path)
    return y_true, y_pred, history, data_dir, model_path


def find_history(root: Path, cfg: Dict[str, Any], eval_dir: Path) -> Dict[str, Any]:
    exp_id = cfg.get("experiment_id", "exp_001_initial_run")
    candidates = [
        root / "experiments" / exp_id / "models" / "history_supreme_model.json",
        root / "models" / exp_id / "history_supreme_model.json",
        eval_dir / "history_supreme_model.json",
        root / "history_supreme_model.json",
    ]
    for p in candidates:
        if p.exists():
            try:
                return load_json(p)
            except Exception:
                pass
    # Try latest history-like JSON under project; not too expensive for normal projects.
    history_files = list((root / "experiments").rglob("history*.json")) if (root / "experiments").exists() else []
    p = latest_file(history_files)
    if p:
        try:
            print(f"[INFO] Loaded latest history file: {p}")
            return load_json(p)
        except Exception:
            pass
    return {}

# -----------------------------------------------------------------------------
# Metrics
# -----------------------------------------------------------------------------
def concordance_cc(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    mt, mp = np.mean(y_true), np.mean(y_pred)
    vt, vp = np.var(y_true), np.var(y_pred)
    cov = np.mean((y_true - mt) * (y_pred - mp))
    return float((2 * cov) / (vt + vp + (mt - mp) ** 2))


def fisher_ci_r(r: float, n: int, alpha: float = 0.05) -> Tuple[float, float]:
    if n <= 3 or abs(r) >= 1:
        return (np.nan, np.nan)
    z = np.arctanh(r)
    se = 1 / math.sqrt(n - 3)
    zcrit = stats.norm.ppf(1 - alpha / 2)
    lo, hi = np.tanh([z - zcrit * se, z + zcrit * se])
    return float(lo), float(hi)


def calibration_stats(y_true: np.ndarray, y_pred: np.ndarray, n_bins: int = 5) -> Dict[str, Any]:
    edges = np.linspace(0, 1, n_bins + 1)
    rows = []
    total = len(y_true)
    ece = 0.0
    mce = 0.0
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (y_pred >= lo) & (y_pred <= hi if i == n_bins - 1 else y_pred < hi)
        n = int(mask.sum())
        if n == 0:
            continue
        pm = float(np.mean(y_pred[mask]))
        rm = float(np.mean(y_true[mask]))
        gap = abs(pm - rm)
        ece += (n / total) * gap
        mce = max(mce, gap)
        se = float(np.std(y_true[mask], ddof=1) / math.sqrt(n)) if n > 1 else np.nan
        rows.append({"bin": i + 1, "lo": lo, "hi": hi, "n": n, "pred_mean": pm, "ref_mean": rm, "se_ref": se, "abs_gap": gap})
    return {"ece": float(ece), "mce": float(mce), "bins": pd.DataFrame(rows)}


def high_interaction_metrics(y_true: np.ndarray, y_pred: np.ndarray, top_frac: float = 0.10) -> Dict[str, Any]:
    thr_ref = float(np.quantile(y_true, 1 - top_frac))
    y_bin = (y_true >= thr_ref).astype(int)
    try:
        auc = float(roc_auc_score(y_bin, y_pred))
        ap = float(average_precision_score(y_bin, y_pred))
        precision, recall, thresholds = precision_recall_curve(y_bin, y_pred)
        f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
        # thresholds has len = len(precision)-1; ignore final point with no threshold.
        if len(thresholds) > 0:
            j = int(np.nanargmax(f1[:-1])) if len(f1) > 1 else 0
            thr_pred = float(thresholds[j])
            prec = float(precision[j])
            sens = float(recall[j])
            pred_bin = (y_pred >= thr_pred).astype(int)
            tn = int(((pred_bin == 0) & (y_bin == 0)).sum())
            fp = int(((pred_bin == 1) & (y_bin == 0)).sum())
            spec = float(tn / max(1, tn + fp))
            best_f1 = float(f1[j])
        else:
            thr_pred = np.nan; prec = np.nan; sens = np.nan; spec = np.nan; best_f1 = np.nan
    except Exception:
        auc = ap = thr_pred = prec = sens = spec = best_f1 = np.nan
    return {
        "high_interaction_reference_threshold": thr_ref,
        "high_interaction_roc_auc": auc,
        "high_interaction_average_precision": ap,
        "high_interaction_f1_threshold": thr_pred,
        "high_interaction_precision": prec,
        "high_interaction_sensitivity": sens,
        "high_interaction_specificity": spec,
        "high_interaction_f1": best_f1,
    }


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    resid = y_true - y_pred
    n = len(y_true)
    r2 = float(r2_score(y_true, y_pred))
    pr, pp = pearsonr(y_true, y_pred)
    sr, sp = spearmanr(y_true, y_pred)
    lo, hi = fisher_ci_r(pr, n)
    slope, intercept, r_fit, p_fit, se_slope = linregress(y_true, y_pred)
    resid_mean = float(np.mean(resid))
    resid_sd = float(np.std(resid, ddof=1))
    loa_low = resid_mean - 1.96 * resid_sd
    loa_high = resid_mean + 1.96 * resid_sd
    outside = float(np.mean((resid < loa_low) | (resid > loa_high)))
    rho_pr, p_pr = spearmanr(y_pred, resid)
    avg = (y_true + y_pred) / 2
    ba_slope, ba_intercept, ba_r, ba_p, ba_se = linregress(avg, resid)
    jb = jarque_bera(resid)
    cal = calibration_stats(y_true, y_pred, n_bins=5)
    high = high_interaction_metrics(y_true, y_pred, top_frac=0.10)
    metrics = {
        "n": int(n),
        "r2": r2,
        "pearson_r": float(pr),
        "pearson_p": float(pp),
        "pearson_ci_low": lo,
        "pearson_ci_high": hi,
        "spearman_rho": float(sr),
        "spearman_p": float(sp),
        "ccc": concordance_cc(y_true, y_pred),
        "slope": float(slope),
        "intercept": float(intercept),
        "slope_p": float(p_fit),
        "slope_se": float(se_slope),
        "mse": float(mean_squared_error(y_true, y_pred)),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(math.sqrt(mean_squared_error(y_true, y_pred))),
        "residual_mean": resid_mean,
        "residual_sd": resid_sd,
        "residual_skew": float(stats.skew(resid, bias=False)),
        "residual_excess_kurtosis": float(stats.kurtosis(resid, fisher=True, bias=False)),
        "residual_jb_stat": float(jb.statistic),
        "residual_jb_p": float(jb.pvalue),
        "residual_pred_spearman": float(rho_pr),
        "residual_pred_spearman_p": float(p_pr),
        "loa_low": float(loa_low),
        "loa_high": float(loa_high),
        "outside_loa_fraction": outside,
        "ba_slope": float(ba_slope),
        "ba_intercept": float(ba_intercept),
        "ba_slope_p": float(ba_p),
        "ba_corr": float(ba_r),
        "ba_corr_p": float(ba_p),
        "ece": cal["ece"],
        "mce": cal["mce"],
        "calibration_bins_df": cal["bins"],
    }
    metrics.update(high)
    return metrics

# -----------------------------------------------------------------------------
# Exports
# -----------------------------------------------------------------------------
def export_prediction_level_data(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path) -> Path:
    resid = y_true - y_pred
    df = pd.DataFrame({
        "row_id": np.arange(1, len(y_true) + 1),
        "reference_interaction_strength_label": y_true,
        "predicted_interaction_strength_score": y_pred,
        "residual_reference_minus_predicted": resid,
        "absolute_residual": np.abs(resid),
        "average_reference_predicted_score": (y_true + y_pred) / 2,
        "split": "test",
    })
    path = out_dir / "predictions_and_residuals.csv"
    df.to_csv(path, index=False)
    return path


def export_metrics(metrics: Dict[str, Any], out_dir: Path, y_true: np.ndarray, y_pred: np.ndarray, bootstrap_n: int = 300, seed: int = RNG_SEED) -> Tuple[Path, Path, Path, Path]:
    summary_rows = []
    for k, v in metrics.items():
        if k == "calibration_bins_df":
            continue
        if isinstance(v, (int, float, np.integer, np.floating, str)):
            summary_rows.append({"metric": k, "value": v})
    summary = pd.DataFrame(summary_rows)
    summary_path = out_dir / "metrics_summary.csv"
    summary.to_csv(summary_path, index=False)

    perf_order = [
        ("N", metrics["n"]),
        ("R2", metrics["r2"]),
        ("Pearson r", metrics["pearson_r"]),
        ("Spearman rho", metrics["spearman_rho"]),
        ("CCC", metrics["ccc"]),
        ("MSE", metrics["mse"]),
        ("MAE", metrics["mae"]),
        ("RMSE", metrics["rmse"]),
        ("ECE", metrics["ece"]),
        ("MCE", metrics["mce"]),
        ("ROC-AUC", metrics["high_interaction_roc_auc"]),
        ("Average precision", metrics["high_interaction_average_precision"]),
    ]
    perf = pd.DataFrame(perf_order, columns=["Metric", "Value"])
    perf_path = out_dir / "performance_metrics.csv"
    perf.to_csv(perf_path, index=False)

    cal_path = out_dir / "calibration_bins.csv"
    metrics["calibration_bins_df"].to_csv(cal_path, index=False)

    rng = np.random.default_rng(seed)
    boot_rows = []
    n = len(y_true)
    if bootstrap_n and bootstrap_n > 0:
        for b in range(bootstrap_n):
            idx = rng.integers(0, n, n)
            yt, yp = y_true[idx], y_pred[idx]
            try:
                boot_rows.append({
                    "bootstrap": b + 1,
                    "r2": r2_score(yt, yp),
                    "pearson_r": pearsonr(yt, yp)[0],
                    "spearman_rho": spearmanr(yt, yp)[0],
                    "ccc": concordance_cc(yt, yp),
                    "mae": mean_absolute_error(yt, yp),
                    "rmse": math.sqrt(mean_squared_error(yt, yp)),
                })
            except Exception:
                pass
    boot_path = out_dir / "metrics_bootstrap_ci.csv"
    if boot_rows:
        pd.DataFrame(boot_rows).to_csv(boot_path, index=False)
    else:
        pd.DataFrame(columns=["bootstrap", "r2", "pearson_r", "spearman_rho", "ccc", "mae", "rmse"]).to_csv(boot_path, index=False)
    return summary_path, perf_path, cal_path, boot_path

# -----------------------------------------------------------------------------
# Figure functions
# -----------------------------------------------------------------------------
def common_limits(y_true: np.ndarray, y_pred: np.ndarray, pad_frac: float = 0.04) -> Tuple[float, float]:
    vals = np.concatenate([y_true, y_pred])
    lo = float(np.nanpercentile(vals, 0.2))
    hi = float(np.nanpercentile(vals, 99.8))
    rng = hi - lo
    return max(0, lo - pad_frac * rng), min(1, hi + pad_frac * rng)


def draw_workflow_figure(out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    # This is an optional clean replacement. The manuscript may use a separate legacy Fig. 1 if preferred.
    fig, ax = plt.subplots(figsize=(9.2, 4.2), constrained_layout=True)
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    steps = [
        ("Inputs", "miRNA, target and\noptional competitor\nsequences"),
        ("QC and tensorization", "Alphabet checks,\nlength control and\nfixed-shape arrays"),
        ("Neural model", "Convolutional sequence\nencoder with aggregation\nand attention"),
        ("Internal held-out\nevaluation", "Regression, residual\nand agreement metrics"),
        ("Calibration audit", "Reliability bins and\nhigh-interaction\nprioritization"),
        ("Ranked candidates", "Interaction-strength\nscores for downstream\nvalidation")
    ]
    xs = np.linspace(0.08, 0.92, len(steps))
    y = 0.56
    colors = ["#DDF8E8", "#DCEEFF", "#EDE9FE", "#FFF1D6", "#FFE6EA", "#E7F0FF"]
    for i, ((title, body), x, c) in enumerate(zip(steps, xs, colors)):
        box = FancyBboxPatch((x-0.067, y-0.13), 0.134, 0.26, boxstyle="round,pad=0.012,rounding_size=0.018",
                             facecolor=c, edgecolor="#164E63", linewidth=1.25)
        ax.add_patch(box)
        ax.text(x, y+0.050, title, ha="center", va="center", fontsize=8.2, fontweight="bold", color="#0F172A")
        ax.text(x, y-0.045, body, ha="center", va="center", fontsize=6.8, color="#334155", linespacing=1.16)
        if i < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((x+0.073, y), (xs[i+1]-0.073, y), arrowstyle="-|>", mutation_scale=12, lw=1.3, color="#155E75"))
    ax.text(0.5, 0.88, "Configuration-controlled sequence-to-interaction-strength modelling workflow",
            ha="center", va="center", fontsize=12.5, fontweight="bold", color="#073B4C")
    ax.text(0.5, 0.19, "The same preprocessing constraints are applied during evaluation and prospective scoring.",
            ha="center", va="center", fontsize=8.4, color="#475569")
    return save_figure(fig, out_dir / "Fig1_ISC_Final", formats, dpi)


def fig2_primary(y_true: np.ndarray, y_pred: np.ndarray, metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    lo, hi = common_limits(y_true, y_pred)
    resid = y_true - y_pred
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 9.6), constrained_layout=True)

    # Panel 2a: legacy-style density-colored scatter
    ax = axes[0]
    dens = relative_point_density(y_true, y_pred, bins=180)
    sc = ax.scatter(y_true, y_pred, c=dens, cmap=project_cmap("density"), s=9.0,
                    alpha=0.88, edgecolors="#222222", linewidths=0.12, rasterized=True)
    ax.plot([lo, hi], [lo, hi], ls="--", lw=1.05, color="#7A7A7A", label="Identity")
    xx = np.linspace(lo, hi, 200)
    ax.plot(xx, metrics["intercept"] + metrics["slope"] * xx, lw=1.25, color="#111111", label="Linear fit")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    legacy_title(ax, "Predicted vs Reference")
    ax.set_xlabel("Reference interaction-strength label")
    ax.set_ylabel("Predicted interaction-strength score")
    ax.legend(loc="lower right", framealpha=0.92)
    cbar = fig.colorbar(sc, ax=ax, fraction=0.042, pad=0.025)
    cbar.set_label("Relative point density")
    pearson_p = metrics.get("pearson_p", np.nan)
    stat = (
        f"N={int(metrics['n'])}\n"
        f"R²={metrics['r2']:.3f}\n"
        f"r={metrics['pearson_r']:.3f} ({fmt_p(pearson_p)})\n"
        f"ρ={metrics['spearman_rho']:.3f}\n"
        f"slope={metrics['slope']:.3f}; intercept={metrics['intercept']:.3f}\n"
        f"CCC={metrics['ccc']:.3f}"
    )
    stats_box(ax, stat, "upper left", 7.8)
    panel_label(ax, "2a")
    soften_axes(ax)

    # Panel 2b: residuals colored by absolute residual, full evaluation set
    ax = axes[1]
    colors = norm01(np.abs(resid))
    sc2 = ax.scatter(y_pred, resid, c=colors, cmap=project_cmap("absres"), s=10.0,
                     alpha=0.86, edgecolors="#222222", linewidths=0.12, rasterized=True)
    ax.axhline(0, ls="--", color="#777777", lw=1.05)
    yq = np.nanpercentile(resid, [0.15, 99.85])
    yr = max(abs(yq[0]), abs(yq[1]))
    ax.set_ylim(-1.08*yr, 1.08*yr)
    legacy_title(ax, "Residuals vs Predicted")
    ax.set_xlabel("Predicted interaction-strength score")
    ax.set_ylabel("Residual (reference - predicted)")
    cbar2 = fig.colorbar(sc2, ax=ax, fraction=0.042, pad=0.025)
    cbar2.set_label("Absolute residual")
    stat2 = (
        f"N={int(metrics['n'])}\n"
        f"mean={metrics['residual_mean']:.4f}; SD={metrics['residual_sd']:.4f}\n"
        f"ρ(pred,resid)={metrics['residual_pred_spearman']:.3f} ({fmt_p(metrics['residual_pred_spearman_p'])})\n"
        f"JB {fmt_p(metrics['residual_jb_p'])}"
    )
    stats_box(ax, stat2, "upper left", 7.8)
    panel_label(ax, "2b")
    soften_axes(ax)
    return save_figure(fig, out_dir / "Fig2_ISC_Final", formats, dpi)


def fig3_residual_agreement(y_true: np.ndarray, y_pred: np.ndarray, metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    resid = y_true - y_pred
    avg = (y_true + y_pred) / 2
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 9.6), constrained_layout=True)

    ax = axes[0]
    nplot = min(4500, len(resid))
    probs = np.linspace(0.001, 0.999, nplot)
    q_theory = stats.norm.ppf(probs)
    q_emp = np.quantile(resid, probs)
    sc = ax.scatter(q_theory, q_emp, c=norm01(q_emp), cmap=project_cmap("qq"), s=14,
                    alpha=0.94, edgecolors="none", rasterized=True)
    slope, intercept, r, p, _ = linregress(q_theory, q_emp)
    xx = np.linspace(q_theory.min(), q_theory.max(), 200)
    ax.plot(xx, intercept + slope*xx, color="#111111", lw=1.35)
    legacy_title(ax, "Residual Q-Q Diagnostic")
    ax.set_xlabel("Theoretical quantiles")
    ax.set_ylabel("Ordered residuals")
    cbar = fig.colorbar(sc, ax=ax, fraction=0.042, pad=0.025)
    cbar.set_label("Residual value")
    stats_box(ax, f"Fit (R={r:.3f})\nJB {fmt_p(metrics['residual_jb_p'])}", "upper left", 7.9)
    panel_label(ax, "3a")
    soften_axes(ax)

    ax = axes[1]
    colors = norm01(np.abs(resid))
    sc2 = ax.scatter(avg, resid, c=colors, cmap=project_cmap("absres"), s=10.0,
                     alpha=0.84, edgecolors="#222222", linewidths=0.10, rasterized=True)
    ax.axhline(metrics["residual_mean"], ls="--", lw=1.05, color="#111111", label=f"Mean diff={metrics['residual_mean']:.3f}")
    ax.axhline(metrics["loa_low"], ls="--", lw=1.0, color="#777777", label=f"LoA={metrics['loa_low']:.3f}")
    ax.axhline(metrics["loa_high"], ls="--", lw=1.0, color="#777777", label=f"LoA={metrics['loa_high']:.3f}")
    yq = np.nanpercentile(resid, [0.15, 99.85])
    yr = max(abs(yq[0]), abs(yq[1]))
    ax.set_ylim(-1.08*yr, 1.08*yr)
    legacy_title(ax, "Agreement Analysis")
    ax.set_xlabel("Average of reference and predicted scores")
    ax.set_ylabel("Residual (reference - predicted)")
    cbar2 = fig.colorbar(sc2, ax=ax, fraction=0.042, pad=0.025)
    cbar2.set_label("Absolute difference")
    stat = (
        f"Mean diff={metrics['residual_mean']:.4f}; LoA [{metrics['loa_low']:.4f}, {metrics['loa_high']:.4f}]\n"
        f"Outside LoA={100*metrics['outside_loa_fraction']:.2f}%   slope={metrics['ba_slope']:.3f}\n"
        f"r(avg,diff)={metrics['ba_corr']:.3f} ({fmt_p(metrics['ba_corr_p'])})"
    )
    stats_box(ax, stat, "upper left", 6.9)
    ax.legend(loc="upper right", fontsize=7.5, framealpha=0.86)
    panel_label(ax, "3b")
    soften_axes(ax)
    return save_figure(fig, out_dir / "Fig3_ISC_Final", formats, dpi)


def fig4_calibration_error(y_true: np.ndarray, y_pred: np.ndarray, metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 9.6), constrained_layout=True)

    ax = axes[0]
    bins_df = metrics["calibration_bins_df"].copy()
    ax.plot([0, 1], [0, 1], ls="--", color="#7A7A7A", lw=1.10, label="Ideal")
    if len(bins_df):
        sizes = 70 + 260 * (bins_df["n"].to_numpy() / bins_df["n"].max())
        sc = ax.scatter(bins_df["pred_mean"], bins_df["ref_mean"], s=sizes, c=bins_df["ref_mean"],
                        cmap=project_cmap("cal"), edgecolor="#111111", linewidth=0.65, zorder=4)
        ax.errorbar(bins_df["pred_mean"], bins_df["ref_mean"], yerr=bins_df["se_ref"], fmt="none",
                    ecolor="#334155", elinewidth=0.8, capsize=2.4, zorder=3)
        cbar = fig.colorbar(sc, ax=ax, fraction=0.042, pad=0.025)
        cbar.set_label("Reference score (bin mean)")
    ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
    legacy_title(ax, "Reliability Diagram")
    ax.set_xlabel("Predicted score (bin mean)")
    ax.set_ylabel("Reference score (bin mean)")
    # legacy-style proxy legend for bin size
    handles = [Line2D([0],[0], marker='o', color='w', markerfacecolor='#BDBDBD', markeredgecolor='#555555', markersize=s, label=lab)
               for s, lab in [(5, 'Low n'), (8, 'Med n'), (11, 'High n')]]
    handles.insert(0, Line2D([0], [0], ls='--', color='#7A7A7A', label='Ideal'))
    ax.legend(handles=handles, title="Bin size", loc="lower right", framealpha=0.88)
    stats_box(ax, f"N bins={len(bins_df)}  ECE={metrics['ece']:.4f}; MCE={metrics['mce']:.4f}", "upper left", 7.6)
    panel_label(ax, "4a")
    soften_axes(ax)

    ax = axes[1]
    abs_resid = np.abs(y_true - y_pred)
    bins = np.linspace(0, 1, 11)
    labels = [f"[{bins[i]:.1f},{bins[i+1]:.1f})" for i in range(len(bins)-1)]
    cats = pd.cut(pd.Series(y_true), bins=bins, labels=labels, include_lowest=True, right=False)
    data = [abs_resid[np.asarray(cats == lab)] for lab in labels]
    # omit empty arrays from boxplot positions but preserve full tick positions
    plot_data = [d for d in data if len(d)]
    pos = [i+1 for i,d in enumerate(data) if len(d)]
    bp = ax.boxplot(plot_data, positions=pos, patch_artist=True, widths=0.55, showfliers=False,
                    medianprops=dict(color="#111111", lw=1.15))
    medians = np.array([np.median(d) if len(d) else np.nan for d in data])
    cmap = project_cmap("absres")
    vals = norm01(np.nan_to_num(medians, nan=np.nanmedian(medians)))
    j=0
    for i, d in enumerate(data):
        if not len(d):
            continue
        patch = bp["boxes"][j]
        patch.set_facecolor(cmap(vals[i])); patch.set_alpha(0.90); patch.set_edgecolor("#333333")
        j += 1
    for item in bp["whiskers"] + bp["caps"]:
        item.set_color("#222222"); item.set_linewidth(0.90)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(np.nanmin(medians), np.nanmax(medians)))
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.042, pad=0.025)
    cbar.set_label("Median |error|")
    ax.set_xticks(range(1, 11)); ax.set_xticklabels(labels, rotation=45, ha="right")
    legacy_title(ax, "Absolute Prediction Error by Interaction-Strength Bins")
    ax.set_xlabel("Interaction-strength bin")
    ax.set_ylabel("Absolute error")
    panel_label(ax, "4b")
    soften_axes(ax)
    return save_figure(fig, out_dir / "Fig4_ISC_Final", formats, dpi)


def fig5_training_residuals(y_true: np.ndarray, y_pred: np.ndarray, history: Dict[str, Any], metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    resid = y_true - y_pred
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 9.6), constrained_layout=True)

    ax = axes[0]
    bins = 78
    counts, edges, patches = ax.hist(resid, bins=bins, edgecolor="white", linewidth=0.22, alpha=0.98)
    centers = 0.5*(edges[:-1] + edges[1:])
    cmap = project_cmap("hist")
    vals = norm01(counts)
    for val, patch in zip(vals, patches):
        patch.set_facecolor(cmap(val))
    ax.axvline(metrics["residual_mean"], color="#111111", lw=1.15)
    legacy_title(ax, "Distribution of Residuals")
    ax.set_xlabel("Residual")
    ax.set_ylabel("Frequency (count)")
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(np.nanmin(counts), np.nanmax(counts)))
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.042, pad=0.025)
    cbar.set_label("Bin count")
    stats_box(ax, f"Skew={metrics['residual_skew']:.3f}; Kurt={metrics['residual_excess_kurtosis']:.3f}\nJB {fmt_p(metrics['residual_jb_p'])}", "upper right", 7.8)
    panel_label(ax, "5a")
    soften_axes(ax)

    ax = axes[1]
    train = history.get("loss", []) or history.get("train_loss", [])
    val = history.get("val_loss", []) or history.get("validation_loss", [])
    if len(train) and len(val):
        epochs = np.arange(1, min(len(train), len(val)) + 1)
        train = np.asarray(train[:len(epochs)], float)
        val = np.asarray(val[:len(epochs)], float)
        best_idx = int(np.nanargmin(val))
        cmap = project_cmap("absres")
        lc1 = colored_line(ax, epochs, train, epochs, cmap, lw=2.0, alpha=0.95, zorder=3)
        ax.plot(epochs, val, color="#5B21B6", lw=1.9, ls="--", alpha=0.95, label="Validation")
        ax.plot([], [], color="#111111", lw=1.9, label="Training")
        ax.scatter([epochs[best_idx]], [val[best_idx]], s=46, color="#B91C1C", zorder=5)
        ax.set_yscale("log")
        ax.set_xlabel("Epoch")
        ax.set_ylabel("Loss (log)")
        cbar = fig.colorbar(lc1, ax=ax, fraction=0.042, pad=0.025)
        cbar.set_label("Epoch (training)")
        stats_box(ax, f"Train end={train[-1]:.4f} | Val best={val[best_idx]:.4f} (ep {epochs[best_idx]})\nSolid: train | Dashed: val", "upper left", 7.2)
    else:
        ax.text(0.5, 0.5, "Training history not available", transform=ax.transAxes, ha="center", va="center", fontsize=10)
    legacy_title(ax, "Training Dynamics")
    panel_label(ax, "5b")
    soften_axes(ax)
    return save_figure(fig, out_dir / "Fig5_ISC_Final", formats, dpi)

# Supplementary figures
def figS1_distribution_alignment(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    fig, ax1 = plt.subplots(figsize=(8.4, 5.5), constrained_layout=True)
    lo, hi = min(y_true.min(), y_pred.min()), max(y_true.max(), y_pred.max())
    grid = np.linspace(lo, hi, 700)
    # heat background by ECDF absolute difference
    xs = np.linspace(lo, hi, 420)
    ecdf_ref = np.searchsorted(np.sort(y_true), xs, side="right") / len(y_true)
    ecdf_pred = np.searchsorted(np.sort(y_pred), xs, side="right") / len(y_pred)
    delta = np.abs(ecdf_ref - ecdf_pred)
    heat = np.tile(delta, (120, 1))
    im = ax1.imshow(heat, extent=[lo, hi, 0, 1], origin="lower", aspect="auto", cmap=project_cmap("heat"), alpha=0.42, zorder=0)
    for arr, ls, color, label in [(y_true, "-", "#111111", "Reference KDE"), (y_pred, "--", "#F29E83", "Predicted KDE")]:
        try:
            kde = stats.gaussian_kde(arr)
            dens = kde(grid)
            dens = dens / max(dens.max(), 1e-12)
            ax1.plot(grid, dens, ls=ls, color=color, lw=2.0, label=label, zorder=3)
        except Exception:
            pass
    ax2 = ax1.twinx()
    for arr, ls, color, label in [(y_true, "-", "#55A6A0", "Reference ECDF"), (y_pred, "--", "#F29E83", "Predicted ECDF")]:
        xs2 = np.sort(arr); ys2 = np.arange(1, len(xs2)+1) / len(xs2)
        ax2.plot(xs2, ys2, ls=ls, color=color, lw=1.8, alpha=0.95, label=label, zorder=4)
    js = 0.0
    try:
        h1, edges = np.histogram(y_true, bins=80, range=(lo,hi), density=True)
        h2, _ = np.histogram(y_pred, bins=edges, density=True)
        p = h1 / max(h1.sum(), 1e-12); q = h2 / max(h2.sum(), 1e-12); m = 0.5*(p+q)
        js = 0.5*(stats.entropy(p+1e-12, m+1e-12, base=2)+stats.entropy(q+1e-12, m+1e-12, base=2))
    except Exception:
        js = np.nan
    w1 = stats.wasserstein_distance(y_true, y_pred)
    ks_D, ks_p = stats.ks_2samp(y_true, y_pred)
    legacy_title(ax1, "Distribution Alignment (KDE · ECDF |Δ| heat)")
    ax1.set_xlabel("Score value")
    ax1.set_ylabel("Density")
    ax2.set_ylabel("ECDF")
    lines, labels = [], []
    for a in (ax1, ax2):
        L = a.get_legend_handles_labels(); lines += L[0]; labels += L[1]
    ax1.legend(lines, labels, loc="lower right", framealpha=0.88)
    stats_box(ax1, f"JS (base 2) = {js:.3f}\nWasserstein = {w1:.3f}\nKS D = {ks_D:.3f} ({fmt_p(ks_p)})", "upper left", 9.0)
    cb = fig.colorbar(im, ax=[ax1, ax2], fraction=0.042, pad=0.055)
    cb.set_label("ECDF |Δ|")
    soften_axes(ax1); soften_axes(ax2)
    return save_figure(fig, out_dir / "FigS1_Distribution_Alignment", formats, dpi)


def figS2_tolerance_accuracy(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    resid_abs = np.abs(y_true - y_pred)
    max_delta = float(np.nanpercentile(resid_abs, 95))
    deltas = np.linspace(0, max_delta, 240)
    acc = np.array([np.mean(resid_abs <= d) for d in deltas])
    slopes = np.gradient(acc, deltas + 1e-12)
    fig, ax = plt.subplots(figsize=(8.0, 5.4), constrained_layout=True)
    lc = colored_line(ax, deltas, acc, norm01(slopes), project_cmap("slope"), lw=2.8)
    ax.axhline(0, ls=":", color="#777777", lw=1.0)
    key_fracs = [0.05, 0.10, 0.20, 0.50, 1.00]
    stats_lines=[]
    for f in key_fracs:
        d = f * max_delta
        a = float(np.mean(resid_abs <= d))
        ax.axvline(d, ls="--", color="#9ECAE1", lw=0.95, alpha=0.75)
        stats_lines.append(f"Acc@{int(f*100)}%Δmax = {a:.3f}")
    auta = float(np.trapz(acc, deltas) / max(max_delta, 1e-12))
    legacy_title(ax, "Tolerance–Accuracy (gradient by local slope)")
    ax.set_xlabel("Tolerance δ")
    ax.set_ylabel("Accuracy  P(|error| ≤ δ)")

    # v5.2.2 S2 scale lock: make the curve occupy the larger visual area
    # seen in the reference S2 while keeping all statistics unchanged.
    ax.set_xlim(0, max_delta * 1.025)
    ax.set_ylim(-0.045, 0.965)
    ax.margins(x=0.0, y=0.0)

    stats_box(ax, "AUTA = {:.3f}\nδ95 = {:.3f}\n{}".format(auta, max_delta, "\n".join(stats_lines)), "lower right", 8.6)
    cb = fig.colorbar(lc, ax=ax, fraction=0.042, pad=0.025)
    cb.set_label("Local slope dAcc/dδ")
    soften_axes(ax)
    return save_figure(fig, out_dir / "FigS2_Tolerance_Accuracy", formats, dpi)


def figS3_topk_capture(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    n = len(y_true)
    true_top = set(np.argsort(y_true)[-max(1, int(0.10*n)):])
    fracs = np.linspace(0.01, 1.00, 250)
    recall = []
    for frac in fracs:
        k = max(1, int(frac*n))
        pred_top = set(np.argsort(y_pred)[-k:])
        recall.append(len(pred_top & true_top) / max(1, len(true_top)))
    recall = np.asarray(recall)
    fig, ax = plt.subplots(figsize=(8.0, 5.4), constrained_layout=True)
    lc = colored_line(ax, fracs, recall, recall, project_cmap("f1"), lw=3.0)
    ax.plot([0,1], [0,1], ls="--", color="#777777", lw=1.2, label="Diagonal")
    aucc = float(np.trapz(recall, fracs))
    def cap_at(frac):
        k=max(1,int(frac*n)); pred_top=set(np.argsort(y_pred)[-k:]); return len(pred_top & true_top)/max(1,len(true_top))
    stat = f"AUCC = {aucc:.3f}\nP@1% = {cap_at(0.01):.3f}\nP@5% = {cap_at(0.05):.3f}\nP@10% = {cap_at(0.10):.3f}"
    legacy_title(ax, "Top-k Capture (gradient by recall)")
    ax.set_xlabel("Fraction selected by predicted rank")
    ax.set_ylabel("Recall of reference top 10%")
    ax.legend(loc="upper left", framealpha=0.88)
    stats_box(ax, stat, "lower right", 8.7)
    cb = fig.colorbar(lc, ax=ax, fraction=0.042, pad=0.025)
    cb.set_label("Recall")
    soften_axes(ax)
    return save_figure(fig, out_dir / "FigS3_TopK_Capture", formats, dpi)


def figS4_interval_coverage(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    resid_abs = np.abs(y_true - y_pred)
    nominal = np.linspace(0.50, 0.95, 16)
    observed=[]
    for c in nominal:
        half=float(np.quantile(resid_abs, c))
        observed.append(float(np.mean((y_true >= y_pred-half) & (y_true <= y_pred+half))))
    observed=np.asarray(observed)
    diff=np.abs(observed-nominal)
    fig, ax = plt.subplots(figsize=(8.0,5.4), constrained_layout=True)
    sc=ax.scatter(nominal, observed, c=diff, cmap=project_cmap("count"), s=115, edgecolor="white", linewidth=0.7, zorder=4)
    ax.plot([nominal.min(), nominal.max()], [nominal.min(), nominal.max()], ls="--", color="#777777", lw=1.3, label="Ideal")
    legacy_title(ax, "Prediction Interval Coverage (points colored by |observed−nominal|)")
    ax.set_xlabel("Nominal coverage")
    ax.set_ylabel("Observed coverage")
    ax.legend(loc="upper left", framealpha=0.88)
    stats_box(ax, f"Mean abs calibration error = {np.mean(diff):.4g}", "lower right", 8.6)
    cb=fig.colorbar(sc, ax=ax, fraction=0.042, pad=0.025)
    cb.set_label("|Observed − nominal|")
    soften_axes(ax)
    return save_figure(fig, out_dir / "FigS4_Empirical_Interval_Coverage", formats, dpi)


def figS5_heteroscedasticity(y_true: np.ndarray, y_pred: np.ndarray, out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    abs_resid=np.abs(y_true-y_pred)
    bins=pd.qcut(pd.Series(y_pred), q=20, duplicates="drop")
    centers=[]; means=[]; ses=[]; ns=[]
    for cat in bins.cat.categories:
        m=np.asarray(bins==cat); vals=abs_resid[m]
        centers.append(np.mean(y_pred[m])); means.append(np.mean(vals)); ses.append(np.std(vals,ddof=1)/math.sqrt(len(vals))); ns.append(len(vals))
    centers,means,ses,ns=map(np.asarray,(centers,means,ses,ns))
    rho_b,p_b=spearmanr(centers,means) if len(centers)>=3 else (np.nan,np.nan)
    rho_s,p_s=spearmanr(y_pred,abs_resid)
    slope,intercept,_,_,_=linregress(centers,means)
    fig,ax=plt.subplots(figsize=(8.0,5.4), constrained_layout=True)
    sc=ax.scatter(centers,means,c=ns,cmap=project_cmap("count"),s=110,edgecolor="white",linewidth=0.7,zorder=4)
    ax.errorbar(centers,means,yerr=ses,fmt="none",ecolor="#222222",elinewidth=1.0,capsize=3,zorder=3)
    xx=np.linspace(centers.min(),centers.max(),100)
    ax.plot(xx,intercept+slope*xx,ls="--",lw=1.3,color="#555555")
    legacy_title(ax,"Heteroscedasticity by Predicted Quantiles (colored by bin n)")
    ax.set_xlabel("Predicted value (quantile centers)")
    ax.set_ylabel("Mean ± SE |residual|")
    stat=f"Bin Spearman ρ = {rho_b:.3f} ({fmt_p(p_b)})\nSample Spearman ρ = {rho_s:.3f} ({fmt_p(p_s)})\nRobust slope (bin-mean fit) ≈ {slope:.4f}"
    stats_box(ax,stat,"upper left",8.4)
    cb=fig.colorbar(sc,ax=ax,fraction=0.042,pad=0.025); cb.set_label("Bin count")
    soften_axes(ax)
    return save_figure(fig,out_dir/"FigS5_Heteroscedasticity_Profile",formats,dpi)


def figS6_roc(y_true: np.ndarray, y_pred: np.ndarray, metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    thr=metrics["high_interaction_reference_threshold"]
    y_bin=(y_true>=thr).astype(int)
    fpr,tpr,thr_arr=roc_curve(y_bin,y_pred)
    auc_val=metrics["high_interaction_roc_auc"]
    youden=tpr-fpr
    best=int(np.nanargmax(youden))
    fig,ax=plt.subplots(figsize=(8.0,5.4), constrained_layout=True)
    cvals=norm01(thr_arr[:-1] if len(thr_arr)>1 else np.array([0,1]))
    lc=colored_line(ax,fpr,tpr,norm01(np.arange(len(fpr))),project_cmap("heat"),lw=3.0)
    ax.plot([0,1],[0,1],ls="--",color="#777777",lw=1.25,label="Diagonal")
    ax.scatter([fpr[best]],[tpr[best]],s=95,facecolor="white",edgecolor="#111111",linewidth=1.6,zorder=5)
    ax.annotate("Youden-optimal", xy=(fpr[best],tpr[best]), xytext=(fpr[best]+0.05,max(0,tpr[best]-0.10)), arrowprops=dict(arrowstyle="-",lw=1.2,color="#111111"), fontsize=10)
    legacy_title(ax,"ROC Curve (colored by score threshold)")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    pos=int(y_bin.sum()); neg=int(len(y_bin)-pos)
    stat=f"AUC = {auc_val:.3f}\nYouden J = {youden[best]:.2f}\nBest thr = {thr_arr[best]:.3f}\nPos={pos}, Neg={neg}\nRule: reference top 10%"
    stats_box(ax,stat,"lower left",8.3)
    ax.legend(loc="upper left",framealpha=0.88)
    cb=fig.colorbar(lc,ax=ax,fraction=0.042,pad=0.025); cb.set_label("Score threshold index")
    soften_axes(ax)
    return save_figure(fig,out_dir/"FigS6_ROC_Curve",formats,dpi)


def figS7_pr(y_true: np.ndarray, y_pred: np.ndarray, metrics: Dict[str, Any], out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    thr=metrics["high_interaction_reference_threshold"]
    y_bin=(y_true>=thr).astype(int)
    precision,recall,thr_arr=precision_recall_curve(y_bin,y_pred)
    ap=metrics["high_interaction_average_precision"]
    f1=2*precision*recall/np.maximum(precision+recall,1e-12)
    best=int(np.nanargmax(f1))
    fig,ax=plt.subplots(figsize=(8.0,5.4), constrained_layout=True)
    lc=colored_line(ax,recall,precision,norm01(f1),project_cmap("f1"),lw=3.0)
    ax.scatter([recall[best]],[precision[best]],s=95,facecolor="white",edgecolor="#111111",linewidth=1.6,zorder=5)
    ax.annotate("Best F1",xy=(recall[best],precision[best]),xytext=(min(0.95,recall[best]+0.07),min(0.95,precision[best]+0.10)),arrowprops=dict(arrowstyle="-",lw=1.2,color="#111111"),fontsize=10)
    legacy_title(ax,"Precision–Recall Curve (colored by F1)")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_xlim(0,1); ax.set_ylim(0,1.02)
    pos=int(y_bin.sum()); neg=int(len(y_bin)-pos)
    best_thr=float(thr_arr[min(best,len(thr_arr)-1)]) if len(thr_arr) else np.nan
    stat=f"AP = {ap:.3f}\nBest F1 = {f1[best]:.3f}\nBest thr = {best_thr:.3f}\nPos={pos}, Neg={neg}\nRule: reference top 10%"
    stats_box(ax,stat,"upper left",8.3)
    cb=fig.colorbar(lc,ax=ax,fraction=0.042,pad=0.025); cb.set_label("F1 score")
    soften_axes(ax)
    return save_figure(fig,out_dir/"FigS7_PR_Curve",formats,dpi)


def graphical_abstract(out_dir: Path, formats: Iterable[str], dpi: int) -> List[str]:
    fig, ax = plt.subplots(figsize=(10.6, 3.2), constrained_layout=True)
    ax.set_axis_off(); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.text(0.5, 0.88, "Sequence-to-interaction-strength scoring for miRNA-target prioritization",
            ha="center", va="center", fontsize=13.2, fontweight="bold", color="#073B4C")
    steps = ["Inputs", "QC/tensorization", "Neural model", "Agreement/calibration audit", "Ranked candidates"]
    desc = ["miRNA, target,\noptional competitor", "Fixed-shape tensors\nand grouped split", "Seed-controlled\nregression model", "Held-out agreement\nand calibration", "Prioritized pairs for\ndownstream validation"]
    colors = ["#DDF8E8", "#DCEEFF", "#EDE9FE", "#FFF1D6", "#E7F0FF"]
    xs = np.linspace(0.105, 0.895, len(steps))
    for i, (x, title, body, c) in enumerate(zip(xs, steps, desc, colors)):
        box = FancyBboxPatch((x-0.078, 0.38), 0.156, 0.25, boxstyle="round,pad=0.014,rounding_size=0.018",
                             facecolor=c, edgecolor="#164E63", linewidth=1.25)
        ax.add_patch(box)
        ax.text(x, 0.535, title, ha="center", va="center", fontsize=8.7, fontweight="bold", color="#0F172A")
        ax.text(x, 0.455, body, ha="center", va="center", fontsize=7.2, color="#334155", linespacing=1.15)
        if i < len(xs) - 1:
            ax.add_patch(FancyArrowPatch((x+0.084, 0.505), (xs[i+1]-0.084, 0.505), arrowstyle="-|>", mutation_scale=12, lw=1.3, color="#155E75"))
    ax.text(0.5, 0.19, "The output is an evidence-derived empirical interaction-strength score, not a direct biochemical binding constant.",
            ha="center", va="center", fontsize=8.2, color="#475569")
    return save_figure(fig, out_dir / "Graphical_Abstract_ISC_Final", formats, dpi)

# -----------------------------------------------------------------------------
# QC and manifest
# -----------------------------------------------------------------------------
def visible_text_qc(files: List[str], out_dir: Path) -> Path:
    rows = []
    for f in files:
        p = Path(f)
        text = ""
        # SVG text is the most reliable source for visible vector text.
        # PDFs may contain binary/font substrings that create false positives.
        if p.suffix.lower() in {".svg"}:
            try:
                text = p.read_text(errors="ignore")
            except Exception:
                text = ""
        hits = [term for term in BANNED_VISIBLE_TERMS if term.lower() in text.lower()]
        rows.append({"file": str(p), "text_checked": bool(text), "problem_terms_found": "; ".join(hits) if hits else "none"})
    out = out_dir / "figure_visible_text_qc.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    return out


def write_manifest(out_dir: Path, saved_files: List[str], metrics: Dict[str, Any], config_path: Path, pred_source: Optional[Path], data_dir: Optional[Path], model_path: Optional[Path]) -> Path:
    manifest = {
        "created_at": dt.datetime.now().isoformat(timespec="seconds"),
        "script": Path(__file__).name,
        "config_path": str(config_path),
        "prediction_source": str(pred_source) if pred_source else None,
        "data_dir": str(data_dir) if data_dir else None,
        "model_path": str(model_path) if model_path else None,
        "n_evaluation": int(metrics.get("n", 0)),
        "key_metrics": {k: metrics.get(k) for k in ["r2", "pearson_r", "spearman_rho", "ccc", "ece", "mce", "high_interaction_roc_auc", "high_interaction_average_precision", "high_interaction_precision", "high_interaction_sensitivity", "high_interaction_specificity"]},
        "figure_files": [str(Path(f)) for f in saved_files],
        "terminology": "interaction-strength score / reference interaction-strength label",
        "mae_rmse_in_figures": False,
    }
    out = out_dir / "manifest.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return out


def write_readme(out_dir: Path) -> Path:
    out = out_dir / "README_isc_final_v5_2_2_outputs.txt"
    out.write_text(
        "ISC final Stage-5 outputs (v5.2 style-lock)\n"
        "=================================\n\n"
        "This folder contains style-locked regenerated main and supplementary figures, prediction-level outputs, "
        "metrics tables, calibration bins, bootstrap rows, visible-text QC, and a manifest.\n\n"
        "Visible figure text uses interaction-strength terminology. MAE/RMSE are retained only in CSV outputs, "
        "not in figure annotations. p-values are formatted with fmt_p() and never shown as p=0.\n",
        encoding="utf-8"
    )
    return out

# -----------------------------------------------------------------------------
# Run orchestration
# -----------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Premium ISC/Springer Stage-5 evaluation and figure generation (v5.2 style-lock).")
    ap.add_argument("--project-root", default=None, help="Project root. Optional; auto-detected by default.")
    ap.add_argument("--config", default=None, help="Optional config.json path.")
    ap.add_argument("--pred-csv", default=None, help="Optional prediction-level CSV. If omitted, the latest one in evaluation folders is used; otherwise the model is evaluated.")
    ap.add_argument("--out-dir", default=None, help="Optional output directory. Default: experiments/<exp>/evaluation/figures_isc_final_v5_2_2")
    ap.add_argument("--inverse-transform", default=None, help="Override target inverse transform. Default read from config, else square.")
    ap.add_argument("--formats", default="pdf,svg,png,jpg", help="Comma-separated export formats.")
    ap.add_argument("--dpi", type=int, default=600, help="Raster export DPI.")
    ap.add_argument("--bootstrap", type=int, default=300, help="Bootstrap rows for metrics_bootstrap_ci.csv.")
    ap.add_argument("--skip-fig1", action="store_true", help="Skip optional regenerated workflow Fig. 1.")
    ap.add_argument("--skip-graphical-abstract", action="store_true", help="Skip optional graphical abstract.")
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    set_premium_style(args.dpi)
    root = infer_project_root(args.project_root)
    config_path = find_config(root, args.config)
    cfg = load_json(config_path)
    exp_dir, eval_dir, model_dir = resolve_experiment_dirs(root, cfg)
    out_dir = ensure_dir(Path(args.out_dir).expanduser().resolve() if args.out_dir else eval_dir / DEFAULT_OUTPUT_SUBDIR)
    formats = [x.strip().lower().strip(".") for x in args.formats.split(",") if x.strip()]
    inverse_mode = args.inverse_transform or cfg.get("evaluation_parameters", {}).get("target_inverse_transform", "square")

    print(f"[INFO] Script: {Path(__file__).resolve()}")
    print(f"[INFO] Project root: {root}")
    print(f"[INFO] Config: {config_path}")
    print(f"[INFO] Output directory: {out_dir}")
    print(f"[INFO] Target inverse transform: {inverse_mode}")

    pred_source = find_existing_predictions(eval_dir, args.pred_csv)
    data_dir: Optional[Path] = None
    model_path: Optional[Path] = None
    if pred_source:
        print(f"[INFO] Loading existing prediction-level file: {pred_source}")
        y_true, y_pred, _ = load_prediction_csv(pred_source)
        history = find_history(root, cfg, eval_dir)
    else:
        print("[INFO] No prediction-level CSV found. Generating predictions from model/test tensors.")
        y_true, y_pred, history, data_dir, model_path = load_model_predictions(root, cfg, config_path, inverse_mode)

    metrics = compute_metrics(y_true, y_pred)

    # Exports first, figures second.
    pred_csv = export_prediction_level_data(y_true, y_pred, out_dir)
    export_metrics(metrics, out_dir, y_true, y_pred, bootstrap_n=args.bootstrap, seed=RNG_SEED)

    saved_files: List[str] = []
    if not args.skip_fig1:
        saved_files += draw_workflow_figure(out_dir, formats, args.dpi)
    saved_files += fig2_primary(y_true, y_pred, metrics, out_dir, formats, args.dpi)
    saved_files += fig3_residual_agreement(y_true, y_pred, metrics, out_dir, formats, args.dpi)
    saved_files += fig4_calibration_error(y_true, y_pred, metrics, out_dir, formats, args.dpi)
    saved_files += fig5_training_residuals(y_true, y_pred, history, metrics, out_dir, formats, args.dpi)
    saved_files += figS1_distribution_alignment(y_true, y_pred, out_dir, formats, args.dpi)
    saved_files += figS2_tolerance_accuracy(y_true, y_pred, out_dir, formats, args.dpi)
    saved_files += figS3_topk_capture(y_true, y_pred, out_dir, formats, args.dpi)
    saved_files += figS4_interval_coverage(y_true, y_pred, out_dir, formats, args.dpi)
    saved_files += figS5_heteroscedasticity(y_true, y_pred, out_dir, formats, args.dpi)
    saved_files += figS6_roc(y_true, y_pred, metrics, out_dir, formats, args.dpi)
    saved_files += figS7_pr(y_true, y_pred, metrics, out_dir, formats, args.dpi)
    if not args.skip_graphical_abstract:
        saved_files += graphical_abstract(out_dir, formats, args.dpi)

    qc_csv = visible_text_qc(saved_files, out_dir)
    manifest_path = write_manifest(out_dir, saved_files, metrics, config_path, pred_source, data_dir, model_path)
    readme_path = write_readme(out_dir)

    print("\n[SUCCESS] Style-locked v5.2 ISC figures and evaluation files generated.")
    print(f"[INFO] Output directory: {out_dir}")
    print(f"[INFO] Prediction-level CSV: {pred_csv}")
    print(f"[INFO] Manifest: {manifest_path}")
    print(f"[INFO] Visible-text QC: {qc_csv}")
    print(f"[INFO] README: {readme_path}")
    print("[INFO] Key metrics:")
    for k in ["n", "r2", "pearson_r", "spearman_rho", "ccc", "ece", "mce", "high_interaction_roc_auc", "high_interaction_average_precision"]:
        print(f"       {k}: {metrics.get(k)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\n[ERROR] s5_evaluate_isc_final_v5_2_2_s2_scale_patch.py failed.")
        print(str(exc))
        traceback.print_exc()
        sys.exit(1)
