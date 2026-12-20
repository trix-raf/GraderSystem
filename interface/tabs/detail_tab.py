"""
Tab 2: Detail Nilai (Per Nomor) dengan filter kategori dan edit per baris.
"""

from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from interface.components import DataTableFrame, StudentEditDialog


class DetailTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.filter_var = ctk.StringVar(value="Semua")
        self._build_ui()

    def _build_ui(self) -> None:
        tb = ctk.CTkFrame(self, fg_color="transparent")
        tb.pack(fill="x", padx=6, pady=8)
        ctk.CTkLabel(tb, text="Filter Kategori:").pack(side="left", padx=(0, 8))
        self.filter_menu = ctk.CTkOptionMenu(
            tb,
            variable=self.filter_var,
            values=["Semua"],
            command=lambda _v: self.refresh_table(),
            width=230,
        )
        self.filter_menu.pack(side="left", padx=(0, 12))
        ctk.CTkButton(tb, text="Edit Baris Terpilih", width=140, command=self._edit_selected).pack(side="left")
        ctk.CTkLabel(tb, text="Klik dua kali baris untuk edit skor per nomor.", text_color="gray70").pack(
            side="right", padx=8
        )

        self.table = DataTableFrame(self, on_double_click=self._edit_by_nim)
        self.table.pack(fill="both", expand=True, padx=6, pady=(2, 6))

    def _edit_by_nim(self, nim: str) -> None:
        StudentEditDialog(self.app, self.app.gb, nim, self.app.after_data_change)

    def _edit_selected(self) -> None:
        nim = self.table.get_selected_first_col()
        if not nim:
            messagebox.showinfo("Pilih Baris", "Pilih salah satu baris mahasiswa terlebih dahulu.")
            return
        self._edit_by_nim(nim)

    def refresh(self) -> None:
        opts = (
            ["Semua", "Kehadiran & Keaktifan"]
            + [f"{t['id']} — {t['name']}" for t in self.app.gb.config["tasks"]]
            + ["UTS", "UAS"]
        )
        self.filter_menu.configure(values=opts)
        if self.filter_var.get() not in opts:
            self.filter_var.set("Semua")
        self.refresh_table()

    def refresh_table(self) -> None:
        ch, df = self.filter_var.get(), self.app.gb.raw_df
        base = ["NIM", "Nama"]
        if ch == "Semua":
            cols = list(df.columns)
        elif ch == "Kehadiran & Keaktifan":
            cols = base + ["Kehadiran", "Keaktifan"]
        elif ch in ("UTS", "UAS"):
            cols = base + [c for c in df.columns if c.startswith(f"{ch}_")]
        else:
            tid = ch.split(" — ")[0]
            cols = base + [c for c in df.columns if c.startswith(f"{tid}_")]
        self.table.set_dataframe(df[[c for c in cols if c in df.columns]].copy())

    def apply_theme(self, mode: str) -> None:
        self.table.apply_theme(mode)
