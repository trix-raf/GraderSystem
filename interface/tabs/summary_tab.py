"""
Tab 1: Ringkasan & Nilai Akhir (statistik kelas, pencarian, CRUD mahasiswa).
"""

from __future__ import annotations

from tkinter import messagebox
from typing import Dict

import customtkinter as ctk

from interface.components import DataTableFrame, StudentEditDialog


class SummaryTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.search_var = ctk.StringVar()
        self.stat_cards: Dict[str, ctk.CTkLabel] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", padx=6, pady=(6, 4))
        cards = [
            ("count", "Jumlah Mhs"),
            ("mean", "Rata-rata"),
            ("min", "Min"),
            ("max", "Max"),
            ("std", "Std Dev"),
        ]
        for i, (k, lbl) in enumerate(cards):
            stats.grid_columnconfigure(i, weight=1)
            card = ctk.CTkFrame(stats, corner_radius=8)
            card.grid(row=0, column=i, padx=4, sticky="ew")
            ctk.CTkLabel(card, text=lbl, font=ctk.CTkFont(size=11), text_color="gray70").pack(pady=(6, 0))
            val = ctk.CTkLabel(card, text="—", font=ctk.CTkFont(size=18, weight="bold"))
            val.pack(pady=(0, 6))
            self.stat_cards[k] = val

        tb = ctk.CTkFrame(self, fg_color="transparent")
        tb.pack(fill="x", padx=6, pady=6)
        ctk.CTkEntry(
            tb, placeholder_text="Cari NIM / Nama...", textvariable=self.search_var, width=240
        ).pack(side="left", padx=(0, 8))
        self.search_var.trace_add("write", lambda *_: self.refresh())

        ctk.CTkButton(tb, text="+ Tambah", width=105, command=self._add_student).pack(side="left", padx=4)
        ctk.CTkButton(tb, text="Edit", width=85, command=self._edit_selected).pack(side="left", padx=4)
        ctk.CTkButton(
            tb,
            text="Hapus",
            width=85,
            fg_color="#a83232",
            hover_color="#802222",
            command=self._delete_selected,
        ).pack(side="left", padx=4)

        self.lbl_weight_badge = ctk.CTkLabel(tb, text="", font=ctk.CTkFont(size=12))
        self.lbl_weight_badge.pack(side="right", padx=8)

        self.table = DataTableFrame(self, on_double_click=self._edit_by_nim)
        self.table.pack(fill="both", expand=True, padx=6, pady=(2, 6))

    def _add_student(self) -> None:
        StudentEditDialog(self.app, self.app.gb, None, self.app.after_data_change)

    def _edit_by_nim(self, nim: str) -> None:
        StudentEditDialog(self.app, self.app.gb, nim, self.app.after_data_change)

    def _edit_selected(self) -> None:
        nim = self.table.get_selected_first_col()
        if not nim:
            messagebox.showinfo("Pilih Baris", "Pilih salah satu baris mahasiswa terlebih dahulu.")
            return
        self._edit_by_nim(nim)

    def _delete_selected(self) -> None:
        nim = self.table.get_selected_first_col()
        if not nim or not messagebox.askyesno("Konfirmasi Hapus", f"Hapus mahasiswa {nim}?"):
            return
        ok, msg = self.app.gb.delete_student(nim)
        if ok:
            self.app.refresh_all()
            self.app.set_status(msg)

    def refresh(self) -> None:
        summary = self.app.gb.compute_summary_df()
        q = self.search_var.get().strip().lower()
        if q and not summary.empty:
            mask = (
                summary["NIM"].str.lower().str.contains(q, regex=False)
                | summary["Nama"].str.lower().str.contains(q, regex=False)
            )
            shown = summary[mask].reset_index(drop=True)
        else:
            shown = summary
        self.table.set_dataframe(shown)

        if summary.empty:
            for k in self.stat_cards:
                self.stat_cards[k].configure(text="0" if k == "count" else "—")
        else:
            na = summary["Nilai_Akhir"].astype(float)
            self.stat_cards["count"].configure(text=str(len(summary)))
            self.stat_cards["mean"].configure(text=f"{na.mean():.2f}")
            self.stat_cards["min"].configure(text=f"{na.min():.2f}")
            self.stat_cards["max"].configure(text=f"{na.max():.2f}")
            self.stat_cards["std"].configure(text=f"{na.std(ddof=0):.2f}")

        mw = self.app.gb.config["main_weights"]
        self.lbl_weight_badge.configure(
            text=(
                f"Hadir {mw['kehadiran']:g}% | Tugas {mw['tugas']:g}% | "
                f"UTS {mw['uts']:g}% | UAS {mw['uas']:g}% | Aktif {mw['keaktifan']:g}%"
            )
        )

    def apply_theme(self, mode: str) -> None:
        self.table.apply_theme(mode)
