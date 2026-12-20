"""
Komponen tabel berbasis ttk.Treeview dengan sorting dan dukungan tema Dark/Light.
"""

from __future__ import annotations

from tkinter import ttk
from typing import Dict, Optional

import customtkinter as ctk
import numpy as np
import pandas as pd


class DataTableFrame(ctk.CTkFrame):
    def __init__(self, master, on_double_click=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_double_click = on_double_click
        self._sort_state: Dict[str, bool] = {}
        self._current_df = pd.DataFrame()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(self, show="headings", selectmode="browse")
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        if self.on_double_click is not None:
            self.tree.bind("<Double-1>", self._on_dbl)

    def _on_dbl(self, _e) -> None:
        if val := self.get_selected_first_col():
            self.on_double_click(val)

    def get_selected_first_col(self) -> Optional[str]:
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return str(vals[0]) if vals else None

    def set_dataframe(self, df: pd.DataFrame) -> None:
        self._current_df = df.copy()
        self.tree.delete(*self.tree.get_children())
        cols = list(df.columns)
        self.tree["columns"] = cols
        for col in cols:
            self.tree.heading(col, text=col, command=lambda c=col: self._sort_by(c))
            if col == "NIM":
                w, anc = 145, "center"
            elif col == "Nama":
                w, anc = 180, "w"
            elif col in ("timestamp", "target", "before_range", "after_range", "source", "detail"):
                w, anc = 160, "w"
            elif col == "Grade":
                w, anc = 70, "center"
            else:
                w, anc = max(84, len(str(col)) * 9 + 18), "center"
            self.tree.column(col, width=w, minwidth=64, anchor=anc, stretch=False)

        for pos, (_, row) in enumerate(df.iterrows()):
            vals = [
                f"{v:.2f}" if isinstance(v, (float, np.floating)) else str(v)
                for v in (row[c] for c in cols)
            ]
            self.tree.insert("", "end", values=vals, tags=("even" if pos % 2 == 0 else "odd",))

    def _sort_by(self, col: str) -> None:
        if self._current_df.empty:
            return
        asc = not self._sort_state.get(col, False)
        self._sort_state[col] = asc
        df = self._current_df
        if pd.api.types.is_numeric_dtype(df[col]):
            sorted_df = df.sort_values(by=col, ascending=asc, kind="mergesort")
        else:
            sorted_df = df.sort_values(
                by=col, ascending=asc, key=lambda s: s.astype(str).str.lower(), kind="mergesort"
            )
        self.set_dataframe(sorted_df.reset_index(drop=True))

    def apply_theme(self, mode: str) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        if mode == "Dark":
            bg, fg, odd, even, sel = "#242629", "#eef1f5", "#2b2e33", "#242629", "#2f5f8f"
        else:
            bg, fg, odd, even, sel = "#ffffff", "#1e232a", "#f2f5f9", "#ffffff", "#cfe4f7"
        style.configure(
            "Treeview",
            background=bg,
            foreground=fg,
            fieldbackground=bg,
            rowheight=28,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background="#1f6aa5",
            foreground="#ffffff",
            relief="flat",
            padding=(6, 6),
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Treeview", background=[("selected", sel)], foreground=[("selected", fg)])
        style.map("Treeview.Heading", background=[("active", "#185382")])
        self.tree.tag_configure("odd", background=odd)
        self.tree.tag_configure("even", background=even)
