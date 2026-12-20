"""
Tab 5: Data & Database (SQLite .db, SQL .sql, CSV, Excel, Dummy).
"""

from __future__ import annotations

import os
from tkinter import filedialog, messagebox

import customtkinter as ctk

from config import DATABASE_DIR, INPUT_DIR, OUTPUT_DIR, ensure_project_dirs


class IOTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._build_ui()

    def _build_ui(self) -> None:
        c = ctk.CTkFrame(self, fg_color="transparent")
        c.pack(fill="both", expand=True, padx=16, pady=12)
        c.grid_columnconfigure(0, weight=1)
        c.grid_columnconfigure(1, weight=1)

        db_c = ctk.CTkFrame(c)
        db_c.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")
        ctk.CTkLabel(db_c, text="SQLite & SQL Dump (.db / .sql)", font=ctk.CTkFont(size=15, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6)
        )
        ctk.CTkLabel(
            db_c,
            text="Menyimpan app_config, students_scores, baseline_scores,\nsummary_scores, dan adjustment_logs di data/database/.",
            text_color="gray70",
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 12))
        ctk.CTkButton(db_c, text="Simpan Database (.db)", height=32, command=self._save_db).pack(
            fill="x", padx=14, pady=3
        )
        ctk.CTkButton(db_c, text="Muat Database (.db)", height=32, command=self._load_db).pack(
            fill="x", padx=14, pady=3
        )
        ctk.CTkButton(db_c, text="Ekspor SQL Dump (.sql)", height=32, command=self._export_sql).pack(
            fill="x", padx=14, pady=3
        )
        ctk.CTkButton(db_c, text="Impor SQL Dump (.sql)", height=32, command=self._import_sql).pack(
            fill="x", padx=14, pady=(3, 14)
        )

        f_c = ctk.CTkFrame(c)
        f_c.grid(row=0, column=1, padx=8, pady=8, sticky="nsew")
        ctk.CTkLabel(f_c, text="Impor & Ekspor CSV / Excel", font=ctk.CTkFont(size=15, weight="bold")).pack(
            anchor="w", padx=14, pady=(14, 6)
        )
        ctk.CTkLabel(
            f_c,
            text="Impor membaca dari data/input/; ekspor ke data/output/.\nExcel (.xlsx) butuh paket openpyxl.",
            text_color="gray70",
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 12))
        ctk.CTkButton(
            f_c, text="Ekspor Ringkasan (.csv)", height=32, command=lambda: self._export_csv("summary")
        ).pack(fill="x", padx=14, pady=3)
        ctk.CTkButton(
            f_c, text="Ekspor Detail Skor (.csv)", height=32, command=lambda: self._export_csv("raw")
        ).pack(fill="x", padx=14, pady=3)
        ctk.CTkButton(f_c, text="Ekspor 4 Sheet (.xlsx)", height=32, command=self._export_excel).pack(
            fill="x", padx=14, pady=3
        )
        ctk.CTkButton(
            f_c,
            text="Impor CSV / Excel",
            height=32,
            fg_color="#2a8c55",
            hover_color="#1f6b40",
            command=self._import_file,
        ).pack(fill="x", padx=14, pady=(3, 14))

        u_c = ctk.CTkFrame(c)
        u_c.grid(row=1, column=0, columnspan=2, padx=8, pady=8, sticky="ew")
        row = ctk.CTkFrame(u_c, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)
        ctk.CTkButton(row, text="Generate 15 Data Dummy", width=190, command=lambda: self._seed_dummy(15)).pack(
            side="left", padx=(0, 8)
        )
        ctk.CTkButton(
            row,
            text="Kosongkan Data",
            fg_color="#a83232",
            hover_color="#802222",
            width=150,
            command=self._clear_all_rows,
        ).pack(side="left")

    def _save_db(self) -> None:
        ensure_project_dirs()
        path = filedialog.asksaveasfilename(
            initialdir=str(DATABASE_DIR),
            defaultextension=".db",
            filetypes=[("SQLite DB", "*.db *.sqlite")],
            initialfile="nilai_mahasiswa.db",
        )
        if not path:
            return
        try:
            saved = self.app.gb.save_sqlite(path)
            self.app.set_db_label(f"DB: {saved.name}")
            self.app.refresh_all()
            self.app.set_status(f"Tersimpan ke {saved}")
        except Exception as err:
            messagebox.showerror("Gagal Simpan DB", str(err))

    def _load_db(self) -> None:
        ensure_project_dirs()
        path = filedialog.askopenfilename(
            initialdir=str(DATABASE_DIR),
            filetypes=[("SQLite DB", "*.db *.sqlite"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            loaded = self.app.gb.load_sqlite(path)
            self.app.tab_settings.reset_draft()
            self.app.set_db_label(f"DB: {loaded.name}")
            self.app.refresh_all()
            self.app.set_status(f"Dimuat dari {loaded}")
        except Exception as err:
            messagebox.showerror("Gagal Muat DB", str(err))

    def _export_sql(self) -> None:
        ensure_project_dirs()
        path = filedialog.asksaveasfilename(
            initialdir=str(DATABASE_DIR),
            defaultextension=".sql",
            filetypes=[("SQL Dump", "*.sql")],
            initialfile=f"{self.app.gb.source_name}.sql",
        )
        if not path:
            return
        try:
            saved = self.app.gb.export_sql(path)
            self.app.refresh_all()
            self.app.set_status(f"SQL dump tersimpan ke {saved}")
        except Exception as err:
            messagebox.showerror("Gagal Ekspor SQL", str(err))

    def _import_sql(self) -> None:
        ensure_project_dirs()
        path = filedialog.askopenfilename(
            initialdir=str(DATABASE_DIR),
            filetypes=[("SQL Dump", "*.sql"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            loaded = self.app.gb.import_sql(path)
            self.app.tab_settings.reset_draft()
            self.app.set_db_label(f"DB: {loaded.stem}.db")
            self.app.refresh_all()
            self.app.set_status(f"SQL dump dimuat dari {loaded}")
        except Exception as err:
            messagebox.showerror("Gagal Impor SQL", str(err))

    def _export_csv(self, mode: str) -> None:
        ensure_project_dirs()
        name = "ringkasan_nilai.csv" if mode == "summary" else "detail_skor.csv"
        path = filedialog.asksaveasfilename(
            initialdir=str(OUTPUT_DIR),
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile=name,
        )
        if not path:
            return
        try:
            self.app.gb.export_csv(path, mode=mode)
            self.app.refresh_all()
            self.app.set_status(f"Ekspor CSV berhasil: {path}")
        except Exception as err:
            messagebox.showerror("Gagal Ekspor CSV", str(err))

    def _export_excel(self) -> None:
        ensure_project_dirs()
        path = filedialog.asksaveasfilename(
            initialdir=str(OUTPUT_DIR),
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
            initialfile="rekap_nilai.xlsx",
        )
        if not path:
            return
        try:
            self.app.gb.export_excel(path)
            self.app.refresh_all()
            self.app.set_status(f"Ekspor Excel berhasil: {path}")
        except Exception as err:
            messagebox.showerror("Gagal Ekspor Excel", str(err))

    def _import_file(self) -> None:
        ensure_project_dirs()
        path = filedialog.askopenfilename(
            initialdir=str(INPUT_DIR),
            filetypes=[("CSV / Excel", "*.csv *.xlsx *.xls"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            rows, adj = self.app.gb.import_tabular(path)
            self.app.refresh_all()
            msg = f"Impor selesai: {rows} baris dimuat." + (
                f" ({adj} sel di-default/clamp ke [0, 100])." if adj else ""
            )
            self.app.set_status(msg)
            messagebox.showinfo("Impor Berhasil", msg)
        except Exception as err:
            messagebox.showerror("Gagal Impor", str(err))

    def _seed_dummy(self, n: int) -> None:
        self.app.gb.seed_dummy(n)
        self.app.refresh_all()
        self.app.set_status(f"{n} data dummy dibuat.")

    def _clear_all_rows(self) -> None:
        if not messagebox.askyesno("Konfirmasi", "Kosongkan semua baris mahasiswa?"):
            return
        self.app.gb.clear_all_rows()
        self.app.refresh_all()
        self.app.set_status("Semua baris dikosongkan.")
