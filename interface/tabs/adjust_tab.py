"""
Tab 3: Adjust Kolom (20 metode objektif), grafik kurva & batas grade A-E, preview, dan Audit Log.
"""

from __future__ import annotations

import ast
from tkinter import messagebox
from typing import Dict

import customtkinter as ctk
import pandas as pd

from config import EPS, LOG_COLUMNS, get_adjustable_targets, parse_float
from core.adjustments import ADJUSTMENT_SPECS, DEFAULT_METHOD_PARAMS
from core.plotting import plot_single_method_on_figure
from interface.components import DataTableFrame

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False


class AdjustTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.target_var = ctk.StringVar()
        self.method_labels = {v["label"]: k for k, v in ADJUSTMENT_SPECS.items()}
        self.method_label_var = ctk.StringVar(value=ADJUSTMENT_SPECS["delta"]["label"])
        self.mode_var = ctk.StringVar(value="Strict")
        self._param_vars: Dict[str, ctk.StringVar] = {}
        self._fig = None
        self._canvas = None
        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)

        # Panel Kiri: Kontrol Target, Metode, Parameter, dan Mode Batas
        left = ctk.CTkScrollableFrame(self)
        left.grid(row=0, column=0, padx=(6, 4), pady=6, sticky="nsew")
        ctk.CTkLabel(
            left, text="Penyesuaian Kolom (Batas [0, 100])", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", padx=12, pady=(10, 8))

        ctk.CTkLabel(left, text="Target Kolom Komponen (Leaf):").pack(anchor="w", padx=12)
        self.target_menu = ctk.CTkOptionMenu(
            left,
            variable=self.target_var,
            values=["Kehadiran"],
            command=lambda _v: self.update_preview(),
            width=320,
        )
        self.target_menu.pack(anchor="w", padx=12, pady=(4, 10))

        ctk.CTkLabel(left, text="Metode Penyesuaian:").pack(anchor="w", padx=12)
        self.method_menu = ctk.CTkOptionMenu(
            left,
            variable=self.method_label_var,
            values=list(self.method_labels.keys()),
            command=lambda _v: self._on_method_change(),
            width=320,
        )
        self.method_menu.pack(anchor="w", padx=12, pady=(4, 10))

        box = ctk.CTkFrame(left, corner_radius=8)
        box.pack(fill="x", padx=12, pady=(0, 10))
        self.lbl_stats = ctk.CTkLabel(box, text="—", justify="left", anchor="w", font=ctk.CTkFont(size=12))
        self.lbl_stats.pack(fill="x", padx=10, pady=8)

        ctk.CTkLabel(left, text="Parameter Metode:").pack(anchor="w", padx=12)
        self.params_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.params_frame.pack(fill="x", padx=12, pady=(4, 8))

        ctk.CTkLabel(left, text="Mode Validasi Batas [0, 100]:").pack(anchor="w", padx=12, pady=(4, 4))
        ctk.CTkSegmentedButton(
            left,
            values=["Strict", "Clamp [0,100]"],
            variable=self.mode_var,
            command=lambda _v: self.update_preview(),
        ).pack(anchor="w", padx=12, pady=(0, 6))
        ctk.CTkLabel(
            left,
            text="Strict: tolak seluruh perubahan jika ada 1 sel < 0 atau > 100.\n"
            "Clamp [0,100]: potong nilai melewati batas & catat di log.",
            font=ctk.CTkFont(size=11),
            text_color="gray70",
            justify="left",
        ).pack(anchor="w", padx=12, pady=(0, 10))

        self.btn_apply = ctk.CTkButton(left, text="Terapkan Perubahan", height=36, command=self._apply_adjust)
        self.btn_apply.pack(fill="x", padx=12, pady=(4, 12))

        # Panel Kanan: Tabview (Grafik Kurva & Grade, Preview Teks, Audit Log)
        right = ctk.CTkTabview(self)
        right.grid(row=0, column=1, padx=(4, 6), pady=6, sticky="nsew")
        t_plot = right.add("Grafik Kurva & Batas Grade")
        t_prev = right.add("Preview Dampak & Validasi")
        t_log = right.add("Riwayat Adjust (Audit Log)")

        if HAS_MATPLOTLIB:
            self._fig = Figure(figsize=(6.4, 4.4), dpi=100)
            self._canvas = FigureCanvasTkAgg(self._fig, master=t_plot)
            self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)
        else:
            ctk.CTkLabel(
                t_plot,
                text="Matplotlib belum terpasang.\nJalankan: pip install matplotlib",
                text_color="gray70",
            ).pack(expand=True)

        self.preview_txt = ctk.CTkTextbox(t_prev, font=ctk.CTkFont(family="Consolas", size=11))
        self.preview_txt.pack(fill="both", expand=True, padx=8, pady=8)

        self.log_table = DataTableFrame(t_log)
        self.log_table.pack(fill="both", expand=True, padx=8, pady=8)

        self._render_param_inputs()

    def _current_method_key(self) -> str:
        return self.method_labels.get(self.method_label_var.get(), "delta")

    def _on_method_change(self) -> None:
        self._render_param_inputs()
        self.update_preview()

    def _render_param_inputs(self) -> None:
        for w in self.params_frame.winfo_children():
            w.destroy()
        self._param_vars.clear()

        method = self._current_method_key()
        param_names = ADJUSTMENT_SPECS[method]["params"]
        defaults = DEFAULT_METHOD_PARAMS.get(method, {})

        if not param_names:
            ctk.CTkLabel(self.params_frame, text="(Metode ini tidak memerlukan parameter)", text_color="gray70").pack(
                anchor="w", pady=4
            )
            return

        for pname in param_names:
            row = ctk.CTkFrame(self.params_frame, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=f"{pname}:", width=95, anchor="w").pack(side="left")
            default_val = defaults.get(pname, 0.0)
            var = ctk.StringVar(value=str(default_val))
            var.trace_add("write", lambda *_: self.update_preview())
            self._param_vars[pname] = var
            ent = ctk.CTkEntry(row, textvariable=var, width=180 if pname == "points" else 110)
            ent.pack(side="left", padx=(0, 6))

            if method == "delta" and pname == "delta":
                qrow = ctk.CTkFrame(self.params_frame, fg_color="transparent")
                qrow.pack(fill="x", pady=(2, 4))
                for q in (-5, -2, -1, 1, 2, 5):
                    ctk.CTkButton(
                        qrow,
                        text=f"{q:+d}",
                        width=42,
                        height=26,
                        fg_color="gray35",
                        hover_color="gray25",
                        command=lambda v=q: self._bump_delta(v),
                    ).pack(side="left", padx=2)

    def _bump_delta(self, q: int) -> None:
        var = self._param_vars.get("delta")
        if not var:
            return
        try:
            cur = parse_float(var.get() or "0")
        except ValueError:
            cur = 0.0
        var.set(f"{cur + q:g}")

    def _collect_params(self) -> dict:
        method = self._current_method_key()
        params: dict = {}
        for pname in ADJUSTMENT_SPECS[method]["params"]:
            raw = self._param_vars[pname].get().strip()
            if pname == "points":
                pts = ast.literal_eval(raw)
                if not isinstance(pts, (list, tuple)) or not pts:
                    raise ValueError("Format points harus list pasangan, mis. [(0,0),(50,65),(100,100)]")
                params[pname] = pts
            else:
                params[pname] = parse_float(raw, pname)
        return params

    def _set_preview_text(self, text: str) -> None:
        self.preview_txt.configure(state="normal")
        self.preview_txt.delete("1.0", "end")
        self.preview_txt.insert("1.0", text)
        self.preview_txt.configure(state="disabled")

    def _update_chart(self, method: str, params: dict | None, cols: list[str], clamp: bool) -> None:
        if not HAS_MATPLOTLIB or self._fig is None or self._canvas is None:
            return
        gb = self.app.gb
        raw_s = gb.raw_df[cols[0]].astype(float) if (cols and not gb.raw_df.empty and cols[0] in gb.raw_df.columns) else None
        dark = self.app.appearance_var.get() == "Dark"
        plot_single_method_on_figure(
            self._fig,
            method=method,
            params=params,
            raw_series=raw_s,
            boundary="clamp" if clamp else "strict",
            dark_mode=dark,
        )
        self._canvas.draw_idle()

    def update_preview(self) -> None:
        gb = self.app.gb
        targets = get_adjustable_targets(gb.config)
        label = self.target_var.get()
        cols = targets.get(label, [])
        clamp = self.mode_var.get() != "Strict"
        method = self._current_method_key()

        try:
            params = self._collect_params()
        except Exception as exc:
            self.lbl_stats.configure(text="Parameter belum valid.")
            self._set_preview_text(f"Periksa input parameter:\n{exc}")
            self.btn_apply.configure(state="disabled")
            self._update_chart(method, None, cols, clamp)
            return

        delta_val = float(params.get("delta", 0.0)) if method == "delta" else 0.0
        info = gb.preview_adjustment(cols, delta=delta_val, clamp=clamp, method=method, params=params)
        self._update_chart(method, params, cols, clamp)

        if gb.raw_df.empty:
            self.lbl_stats.configure(text="Belum ada data mahasiswa.")
            self._set_preview_text("Tambahkan mahasiswa atau generate dummy dulu.")
            self.btn_apply.configure(state="disabled")
            return

        preview_cols = ", ".join(cols[:4]) + ("..." if len(cols) > 4 else "")
        self.lbl_stats.configure(
            text=(
                f"Kolom terdampak : {len(cols)} ({preview_cols})\n"
                f"Min / Max awal  : {info['cur_min']:.2f} / {info['cur_max']:.2f}\n"
                f"Rata-rata       : {info['cur_mean']:.2f} -> {info['after_mean']:.2f}\n"
                f"Batas delta aman: [{info['safe_min']:+.2f} s/d {info['safe_max']:+.2f}]"
            )
        )

        lines = [
            f"Target : {label}",
            f"Metode : {ADJUSTMENT_SPECS[method]['label']} ({method})",
            f"Params : {params}",
            f"Mode   : {'Clamp [0,100]' if clamp else 'Strict'}",
            f"Rentang: [{info['cur_min']:.2f}, {info['cur_max']:.2f}] -> [{info['after_min']:.2f}, {info['after_max']:.2f}]",
            "-" * 54,
        ]
        if info.get("solved"):
            lines.append(f"Solved : {info['solved']}")
        if not info["ok"] and info["reason"]:
            lines.append(f"STATUS : {info['reason']}")
        elif not info["violations"]:
            lines.append("STATUS : AMAN (tidak ada sel < 0 atau > 100)")
        else:
            tag = "PERINGATAN (akan di-clamp)" if clamp else "DITOLAK (melanggar [0, 100])"
            lines.append(f"STATUS : {tag} — {len(info['violations'])} sel")
            for nim, c, before, after, kind in info["violations"][:20]:
                lines.append(f"  {nim} | {c:8s}: {before:6.2f} -> {after:6.2f} ({kind})")
            if len(info["violations"]) > 20:
                lines.append(f"  ... +{len(info['violations']) - 20} sel lainnya")

        self._set_preview_text("\n".join(lines))
        can_apply = info["ok"] and (method != "delta" or abs(delta_val) > EPS)
        self.btn_apply.configure(state="normal" if can_apply else "disabled")

    def _apply_adjust(self) -> None:
        gb = self.app.gb
        targets = get_adjustable_targets(gb.config)
        label = self.target_var.get()
        clamp = self.mode_var.get() != "Strict"
        method = self._current_method_key()
        try:
            params = self._collect_params()
        except Exception as err:
            messagebox.showerror("Input Salah", str(err))
            return

        delta_val = float(params.get("delta", 0.0)) if method == "delta" else 0.0
        ok, msg = gb.apply_adjustment(
            label, targets.get(label, []), delta=delta_val, clamp=clamp, method=method, params=params
        )
        if not ok:
            messagebox.showwarning("Perubahan Ditolak", msg)
            self.app.set_status(msg)
            return
        self.app.refresh_all()
        self.app.set_status(msg)

    def refresh(self) -> None:
        keys = list(get_adjustable_targets(self.app.gb.config).keys())
        self.target_menu.configure(values=keys)
        if self.target_var.get() not in keys and keys:
            self.target_var.set(keys[0])
        self.update_preview()
        logs = self.app.gb.logs
        self.log_table.set_dataframe(
            pd.DataFrame(logs, columns=LOG_COLUMNS).iloc[::-1].reset_index(drop=True)
            if logs
            else pd.DataFrame(columns=LOG_COLUMNS)
        )

    def apply_theme(self, mode: str) -> None:
        self.log_table.apply_theme(mode)
        self.update_preview()
