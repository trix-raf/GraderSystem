"""
Katalog 20 metode penyesuaian nilai objektif (non-bonus) untuk kolom leaf [0, 100].
"""

from __future__ import annotations

from statistics import NormalDist
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ADJUSTMENT_SPECS: Dict[str, dict] = {
    "delta":            {"label": "Additive Shift (Delta)",       "params": ["delta"]},
    "multiply":         {"label": "Multiply (Factor)",            "params": ["factor"]},
    "max_scale":        {"label": "Linear Max Scale",             "params": ["target_max", "divisor"]},
    "headroom":         {"label": "Proportional Headroom",        "params": ["alpha"]},
    "min_max":          {"label": "Min-Max Rescale",              "params": ["target_min", "target_max"]},
    "winsor_minmax":    {"label": "Winsorized Percentile Scale",  "params": ["p_low", "p_high", "target_min", "target_max"]},
    "affine_2pt":       {"label": "2-Point Affine Calibration",   "params": ["x1", "y1", "x2", "y2"]},
    "sqrt_curve":       {"label": "Square-Root Curve (10√x)",     "params": []},
    "power_gamma":      {"label": "Power / Gamma Curve",          "params": ["gamma"]},
    "power_anchor":     {"label": "Power Curve (1-Point Anchor)", "params": ["x_anchor", "y_anchor"]},
    "auto_gamma_mean":  {"label": "Auto-Gamma (Target Mean)",     "params": ["target_mean"]},
    "log_curve":        {"label": "Logarithmic Curve",            "params": ["c"]},
    "rational_curve":   {"label": "Rational Concave Curve",       "params": ["beta"]},
    "rational_anchor":  {"label": "Rational Curve (1-Point)",     "params": ["x_anchor", "y_anchor"]},
    "sigmoid_rescaled": {"label": "Rescaled Sigmoid (S-Curve)",   "params": ["k", "x0"]},
    "smoothstep_cubic": {"label": "Cubic Smoothstep (S-Curve)",   "params": []},
    "z_score":          {"label": "Z-Score Standardization",      "params": ["target_mean", "target_std"]},
    "rank_quantile":    {"label": "Linear Rank Quantile",         "params": ["target_min", "target_max"]},
    "normal_quantile":  {"label": "Gaussian Quantile (Probit)",   "params": ["target_mean", "target_std"]},
    "piecewise_linear": {"label": "Piecewise Linear Breakpoints", "params": ["points"]},
}

DEFAULT_METHOD_PARAMS: Dict[str, dict] = {
    "delta":            {"delta": 5.0},
    "multiply":         {"factor": 1.05},
    "max_scale":        {"target_max": 100.0, "divisor": 95.0},
    "headroom":         {"alpha": 0.25},
    "min_max":          {"target_min": 40.0, "target_max": 100.0},
    "winsor_minmax":    {"p_low": 5.0, "p_high": 95.0, "target_min": 40.0, "target_max": 100.0},
    "affine_2pt":       {"x1": 40.0, "y1": 55.0, "x2": 90.0, "y2": 95.0},
    "sqrt_curve":       {},
    "power_gamma":      {"gamma": 0.7},
    "power_anchor":     {"x_anchor": 60.0, "y_anchor": 75.0},
    "auto_gamma_mean":  {"target_mean": 78.0},
    "log_curve":        {"c": 5.0},
    "rational_curve":   {"beta": 1.0},
    "rational_anchor":  {"x_anchor": 60.0, "y_anchor": 75.0},
    "sigmoid_rescaled": {"k": 0.06, "x0": 50.0},
    "smoothstep_cubic": {},
    "z_score":          {"target_mean": 75.0, "target_std": 12.0},
    "rank_quantile":    {"target_min": 50.0, "target_max": 100.0},
    "normal_quantile":  {"target_mean": 75.0, "target_std": 12.0},
    "piecewise_linear": {"points": [(0.0, 0.0), (50.0, 65.0), (80.0, 88.0), (100.0, 100.0)]},
}


