"""
Jendela utama aplikasi Sistem Pembobotan & Penilaian Mahasiswa.
"""

from __future__ import annotations

import customtkinter as ctk

from core.gradebook import GradeBook
from interface.tabs import AdjustTab, DetailTab, IOTab, SettingsTab, SummaryTab


class GradingSystemApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.title("Sistem Pembobotan & Penilaian Mahasiswa")
        self.geometry("1260x780")
        self.minsize(1040, 660)

        self.gb = GradeBook()
        self.gb.seed_dummy(15)

        self.appearance_var = ctk.StringVar(value="Dark")

        self._build_topbar()
        self._build_tabs()
        self.status_label = ctk.CTkLabel(self, text="Siap.", anchor="w", font=ctk.CTkFont(size=12))
        self.status_label.pack(fill="x", padx=16, pady=(0, 6))

        self._apply_table_themes()
        self.refresh_all()

    def _build_topbar(self) -> None:
        bar = ctk.CTkFrame(self, height=54, corner_radius=0)
        bar.pack(fill="x")
        ctk.CTkLabel(
            bar, text="Sistem Penilaian & Pembobotan (0–100%)", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(side="left", padx=16, pady=10)
        ctk.CTkSegmentedButton(
            bar,
            values=["Dark", "Light"],
            variable=self.appearance_var,
            command=self._toggle_theme,
            width=120,
        ).pack(side="right", padx=16, pady=10)
        self.btn_undo = ctk.CTkButton(
            bar, text="Undo", width=95, fg_color="gray40", hover_color="gray30", command=self._do_undo
        )
        self.btn_undo.pack(side="right", padx=6, pady=10)
        self.lbl_db = ctk.CTkLabel(bar, text="DB: (belum disimpan)", text_color="gray70")
        self.lbl_db.pack(side="right", padx=12)

    def _build_tabs(self) -> None:
        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(8, 4))

        t_sum = self.tabs.add("Ringkasan & Nilai Akhir")
        t_det = self.tabs.add("Detail Nilai (Per Nomor)")
        t_adj = self.tabs.add("Adjust Kolom (+-d)")
        t_set = self.tabs.add("Settings Bobot")
        t_io = self.tabs.add("Data & Database")

        self.tab_summary = SummaryTab(t_sum, self)
        self.tab_summary.pack(fill="both", expand=True)

        self.tab_detail = DetailTab(t_det, self)
        self.tab_detail.pack(fill="both", expand=True)

        self.tab_adjust = AdjustTab(t_adj, self)
        self.tab_adjust.pack(fill="both", expand=True)

        self.tab_settings = SettingsTab(t_set, self)
        self.tab_settings.pack(fill="both", expand=True)

        self.tab_io = IOTab(t_io, self)
        self.tab_io.pack(fill="both", expand=True)

    def _toggle_theme(self, mode: str) -> None:
        ctk.set_appearance_mode(mode)
        self._apply_table_themes()

    def _apply_table_themes(self) -> None:
        mode = self.appearance_var.get()
        self.tab_summary.apply_theme(mode)
        self.tab_detail.apply_theme(mode)
        self.tab_adjust.apply_theme(mode)

    def set_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def set_db_label(self, text: str) -> None:
        self.lbl_db.configure(text=text)

    def after_data_change(self) -> None:
        self.refresh_all()
        self.set_status("Data diperbarui.")

    def refresh_all(self) -> None:
        self.tab_summary.refresh()
        self.tab_detail.refresh()
        self.tab_adjust.refresh()
        self.btn_undo.configure(state="normal" if self.gb.can_undo() else "disabled")

    def _do_undo(self) -> None:
        if label := self.gb.undo():
            self.refresh_all()
            self.set_status(f"Undo berhasil: membatalkan '{label}'.")
