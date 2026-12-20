"""
Dialog modal untuk tambah / edit skor mahasiswa per komponen.
"""

from __future__ import annotations

from tkinter import messagebox
from typing import Dict, Optional

import customtkinter as ctk

from config import EPS, get_raw_columns, parse_float
from core.gradebook import GradeBook
from .ui_helpers import set_entry_text


class StudentEditDialog(ctk.CTkToplevel):
    def __init__(self, parent, gradebook: GradeBook, original_nim: Optional[str], on_save):
        super().__init__(parent)
        self.gradebook = gradebook
        self.original_nim = original_nim
        self.on_save = on_save
        self.title("Tambah Mahasiswa" if original_nim is None else f"Edit Nilai — {original_nim}")
        self.geometry("520x620")
        self.transient(parent)
        self.grab_set()

        ctk.CTkLabel(
            self,
            text="Input / Edit Skor Mahasiswa (0–100)",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(padx=16, pady=(14, 6), anchor="w")

        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=16, pady=6)
        scroll.grid_columnconfigure(1, weight=1)

        existing = {}
        if original_nim is not None:
            m = gradebook.raw_df[gradebook.raw_df["NIM"].astype(str) == str(original_nim)]
            if not m.empty:
                existing = m.iloc[0].to_dict()

        self.entries: Dict[str, ctk.CTkEntry] = {}
        for r, col in enumerate(get_raw_columns(gradebook.config)):
            ctk.CTkLabel(scroll, text=col, width=140, anchor="w").grid(
                row=r, column=0, padx=(6, 10), pady=4, sticky="w"
            )
            ent = ctk.CTkEntry(scroll, height=30)
            ent.grid(row=r, column=1, padx=(0, 8), pady=4, sticky="ew")
            set_entry_text(
                ent,
                existing.get(col, "") if col in ("NIM", "Nama") else f"{float(existing.get(col, 0.0)):g}",
            )
            self.entries[col] = ent

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=16, pady=(6, 14))
        ctk.CTkButton(
            btns,
            text="Batal",
            fg_color="gray45",
            hover_color="gray35",
            width=100,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btns, text="Simpan", width=120, command=self._save).pack(side="right")

    def _save(self) -> None:
        data: dict = {}
        try:
            for col, ent in self.entries.items():
                raw = ent.get().strip()
                if col in ("NIM", "Nama"):
                    data[col] = raw
                else:
                    num = parse_float(raw, col)
                    if num < -EPS or num > 100.0 + EPS:
                        raise ValueError(f"Nilai {col} harus di antara 0 dan 100.")
                    data[col] = num
        except ValueError as err:
            messagebox.showerror("Validasi Gagal", str(err), parent=self)
            return
        ok, msg = self.gradebook.upsert_student(self.original_nim, data)
        if not ok:
            messagebox.showerror("Gagal Menyimpan", msg, parent=self)
            return
        self.on_save()
        self.destroy()
