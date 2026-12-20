"""
Visualisasi kurva transformasi nilai [0, 100] dan batas nilai huruf (A, B+, B, C+, C, D+, D, E).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from config import GRADE_SCALE, OUTPUT_DIR, ensure_project_dirs
from core.adjustments import ADJUSTMENT_SPECS, DEFAULT_METHOD_PARAMS, transform_leaf_series

# Warna pita latar untuk setiap rentang grade (dari A sampai E)
GRADE_BANDS = [
    ("A",  80.0, 100.0, "#2ecc71", 0.14),
    ("B+", 75.0,  80.0, "#58d68d", 0.13),
    ("B",  69.0,  75.0, "#82e0aa", 0.12),
    ("C+", 60.0,  69.0, "#f4d03f", 0.13),
    ("C",  55.0,  60.0, "#f5b041", 0.13),
    ("D+", 50.0,  55.0, "#eb984e", 0.13),
    ("D",  44.0,  50.0, "#e67e22", 0.13),
    ("E",   0.0,  44.0, "#e74c3c", 0.11),
]


def draw_grade_bands(ax, dark_mode: bool = False) -> None:
    """Gambar pita horizontal dan garis batas untuk grade A, B+, B, C+, C, D+, D, E."""
    line_col = "#cfd8dc" if dark_mode else "#546e7a"
    text_col = "#eceff1" if dark_mode else "#263238"

    for letter, low, high, color, alpha in GRADE_BANDS:
        ax.axhspan(low, high, color=color, alpha=alpha, zorder=0)
        mid_y = 0.5 * (low + high)
        ax.text(
            101.2,
            mid_y,
            f"{letter} ({low:g}–{high:g})" if letter != "E" else "E (<44)",
            va="center",
            ha="left",
            fontsize=8,
            fontweight="bold",
            color=text_col,
        )

    for threshold, letter in GRADE_SCALE:
        if threshold > 0.0:
            ax.axhline(threshold, color=line_col, linestyle=":", linewidth=0.9, alpha=0.85, zorder=1)
            ax.axvline(threshold, color=line_col, linestyle=":", linewidth=0.6, alpha=0.45, zorder=1)


def plot_single_method_on_figure(
    fig,
    method: str,
    params: Optional[dict] = None,
    raw_series: Optional[pd.Series] = None,
    boundary: str = "clamp",
    dark_mode: bool = True,
) -> None:
    """Render grafik kurva f(x) + batas grade A–E ke objek Matplotlib Figure."""
    fig.clear()
    ax = fig.add_subplot(111)

    bg = "#2b2b2b" if dark_mode else "#ffffff"
    fg = "#eef1f5" if dark_mode else "#1e232a"
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)

    draw_grade_bands(ax, dark_mode=dark_mode)

    xs = np.linspace(0.0, 100.0, 201)
    ax.plot(xs, xs, linestyle="--", linewidth=1.3, color="#90a4ae", label="Identitas (y = x)", zorder=2)

    resolved = dict(params) if params is not None else dict(DEFAULT_METHOD_PARAMS.get(method, {}))
    label = ADJUSTMENT_SPECS.get(method, {}).get("label", method)

    if method in ("z_score", "rank_quantile", "normal_quantile"):
        if raw_series is not None and len(raw_series) >= 2:
            y_pts, _ = transform_leaf_series(raw_series, method, resolved, boundary=boundary)
            order = np.argsort(raw_series.to_numpy(dtype=float))
            x_sorted = raw_series.to_numpy(dtype=float)[order]
            y_sorted = y_pts.to_numpy(dtype=float)[order]
            ax.plot(x_sorted, y_sorted, "-o", linewidth=2.0, markersize=4, color="#38bdf8", label=label, zorder=4)
    else:
        s_grid = pd.Series(xs)
        try:
            y_grid, _ = transform_leaf_series(s_grid, method, resolved, boundary="clamp")
            ax.plot(xs, y_grid.to_numpy(), linewidth=2.2, color="#38bdf8", label=label, zorder=3)
        except Exception as exc:
            ax.text(50, 50, f"Preview tidak tersedia:\n{exc}", ha="center", va="center", color="#ef5350", fontsize=9)

        if raw_series is not None and not raw_series.empty:
            try:
                y_pts, _ = transform_leaf_series(raw_series, method, resolved, boundary="clamp")
                ax.scatter(raw_series.to_numpy(dtype=float), y_pts.to_numpy(), s=26, color="#fbbf24", edgecolors="#111827", linewidths=0.5, zorder=5, label="Data Mahasiswa")
            except Exception:
                pass

    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Skor Awal (x)", color=fg, fontsize=9)
    ax.set_ylabel("Skor Baru f(x)", color=fg, fontsize=9)
    ax.set_title(f"Kurva {label} & Batas Grade", color=fg, fontsize=10, fontweight="bold")
    ax.tick_params(colors=fg, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#555555" if dark_mode else "#cbd5e1")
    ax.legend(loc="upper left", fontsize=8, frameon=True, facecolor=bg, edgecolor="#555555", labelcolor=fg)
    fig.subplots_adjust(left=0.11, right=0.80, top=0.90, bottom=0.14)


def save_curves_and_grades_chart(output_path: Optional[Path] = None) -> Path:
    """
    Buat grafik perbandingan kurva penyesuaian nilai & batas grade A, B+, B, C+, C, D+, D, E.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ensure_project_dirs()
    out = Path(output_path) if output_path else (OUTPUT_DIR / "kurva_penyesuaian_dan_batas_grade.png")

    xs = np.linspace(0.0, 100.0, 401)
    s_grid = pd.Series(xs)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.8), dpi=150, sharey=True)
    fig.patch.set_facecolor("#ffffff")

    # Panel 1: Kurva Monoton Cekung (Naikkan Nilai Tanpa Overflow)
    draw_grade_bands(ax1, dark_mode=False)
    ax1.plot(xs, xs, "--", color="#64748b", linewidth=1.4, label="Identitas (y = x)")
    panel1_curves = [
        ("delta (+10, clamp)", "delta", {"delta": 10.0}, "#ef4444", "-."),
        ("headroom (α=0.25)", "headroom", {"alpha": 0.25}, "#f97316", "-"),
        ("sqrt_curve (10√x)", "sqrt_curve", {}, "#8b5cf6", "-"),
        ("power_gamma (γ=0.7)", "power_gamma", {"gamma": 0.7}, "#2563eb", "-"),
        ("log_curve (c=5)", "log_curve", {"c": 5.0}, "#0d9488", "-"),
        ("rational_curve (β=1)", "rational_curve", {"beta": 1.0}, "#16a34a", "-"),
    ]
    for lbl, m, p, col, ls in panel1_curves:
        yg, _ = transform_leaf_series(s_grid, m, p, boundary="clamp")
        ax1.plot(xs, yg.to_numpy(), linestyle=ls, linewidth=2.0, color=col, label=lbl, zorder=3)

    ax1.set_title("Kurva Linear vs Non-Linear Cekung + Batas Grade", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Skor Awal (x)", fontsize=10)
    ax1.set_ylabel("Skor Setelah Penyesuaian f(x)", fontsize=10)
    ax1.set_xlim(0, 100)
    ax1.set_ylim(0, 100)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="#ffffff")

    # Panel 2: Kurva-S, Piecewise & Distribusi Sampel
    draw_grade_bands(ax2, dark_mode=False)
    ax2.plot(xs, xs, "--", color="#64748b", linewidth=1.4, label="Identitas (y = x)")
    panel2_curves = [
        ("sigmoid_rescaled (k=0.06, x0=50)", "sigmoid_rescaled", {"k": 0.06, "x0": 50.0}, "#2563eb", "-"),
        ("smoothstep_cubic", "smoothstep_cubic", {}, "#9333ea", "-"),
        ("piecewise [(0,0),(50,65),(80,88),(100,100)]", "piecewise_linear", {"points": [(0, 0), (50, 65), (80, 88), (100, 100)]}, "#059669", "-"),
    ]
    for lbl, m, p, col, ls in panel2_curves:
        yg, _ = transform_leaf_series(s_grid, m, p, boundary="clamp")
        ax2.plot(xs, yg.to_numpy(), linestyle=ls, linewidth=2.0, color=col, label=lbl, zorder=3)

    # Tambahkan sampel distribusi z_score dan normal_quantile
    sample_x = pd.Series([0.0, 40.0, 60.0, 75.0, 85.0, 92.0, 98.0, 100.0])
    yz, _ = transform_leaf_series(sample_x, "z_score", {"target_mean": 75.0, "target_std": 12.0}, boundary="clamp")
    yn, _ = transform_leaf_series(sample_x, "normal_quantile", {"target_mean": 75.0, "target_std": 12.0}, boundary="clamp")
    ax2.plot(sample_x, yz, "-o", linewidth=1.6, markersize=4.5, color="#dc2626", label="z_score (μ=75, σ=12)", zorder=4)
    ax2.plot(sample_x, yn, "-s", linewidth=1.6, markersize=4.5, color="#d97706", label="normal_quantile (μ=75, σ=12)", zorder=4)

    ax2.set_title("Kurva-S, Piecewise & Distribusi + Batas Grade", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Skor Awal (x)", fontsize=10)
    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 100)
    ax2.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="#ffffff")

    fig.suptitle(
        "Kurva Penyesuaian Nilai & Batas Nilai Huruf (A, B+, B, C+, C, D+, D, E)",
        fontsize=13,
        fontweight="bold",
    )
    fig.subplots_adjust(left=0.055, right=0.92, top=0.89, bottom=0.10, wspace=0.20)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