def transform_leaf_series(
    series: pd.Series,
    method: str,
    params: Optional[dict] = None,
    boundary: str = "clamp",
) -> Tuple[pd.Series, dict]:
    """
    Menerapkan satu fungsi objektif deterministik ke seluruh baris kolom leaf.
    Tidak ada baris bonus, overflow, atau pengecualian individual.
    """
    params = params or {}
    x = series.fillna(0.0).clip(0.0, 100.0).astype(float).to_numpy()
    meta: dict = {"method": method, "params": dict(params), "solved": {}}

    if method == "delta":
        y = x + float(params["delta"])

    elif method == "multiply":
        k = float(params["factor"])
        if k < 0:
            raise ValueError("factor harus >= 0")
        y = x * k

    elif method == "max_scale":
        target = float(params.get("target_max", 100.0))
        divisor = float(params.get("divisor", x.max()))
        if divisor <= 0:
            raise ValueError("Pembagi (divisor / max kelas) harus > 0")
        meta["solved"]["divisor"] = divisor
        y = x * (target / divisor)

    elif method == "headroom":
        alpha = float(params["alpha"])
        if not (0.0 <= alpha <= 1.0):
            raise ValueError("alpha harus di [0, 1]")
        y = x + alpha * (100.0 - x)

    elif method == "min_max":
        a = float(params.get("target_min", 0.0))
        b = float(params.get("target_max", 100.0))
        xmin = float(params.get("src_min", x.min()))
        xmax = float(params.get("src_max", x.max()))
        if xmax <= xmin:
            raise ValueError("src_max harus > src_min")
        meta["solved"].update({"src_min": xmin, "src_max": xmax})
        y = a + (x - xmin) / (xmax - xmin) * (b - a)

    elif method == "winsor_minmax":
        p_low = float(params.get("p_low", 5.0))
        p_high = float(params.get("p_high", 95.0))
        a = float(params.get("target_min", 0.0))
        b = float(params.get("target_max", 100.0))
        if not (0.0 <= p_low < p_high <= 100.0):
            raise ValueError("Harus 0 <= p_low < p_high <= 100")
        ql, qh = np.percentile(x, [p_low, p_high])
        if qh <= ql:
            raise ValueError("Nilai persentil atas harus > persentil bawah")
        meta["solved"].update({"q_low": float(ql), "q_high": float(qh)})
        y = a + (x - ql) / (qh - ql) * (b - a)

    elif method == "affine_2pt":
        x1, y1 = float(params["x1"]), float(params["y1"])
        x2, y2 = float(params["x2"]), float(params["y2"])
        if x2 == x1:
            raise ValueError("x2 tidak boleh sama dengan x1")
        y = y1 + (y2 - y1) / (x2 - x1) * (x - x1)

    elif method == "sqrt_curve":
        y = 10.0 * np.sqrt(x)

    elif method == "power_gamma":
        gamma = float(params["gamma"])
        if gamma <= 0:
            raise ValueError("gamma harus > 0")
        y = 100.0 * np.power(x / 100.0, gamma)

    elif method == "power_anchor":
        xa, ya = float(params["x_anchor"]), float(params["y_anchor"])
        if not (0.0 < xa < 100.0 and 0.0 < ya < 100.0):
            raise ValueError("x_anchor dan y_anchor harus di (0, 100)")
        gamma = float(np.log(ya / 100.0) / np.log(xa / 100.0))
        meta["solved"]["gamma"] = round(gamma, 6)
        y = 100.0 * np.power(x / 100.0, gamma)

    elif method == "auto_gamma_mean":
        target_mean = float(params["target_mean"])
        n = len(x)
        if n == 0 or np.sum((x > 0.0) & (x < 100.0)) == 0:
            raise ValueError("Perlu minimal satu skor di dalam interval (0, 100)")
        m_min = float(np.sum(x == 100.0)) * 100.0 / n
        m_max = float(np.sum(x > 0.0)) * 100.0 / n
        if not (m_min < target_mean < m_max):
            raise ValueError(f"target_mean harus di ({m_min:.2f}, {m_max:.2f})")
        lo, hi = 1e-4, 100.0
        while np.mean(100.0 * np.power(x / 100.0, lo)) < target_mean:
            lo *= 0.1
        while np.mean(100.0 * np.power(x / 100.0, hi)) > target_mean:
            hi *= 2.0
        for _ in range(100):
            mid = 0.5 * (lo + hi)
            m = float(np.mean(100.0 * np.power(x / 100.0, mid)))
            if abs(m - target_mean) < 1e-7:
                break
            if m > target_mean:
                lo = mid
            else:
                hi = mid
        gamma = 0.5 * (lo + hi)
        meta["solved"]["gamma"] = round(gamma, 6)
        y = 100.0 * np.power(x / 100.0, gamma)

    elif method == "log_curve":
        c = float(params["c"])
        if c <= 0:
            raise ValueError("c harus > 0")
        y = 100.0 * np.log1p(c * (x / 100.0)) / np.log1p(c)

    elif method == "rational_curve":
        beta = float(params["beta"])
        if beta <= 0:
            raise ValueError("beta harus > 0")
        y = 100.0 * ((1.0 + beta) * x) / (x + beta * 100.0)

    elif method == "rational_anchor":
        xa, ya = float(params["x_anchor"]), float(params["y_anchor"])
        if not (0.0 < xa < 100.0 and 0.0 < ya < 100.0 and ya > xa):
            raise ValueError("Untuk kurva rasional cekung, 0 < x_anchor < y_anchor < 100")
        u, v = xa / 100.0, ya / 100.0
        beta = u * (1.0 - v) / (v - u)
        meta["solved"]["beta"] = round(beta, 6)
        y = 100.0 * ((1.0 + beta) * x) / (x + beta * 100.0)

    elif method == "sigmoid_rescaled":
        k = float(params["k"])
        x0 = float(params["x0"])
        if k <= 0:
            raise ValueError("k harus > 0")
        sig = lambda z: 1.0 / (1.0 + np.exp(-np.clip(z, -500.0, 500.0)))
        s0, s1 = sig(k * (0.0 - x0)), sig(k * (100.0 - x0))
        y = 100.0 * (sig(k * (x - x0)) - s0) / (s1 - s0)

    elif method == "smoothstep_cubic":
        t = x / 100.0
        y = 100.0 * (3.0 * t**2 - 2.0 * t**3)

    elif method == "z_score":
        t_mean = float(params["target_mean"])
        t_std = float(params["target_std"])
        if t_std <= 0:
            raise ValueError("target_std harus > 0")
        mu, sd = float(x.mean()), float(x.std(ddof=0))
        if sd == 0.0:
            raise ValueError("Standar deviasi data = 0")
        meta["solved"].update({"src_mean": round(mu, 4), "src_std": round(sd, 4)})
        y = t_mean + t_std * ((x - mu) / sd)

    elif method == "rank_quantile":
        a = float(params.get("target_min", 0.0))
        b = float(params.get("target_max", 100.0))
        if len(x) <= 1:
            raise ValueError("Minimal 2 baris data")
        ranks = pd.Series(x).rank(method="average").to_numpy()
        y = a + (ranks - 1.0) / (len(x) - 1.0) * (b - a)

    elif method == "normal_quantile":
        t_mean = float(params["target_mean"])
        t_std = float(params["target_std"])
        if t_std <= 0 or len(x) <= 1:
            raise ValueError("target_std > 0 dan minimal 2 baris")
        nd = NormalDist(0.0, 1.0)
        ranks = pd.Series(x).rank(method="average").to_numpy()
        p = (ranks - 0.5) / len(x)  # Hazen plotting position (tie-safe)
        z = np.array([nd.inv_cdf(float(pi)) for pi in p])
        y = t_mean + t_std * z

    elif method == "piecewise_linear":
        pts = sorted([(float(bx), float(by)) for bx, by in params["points"]], key=lambda p: p[0])
        xp, yp = [p[0] for p in pts], [p[1] for p in pts]
        if len(set(xp)) != len(xp) or xp[0] > 0.0 or xp[-1] < 100.0:
            raise ValueError("Breakpoint x harus unik dan mencakup [0, 100]")
        y = np.interp(x, xp, yp)

    else:
        raise ValueError(f"Metode tidak dikenal: {method}")

    oob_low = int(np.sum(y < 0.0))
    oob_high = int(np.sum(y > 100.0))
    if boundary == "strict" and (oob_low > 0 or oob_high > 0):
        raise ValueError(f"Strict mode ditolak: {oob_low} baris < 0, {oob_high} baris > 100")

    y_clipped = np.round(np.clip(y, 0.0, 100.0), 2)
    meta.update({
        "boundary": boundary,
        "clipped_low": oob_low,
        "clipped_high": oob_high,
        "row_count": len(x),
        "raw_mean": round(float(x.mean()), 2),
        "new_mean": round(float(y_clipped.mean()), 2),
    })
    return pd.Series(y_clipped, index=series.index), meta


def apply_group_adjustment(
    df_leaf: pd.DataFrame,
    target_leaf_cols: List[str],
    method: str,
    params: Optional[dict] = None,
    boundary: str = "clamp",
) -> Tuple[pd.DataFrame, dict]:
    """
    Wrapper fan-out: menerapkan metode yang sama persis ke seluruh kolom leaf
    (mis. ['T1_N1', 'T1_N2']) secara atomik sebelum compute_summary_df() dipanggil.
    """
    df_new = df_leaf.copy()
    audit_log: dict = {"method": method, "boundary": boundary, "columns": {}}

    for col in target_leaf_cols:
        transformed, meta = transform_leaf_series(df_new[col], method, params, boundary)
        raw_vals = df_leaf[col].fillna(0.0).clip(0.0, 100.0).round(2)
        audit_log["columns"][col] = {
            **meta,
            "row_changes": [
                {
                    "row_idx": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                    "before": float(raw_vals.at[idx]),
                    "after": float(transformed.at[idx]),
                    "delta_applied": round(float(transformed.at[idx] - raw_vals.at[idx]), 2),
                }
                for idx in df_leaf.index
            ],
        }
        df_new[col] = transformed

    return df_new, audit_log
