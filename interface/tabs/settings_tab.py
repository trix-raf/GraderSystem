"""
Tab 4: Settings Bobot Hierarkis (Utama, Tugas, Nomor Tugas, UTS, UAS).
"""

from __future__ import annotations

import copy
from tkinter import messagebox
from typing import Dict, List, Optional, Tuple

import customtkinter as ctk

from config import (
    MAIN_KEYS,
    WEIGHT_TOL,
    even_weights,
    next_prefixed_id,
    normalize_weights,
    parse_float,
    validate_config,
)
from interface.components import set_entry_text


class SettingsTab(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.draft_cfg = copy.deepcopy(self.app.gb.config)
        self.selected_task_idx = 0

        self._mw_entries: Dict[str, ctk.CTkEntry] = {}
        self._task_w_entries: List[ctk.CTkEntry] = []
        self._task_name_entries: List[ctk.CTkEntry] = []
        self._task_item_entries: List[ctk.CTkEntry] = []
        self._uts_entries: List[ctk.CTkEntry] = []
        self._uas_entries: List[ctk.CTkEntry] = []

        self._build_ui()

    def _build_ui(self) -> None:
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=6, pady=6)
        ctk.CTkLabel(
            top, text="Settings Bobot Hierarkis (Semua Level = 100%)", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            top,
            text="Terapkan & Simpan Settings",
            fg_color="#2a8c55",
            hover_color="#1f6b40",
            width=205,
            command=self._save_settings,
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            top,
            text="Reset",
            fg_color="gray45",
            hover_color="gray35",
            width=90,
            command=self.reset_draft,
        ).pack(side="right", padx=4)

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=4, pady=2)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=2)
        grid.grid_rowconfigure(0, weight=1)

        left_s = ctk.CTkScrollableFrame(grid)
        left_s.grid(row=0, column=0, padx=(0, 4), pady=2, sticky="nsew")

        mw_box = ctk.CTkFrame(left_s)
        mw_box.pack(fill="x", padx=6, pady=6)
        ctk.CTkLabel(mw_box, text="1. Bobot Utama (a1–a5)", font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=10, pady=(8, 4)
        )
        self.mw_container = ctk.CTkFrame(mw_box, fg_color="transparent")
        self.mw_container.pack(fill="x", padx=10)
        self.lbl_mw_total = ctk.CTkLabel(mw_box, text="Total: —")
        self.lbl_mw_total.pack(anchor="w", padx=10, pady=2)
        ctk.CTkButton(mw_box, text="Normalisasi -> 100%", height=26, command=self._normalize_main).pack(
            anchor="w", padx=10, pady=(0, 8)
        )

        self.uts_container, self.lbl_uts_total = self._make_exam_box(left_s, "2. Nomor UTS & Bobot", "uts")
        self.uas_container, self.lbl_uas_total = self._make_exam_box(left_s, "3. Nomor UAS & Bobot", "uas")

        right_s = ctk.CTkScrollableFrame(grid)
        right_s.grid(row=0, column=1, padx=(4, 0), pady=2, sticky="nsew")

        t_box = ctk.CTkFrame(right_s)
        t_box.pack(fill="x", padx=6, pady=6)
        th = ctk.CTkFrame(t_box, fg_color="transparent")
        th.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(th, text="4. Daftar Tugas & Bobot", font=ctk.CTkFont(weight="bold")).pack(side="left")
        ctk.CTkButton(th, text="+ Tambah Tugas", width=115, height=26, command=self._add_task).pack(side="right")
        self.tasks_container = ctk.CTkFrame(t_box, fg_color="transparent")
        self.tasks_container.pack(fill="x", padx=10)
        self.lbl_tasks_total = ctk.CTkLabel(t_box, text="Total: —")
        self.lbl_tasks_total.pack(anchor="w", padx=10, pady=2)
        tb2 = ctk.CTkFrame(t_box, fg_color="transparent")
        tb2.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(tb2, text="Bagi Rata Tugas", width=130, height=26, command=self._even_tasks).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(tb2, text="Normalisasi Tugas", width=130, height=26, command=self._normalize_tasks).pack(
            side="left"
        )

        i_box = ctk.CTkFrame(right_s)
        i_box.pack(fill="x", padx=6, pady=6)
        ih = ctk.CTkFrame(i_box, fg_color="transparent")
        ih.pack(fill="x", padx=10, pady=(8, 4))
        self.lbl_sel_task = ctk.CTkLabel(ih, text="5. Rincian Nomor Tugas", font=ctk.CTkFont(weight="bold"))
        self.lbl_sel_task.pack(side="left")
        ctk.CTkButton(ih, text="+ Nomor", width=75, height=26, command=self._add_task_item).pack(side="right")
        self.task_items_container = ctk.CTkFrame(i_box, fg_color="transparent")
        self.task_items_container.pack(fill="x", padx=10)
        self.lbl_task_items_total = ctk.CTkLabel(i_box, text="Total: —")
        self.lbl_task_items_total.pack(anchor="w", padx=10, pady=2)
        ib2 = ctk.CTkFrame(i_box, fg_color="transparent")
        ib2.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(ib2, text="Bagi Rata Nomor", width=130, height=26, command=self._even_task_items).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(ib2, text="Normalisasi Nomor", width=130, height=26, command=self._normalize_task_items).pack(
            side="left"
        )

        self.render()

    def _make_exam_box(self, parent, title: str, kind: str) -> Tuple[ctk.CTkFrame, ctk.CTkLabel]:
        box = ctk.CTkFrame(parent)
        box.pack(fill="x", padx=6, pady=6)
        hdr = ctk.CTkFrame(box, fg_color="transparent")
        hdr.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkLabel(hdr, text=title, font=ctk.CTkFont(weight="bold")).pack(side="left")
        ctk.CTkButton(hdr, text="+ Nomor", width=70, height=24, command=lambda: self._add_exam_item(kind)).pack(
            side="right"
        )
        cont = ctk.CTkFrame(box, fg_color="transparent")
        cont.pack(fill="x", padx=10)
        lbl = ctk.CTkLabel(box, text="Total: —")
        lbl.pack(anchor="w", padx=10, pady=2)
        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(btns, text="Bagi Rata", width=85, height=26, command=lambda: self._even_exam(kind)).pack(
            side="left", padx=(0, 4)
        )
        ctk.CTkButton(btns, text="Normalisasi", width=90, height=26, command=lambda: self._normalize_exam(kind)).pack(
            side="left"
        )
        return cont, lbl

    def _pull_draft_atomic(self) -> Optional[str]:
        tmp = copy.deepcopy(self.draft_cfg)
        try:
            for k, ent in self._mw_entries.items():
                tmp["main_weights"][k] = parse_float(ent.get(), f"Bobot {k}")
            for i, ent in enumerate(self._task_w_entries):
                tmp["tasks"][i]["weight"] = parse_float(ent.get(), f"Bobot Tugas {i + 1}")
            for i, ent in enumerate(self._task_name_entries):
                tmp["tasks"][i]["name"] = ent.get().strip() or tmp["tasks"][i]["id"]
            if 0 <= self.selected_task_idx < len(tmp["tasks"]):
                t = tmp["tasks"][self.selected_task_idx]
                for j, ent in enumerate(self._task_item_entries):
                    t["items"][j]["weight"] = parse_float(ent.get(), f"{t['id']}_N{j + 1}")
            for j, ent in enumerate(self._uts_entries):
                tmp["uts_items"][j]["weight"] = parse_float(ent.get(), f"UTS_N{j + 1}")
            for j, ent in enumerate(self._uas_entries):
                tmp["uas_items"][j]["weight"] = parse_float(ent.get(), f"UAS_N{j + 1}")
        except ValueError as err:
            return str(err)
        self.draft_cfg = tmp
        return None

    def render(self) -> None:
        for w in self.mw_container.winfo_children():
            w.destroy()
        self._mw_entries.clear()
        for r, (key, label) in enumerate(MAIN_KEYS):
            ctk.CTkLabel(self.mw_container, text=label, width=135, anchor="w").grid(row=r, column=0, pady=2, sticky="w")
            ent = ctk.CTkEntry(self.mw_container, width=85)
            set_entry_text(ent, f"{self.draft_cfg['main_weights'][key]:g}")
            ent.grid(row=r, column=1, pady=2, sticky="w")
            ent.bind("<KeyRelease>", lambda _e: self._refresh_weight_totals())
            self._mw_entries[key] = ent

        self._render_exam_panel("uts", self.uts_container, self._uts_entries)
        self._render_exam_panel("uas", self.uas_container, self._uas_entries)

        for w in self.tasks_container.winfo_children():
            w.destroy()
        self._task_w_entries.clear()
        self._task_name_entries.clear()
        tasks = self.draft_cfg["tasks"]
        if tasks and self.selected_task_idx >= len(tasks):
            self.selected_task_idx = len(tasks) - 1
        for i, t in enumerate(tasks):
            rf = ctk.CTkFrame(self.tasks_container, fg_color="transparent")
            rf.pack(fill="x", pady=2)
            ctk.CTkButton(
                rf,
                text=t["id"],
                width=48,
                height=26,
                fg_color="#1f6aa5" if i == self.selected_task_idx else "gray35",
                command=lambda idx=i: self._select_task(idx),
            ).pack(side="left", padx=(0, 4))
            ne = ctk.CTkEntry(rf, width=155, height=26)
            set_entry_text(ne, t["name"])
            ne.pack(side="left", padx=(0, 4))
            self._task_name_entries.append(ne)
            we = ctk.CTkEntry(rf, width=68, height=26)
            set_entry_text(we, f"{t['weight']:g}")
            we.pack(side="left", padx=(0, 4))
            we.bind("<KeyRelease>", lambda _e: self._refresh_weight_totals())
            self._task_w_entries.append(we)
            ctk.CTkLabel(rf, text=f"% ({len(t['items'])} no)", width=68, anchor="w").pack(side="left")
            ctk.CTkButton(rf, text="Atur No", width=65, height=24, command=lambda idx=i: self._select_task(idx)).pack(
                side="left", padx=2
            )
            ctk.CTkButton(
                rf,
                text="X",
                width=30,
                height=24,
                fg_color="#a83232",
                hover_color="#802222",
                command=lambda idx=i: self._remove_task(idx),
            ).pack(side="right")

        for w in self.task_items_container.winfo_children():
            w.destroy()
        self._task_item_entries.clear()
        if tasks and 0 <= self.selected_task_idx < len(tasks):
            t = tasks[self.selected_task_idx]
            self.lbl_sel_task.configure(text=f"5. Rincian Nomor — {t['id']} ({t['name']})")
            for j, it in enumerate(t["items"]):
                rf = ctk.CTkFrame(self.task_items_container, fg_color="transparent")
                rf.pack(fill="x", pady=2)
                ctk.CTkLabel(rf, text=f"{t['id']}_{it['id']}", width=95, anchor="w").pack(side="left")
                we = ctk.CTkEntry(rf, width=85, height=26)
                set_entry_text(we, f"{it['weight']:g}")
                we.pack(side="left", padx=(0, 4))
                we.bind("<KeyRelease>", lambda _e: self._refresh_weight_totals())
                self._task_item_entries.append(we)
                ctk.CTkLabel(rf, text="%", width=20).pack(side="left")
                ctk.CTkButton(
                    rf,
                    text="X",
                    width=30,
                    height=24,
                    fg_color="#a83232",
                    hover_color="#802222",
                    command=lambda jj=j: self._remove_task_item(jj),
                ).pack(side="right")
        else:
            self.lbl_sel_task.configure(text="5. Rincian Nomor Tugas (Belum ada tugas)")

        self._refresh_weight_totals()

    def _render_exam_panel(self, kind: str, container: ctk.CTkFrame, entries: List[ctk.CTkEntry]) -> None:
        for w in container.winfo_children():
            w.destroy()
        entries.clear()
        for j, it in enumerate(self.draft_cfg[f"{kind}_items"]):
            rf = ctk.CTkFrame(container, fg_color="transparent")
            rf.pack(fill="x", pady=2)
            ctk.CTkLabel(rf, text=f"{kind.upper()}_{it['id']}", width=90, anchor="w").pack(side="left")
            we = ctk.CTkEntry(rf, width=80, height=26)
            set_entry_text(we, f"{it['weight']:g}")
            we.pack(side="left", padx=(0, 4))
            we.bind("<KeyRelease>", lambda _e: self._refresh_weight_totals())
            entries.append(we)
            ctk.CTkLabel(rf, text="%", width=20).pack(side="left")
            ctk.CTkButton(
                rf,
                text="X",
                width=30,
                height=24,
                fg_color="#a83232",
                hover_color="#802222",
                command=lambda k=kind, jj=j: self._remove_exam_item(k, jj),
            ).pack(side="right")

    def _style_total(self, lbl: ctk.CTkLabel, entries: List[ctk.CTkEntry]) -> None:
        try:
            tot = sum(parse_float(e.get()) for e in entries)
        except ValueError:
            lbl.configure(text="Total: (input tidak valid)", text_color="#e05d5d")
            return
        if abs(tot - 100.0) <= WEIGHT_TOL:
            lbl.configure(text=f"Total: {tot:.2f}% OK", text_color="#4ac26b")
        else:
            lbl.configure(text=f"Total: {tot:.2f}% (harus 100.00%)", text_color="#e05d5d")

    def _refresh_weight_totals(self) -> None:
        self._style_total(self.lbl_mw_total, list(self._mw_entries.values()))
        self._style_total(self.lbl_uts_total, self._uts_entries)
        self._style_total(self.lbl_uas_total, self._uas_entries)
        if self.draft_cfg["tasks"]:
            self._style_total(self.lbl_tasks_total, self._task_w_entries)
            self._style_total(self.lbl_task_items_total, self._task_item_entries)
        else:
            self.lbl_tasks_total.configure(text="Total: 0 tugas", text_color="gray70")
            self.lbl_task_items_total.configure(text="Total: —", text_color="gray70")

    def _select_task(self, idx: int) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Belum Valid", err)
            return
        self.selected_task_idx = idx
        self.render()

    def _add_task(self) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Belum Valid", err)
            return
        new_id = next_prefixed_id([t["id"] for t in self.draft_cfg["tasks"]], "T")
        self.draft_cfg["tasks"].append(
            {"id": new_id, "name": f"Tugas {new_id[1:]}", "weight": 0.0, "items": [{"id": "N1", "weight": 100.0}]}
        )
        self.selected_task_idx = len(self.draft_cfg["tasks"]) - 1
        self.render()

    def _remove_task(self, idx: int) -> None:
        self._pull_draft_atomic()
        self.draft_cfg["tasks"].pop(idx)
        self.selected_task_idx = max(0, min(self.selected_task_idx, len(self.draft_cfg["tasks"]) - 1))
        self.render()

    def _add_task_item(self) -> None:
        if not self.draft_cfg["tasks"]:
            return
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Belum Valid", err)
            return
        items = self.draft_cfg["tasks"][self.selected_task_idx]["items"]
        items.append({"id": next_prefixed_id([i["id"] for i in items], "N"), "weight": 0.0})
        self.render()

    def _remove_task_item(self, j: int) -> None:
        self._pull_draft_atomic()
        items = self.draft_cfg["tasks"][self.selected_task_idx]["items"]
        if len(items) <= 1:
            messagebox.showinfo("Minimal 1 Nomor", "Setiap tugas minimal memiliki 1 nomor.")
            return
        items.pop(j)
        self.render()

    def _add_exam_item(self, kind: str) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Belum Valid", err)
            return
        items = self.draft_cfg[f"{kind}_items"]
        items.append({"id": next_prefixed_id([i["id"] for i in items], "N"), "weight": 0.0})
        self.render()

    def _remove_exam_item(self, kind: str, j: int) -> None:
        self._pull_draft_atomic()
        items = self.draft_cfg[f"{kind}_items"]
        if len(items) <= 1:
            messagebox.showinfo("Minimal 1 Nomor", f"{kind.upper()} minimal memiliki 1 nomor.")
            return
        items.pop(j)
        self.render()

    def _normalize_main(self) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Tidak Valid", err)
            return
        keys = [k for k, _ in MAIN_KEYS]
        for k, w in zip(keys, normalize_weights([self.draft_cfg["main_weights"][k] for k in keys])):
            self.draft_cfg["main_weights"][k] = w
        self.render()

    def _even_tasks(self) -> None:
        self._pull_draft_atomic()
        for t, w in zip(self.draft_cfg["tasks"], even_weights(len(self.draft_cfg["tasks"]))):
            t["weight"] = w
        self.render()

    def _normalize_tasks(self) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Tidak Valid", err)
            return
        for t, w in zip(self.draft_cfg["tasks"], normalize_weights([t["weight"] for t in self.draft_cfg["tasks"]])):
            t["weight"] = w
        self.render()

    def _even_task_items(self) -> None:
        if not self.draft_cfg["tasks"]:
            return
        self._pull_draft_atomic()
        items = self.draft_cfg["tasks"][self.selected_task_idx]["items"]
        for it, w in zip(items, even_weights(len(items))):
            it["weight"] = w
        self.render()

    def _normalize_task_items(self) -> None:
        if not self.draft_cfg["tasks"]:
            return
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Tidak Valid", err)
            return
        items = self.draft_cfg["tasks"][self.selected_task_idx]["items"]
        for it, w in zip(items, normalize_weights([it["weight"] for it in items])):
            it["weight"] = w
        self.render()

    def _even_exam(self, kind: str) -> None:
        self._pull_draft_atomic()
        items = self.draft_cfg[f"{kind}_items"]
        for it, w in zip(items, even_weights(len(items))):
            it["weight"] = w
        self.render()

    def _normalize_exam(self, kind: str) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showwarning("Input Tidak Valid", err)
            return
        items = self.draft_cfg[f"{kind}_items"]
        for it, w in zip(items, normalize_weights([it["weight"] for it in items])):
            it["weight"] = w
        self.render()

    def reset_draft(self) -> None:
        self.draft_cfg = copy.deepcopy(self.app.gb.config)
        self.selected_task_idx = 0
        self.render()
        self.app.set_status("Draft Settings dikembalikan ke konfigurasi aktif.")

    def _save_settings(self) -> None:
        if err := self._pull_draft_atomic():
            messagebox.showerror("Input Tidak Valid", err)
            return
        if errs := validate_config(self.draft_cfg):
            messagebox.showerror("Konfigurasi Belum Valid", "\n- " + "\n- ".join(errs))
            return
        dropped = self.app.gb.get_dropped_columns_with_data(self.draft_cfg)
        if dropped and not messagebox.askyesno(
            "Konfirmasi Hapus Kolom",
            "Kolom berikut memiliki nilai > 0 dan akan dihapus:\n\n" + ", ".join(dropped) + "\n\nLanjutkan?",
        ):
            return
        self.app.gb.sync_schema(self.draft_cfg, clear_undo=True)
        self.app.refresh_all()
        self.app.set_status("Settings bobot diterapkan dan skema DataFrame disinkronkan.")
