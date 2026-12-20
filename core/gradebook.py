"""
Engine DataFrame, perhitungan nilai berbobot, undo, SQLite/SQL, dan audit log JSON.
"""

from __future__ import annotations

import copy
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from config import (
    BASE_DIR,
    DATABASE_DIR,
    DB_INFO_FILE,
    EPS,
    HAS_OPENPYXL,
    LOG_COLUMNS,
    MAIN_KEYS,
    MAX_UNDO,
    OUTPUT_DIR,
    default_config,
    ensure_project_dirs,
    get_raw_columns,
    sanitize_stem,
    score_to_grade,
    sha256_file,
)
from core.adjustments import apply_group_adjustment, transform_leaf_series


class GradeBook:
    """Pengelola data nilai mahasiswa berbasis Pandas DataFrame dan SQLite."""

    def __init__(self, config: Optional[dict] = None):
        ensure_project_dirs()
        self.config: dict = copy.deepcopy(config) if config else default_config()
        self.raw_df: pd.DataFrame = pd.DataFrame(columns=get_raw_columns(self.config))
        self.baseline_df: pd.DataFrame = self.raw_df.copy(deep=True)
        self.source_name: str = "dummy"
        self.logs: List[dict] = []
        self._undo_stack: List[Tuple[str, pd.DataFrame, List[dict]]] = []

    # ------------------------------------------------------------------
    # Undo stack
    # ------------------------------------------------------------------

    def push_undo(self, label: str) -> None:
        self._undo_stack.append((label, self.raw_df.copy(deep=True), copy.deepcopy(self.logs)))
        if len(self._undo_stack) > MAX_UNDO:
            self._undo_stack.pop(0)

    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    def undo(self) -> Optional[str]:
        if not self._undo_stack:
            return None
        label, prev_df, prev_logs = self._undo_stack.pop()
        self.raw_df = prev_df
        self.logs = prev_logs
        return label

    # ------------------------------------------------------------------
    # Schema & alignment
    # ------------------------------------------------------------------

    def _align_df_to_config(self, df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
        expected = get_raw_columns(cfg)
        aligned = pd.DataFrame(index=df.index)
        for col in expected:
            if col in df.columns:
                aligned[col] = df[col].copy()
            else:
                aligned[col] = "" if col in ("NIM", "Nama") else 0.0
        aligned["NIM"] = aligned["NIM"].fillna("").astype(str).str.strip()
        aligned["Nama"] = aligned["Nama"].fillna("").astype(str).str.strip()
        for col in expected:
            if col not in ("NIM", "Nama"):
                aligned[col] = (
                    pd.to_numeric(aligned[col], errors="coerce")
                    .fillna(0.0)
                    .clip(0.0, 100.0)
                    .astype(float)
                )
        return aligned.reset_index(drop=True)

    def get_dropped_columns_with_data(self, new_config: dict) -> List[str]:
        new_cols = set(get_raw_columns(new_config))
        dropped = []
        for col in self.raw_df.columns:
            if col not in ("NIM", "Nama") and col not in new_cols:
                vals = pd.to_numeric(self.raw_df[col], errors="coerce").fillna(0.0)
                if (vals > EPS).any():
                    dropped.append(col)
        return dropped

    def sync_schema(self, new_config: dict, clear_undo: bool = False) -> None:
        self.raw_df = self._align_df_to_config(self.raw_df, new_config)
        self.baseline_df = self._align_df_to_config(self.baseline_df, new_config)
        self.config = copy.deepcopy(new_config)
        if clear_undo:
            self._undo_stack.clear()

    # ------------------------------------------------------------------
    # CRUD & Dummy
    # ------------------------------------------------------------------

    def upsert_student(self, original_nim: Optional[str], row_data: dict) -> Tuple[bool, str]:
        nim = str(row_data["NIM"]).strip()
        if not nim:
            return False, "NIM tidak boleh kosong."
        cols = get_raw_columns(self.config)
        clean: dict = {"NIM": nim, "Nama": str(row_data.get("Nama", "")).strip()}
        for col in cols:
            if col in ("NIM", "Nama"):
                continue
            val = float(row_data.get(col, 0.0))
            if val < -EPS or val > 100.0 + EPS:
                return False, f"Nilai kolom {col} harus di antara 0 dan 100."
            clean[col] = round(min(100.0, max(0.0, val)), 4)

        if original_nim is None:
            if (self.raw_df["NIM"].astype(str) == nim).any():
                return False, f"NIM '{nim}' sudah terdaftar."
            self.push_undo(f"Tambah {nim}")
            new_row = pd.DataFrame([clean], columns=cols)
            self.raw_df = new_row if self.raw_df.empty else pd.concat([self.raw_df, new_row], ignore_index=True)
            self._record_log("CRUD", nim, f"Tambah mahasiswa {nim}.")
            return True, f"Mahasiswa {nim} ditambahkan."

        matches = self.raw_df.index[self.raw_df["NIM"].astype(str) == str(original_nim)]
        if len(matches) == 0:
            return False, f"Mahasiswa {original_nim} tidak ditemukan."
        if nim != original_nim and (self.raw_df["NIM"].astype(str) == nim).any():
            return False, f"NIM baru '{nim}' sudah digunakan baris lain."
        self.push_undo(f"Edit {original_nim}")
        idx = matches[0]
        for col in cols:
            self.raw_df.loc[idx, col] = clean[col]
        self._record_log("CRUD", nim, f"Edit data mahasiswa {original_nim} -> {nim}.")
        return True, f"Data {nim} diperbarui."

    def delete_student(self, nim: str) -> Tuple[bool, str]:
        matches = self.raw_df.index[self.raw_df["NIM"].astype(str) == str(nim)]
        if len(matches) == 0:
            return False, f"NIM {nim} tidak ditemukan."
        self.push_undo(f"Hapus {nim}")
        self.raw_df = self.raw_df.drop(index=matches).reset_index(drop=True)
        self._record_log("CRUD", str(nim), f"Hapus mahasiswa {nim}.")
        return True, f"Mahasiswa {nim} dihapus."

    def clear_all_rows(self) -> None:
        self.push_undo("Kosongkan data")
        self.raw_df = pd.DataFrame(columns=get_raw_columns(self.config))
        self._record_log("CRUD", "ALL", "Kosongkan seluruh baris mahasiswa.")

    def seed_dummy(self, n: int = 15, seed: int = 42) -> None:
        rng = np.random.default_rng(seed)
        self.push_undo("Generate data dummy")
        cols = get_raw_columns(self.config)
        names = [
            "Andi Pratama", "Budi Santoso", "Citra Lestari", "Dimas Wijaya",
            "Eka Putri", "Fajar Nugroho", "Gita Permata", "Hendra Saputra",
            "Intan Sari", "Joko Susilo", "Kartika Dewi", "Lukman Hakim",
            "Mira Azzahra", "Naufal Rizky", "Olivia Tan",
        ]
        rows = []
        for i in range(n):
            row: dict = {"NIM": f"245090400111{i + 1:03d}", "Nama": names[i % len(names)]}
            for col in cols:
                if col in ("NIM", "Nama"):
                    continue
                if col == "Kehadiran":
                    row[col] = float(rng.integers(68, 97))
                elif col == "Keaktifan":
                    row[col] = float(rng.integers(52, 95))
                else:
                    row[col] = float(np.round(rng.uniform(45.0, 94.0), 1))
            rows.append(row)
        self.raw_df = pd.DataFrame(rows, columns=cols)
        self.baseline_df = self.raw_df.copy(deep=True)
        self.source_name = "dummy"

    # ------------------------------------------------------------------
    # Perhitungan Nilai Akhir & Adjust Kolom
    # ------------------------------------------------------------------

    def compute_summary_df(self) -> pd.DataFrame:
        cfg, df = self.config, self.raw_df
        if df.empty:
            cols = (
                ["NIM", "Nama", "Kehadiran"]
                + [t["id"] for t in cfg["tasks"]]
                + ["Tugas", "UTS", "UAS", "Keaktifan", "Nilai_Akhir", "Grade"]
            )
            return pd.DataFrame(columns=cols)

        out = pd.DataFrame({
            "NIM": df["NIM"].astype(str),
            "Nama": df["Nama"].astype(str),
            "Kehadiran": df["Kehadiran"].astype(float).round(2),
        })

        task_total = pd.Series(0.0, index=df.index, dtype=float)
        for t in cfg["tasks"]:
            t_score = pd.Series(0.0, index=df.index, dtype=float)
            for it in t["items"]:
                t_score += (float(it["weight"]) / 100.0) * df[f"{t['id']}_{it['id']}"].astype(float)
            out[t["id"]] = t_score.clip(0.0, 100.0).round(2)
            task_total += (float(t["weight"]) / 100.0) * t_score
        if sum(float(t["weight"]) for t in cfg["tasks"]) <= EPS:
            task_total[:] = 0.0
        out["Tugas"] = task_total.clip(0.0, 100.0).round(2)

        uts_score = pd.Series(0.0, index=df.index, dtype=float)
        for it in cfg["uts_items"]:
            uts_score += (float(it["weight"]) / 100.0) * df[f"UTS_{it['id']}"].astype(float)
        out["UTS"] = uts_score.clip(0.0, 100.0).round(2)

        uas_score = pd.Series(0.0, index=df.index, dtype=float)
        for it in cfg["uas_items"]:
            uas_score += (float(it["weight"]) / 100.0) * df[f"UAS_{it['id']}"].astype(float)
        out["UAS"] = uas_score.clip(0.0, 100.0).round(2)

        out["Keaktifan"] = df["Keaktifan"].astype(float).round(2)

        mw = cfg["main_weights"]
        final = (
            (float(mw["kehadiran"]) / 100.0) * df["Kehadiran"].astype(float)
            + (float(mw["tugas"]) / 100.0) * task_total
            + (float(mw["uts"]) / 100.0) * uts_score
            + (float(mw["uas"]) / 100.0) * uas_score
            + (float(mw["keaktifan"]) / 100.0) * df["Keaktifan"].astype(float)
        )
        out["Nilai_Akhir"] = final.clip(0.0, 100.0).round(2)
        out["Grade"] = out["Nilai_Akhir"].apply(score_to_grade)
        return out

    def preview_adjustment(
        self,
        target_cols: List[str],
        delta: float = 0.0,
        clamp: bool = False,
        method: str = "delta",
        params: Optional[dict] = None,
    ) -> dict:
        empty_res = {
            "ok": False, "reason": "Data kosong atau kolom tidak valid.",
            "cur_min": 0.0, "cur_max": 0.0, "cur_mean": 0.0,
            "safe_min": 0.0, "safe_max": 0.0,
            "after_min": 0.0, "after_max": 0.0, "after_mean": 0.0,
            "violations": [], "solved": {}, "oob_low": 0, "oob_high": 0,
        }
        if self.raw_df.empty or not target_cols:
            return empty_res
        allowed_cols = set(get_raw_columns(self.config)) - {"NIM", "Nama"}
        if not set(target_cols).issubset(allowed_cols):
            empty_res["reason"] = "Hanya kolom komponen leaf (Kehadiran, Keaktifan, T*_N*, UTS_N*, UAS_N*) yang boleh diubah."
            return empty_res

        resolved_params = dict(params) if params is not None else {"delta": delta}
        vals = self.raw_df[target_cols].astype(float)
        cur_min, cur_max, cur_mean = float(vals.min().min()), float(vals.max().max()), float(vals.values.mean())
        safe_min, safe_max = -cur_min, 100.0 - cur_max

        if method == "delta":
            d_val = float(resolved_params.get("delta", delta))
            after_all = vals + d_val
            violations: List[Tuple[str, str, float, float, str]] = []
            for col in target_cols:
                ac = after_all[col]
                for idx in self.raw_df.index[ac < -EPS]:
                    violations.append((str(self.raw_df.loc[idx, "NIM"]), col, float(vals.loc[idx, col]), float(ac.loc[idx]), "< 0"))
                for idx in self.raw_df.index[ac > 100.0 + EPS]:
                    violations.append((str(self.raw_df.loc[idx, "NIM"]), col, float(vals.loc[idx, col]), float(ac.loc[idx]), "> 100"))
            applied = after_all.clip(0.0, 100.0) if clamp else after_all
            oob_low = sum(1 for v in violations if v[4] == "< 0")
            oob_high = sum(1 for v in violations if v[4] == "> 100")
            ok = clamp or not violations
            reason = "" if ok else (
                f"Ditolak: {len(violations)} sel keluar dari [0, 100]. "
                f"Batas delta aman: {safe_min:+.2f} s/d {safe_max:+.2f}."
            )
            return {
                "ok": ok, "reason": reason,
                "cur_min": cur_min, "cur_max": cur_max, "cur_mean": cur_mean,
                "safe_min": safe_min, "safe_max": safe_max,
                "after_min": float(applied.min().min()), "after_max": float(applied.max().max()),
                "after_mean": float(applied.values.mean()),
                "violations": violations, "solved": {},
                "oob_low": oob_low, "oob_high": oob_high,
            }

        after_cols = {}
        solved_all: dict = {}
        oob_low_total, oob_high_total = 0, 0
        violations = []
        try:
            for col in target_cols:
                out_s, meta = transform_leaf_series(self.raw_df[col], method, resolved_params, boundary="clamp")
                after_cols[col] = out_s
                if meta.get("solved"):
                    solved_all[col] = meta["solved"]
                oob_low_total += int(meta.get("clipped_low", 0))
                oob_high_total += int(meta.get("clipped_high", 0))
                if meta.get("clipped_low", 0) > 0:
                    for idx in self.raw_df.index[out_s <= 0.0 + EPS]:
                        if float(vals.loc[idx, col]) > 0.0:
                            violations.append((str(self.raw_df.loc[idx, "NIM"]), col, float(vals.loc[idx, col]), 0.0, "< 0"))
                if meta.get("clipped_high", 0) > 0:
                    for idx in self.raw_df.index[out_s >= 100.0 - EPS]:
                        if float(vals.loc[idx, col]) < 100.0:
                            violations.append((str(self.raw_df.loc[idx, "NIM"]), col, float(vals.loc[idx, col]), 100.0, "> 100"))
        except ValueError as exc:
            empty_res.update({
                "reason": str(exc), "cur_min": cur_min, "cur_max": cur_max, "cur_mean": cur_mean,
                "safe_min": safe_min, "safe_max": safe_max,
            })
            return empty_res

        after_df = pd.DataFrame(after_cols, index=self.raw_df.index)
        has_oob = (oob_low_total > 0 or oob_high_total > 0)
        ok = clamp or not has_oob
        reason = "" if ok else f"Strict mode ditolak: {oob_low_total} sel < 0, {oob_high_total} sel > 100."
        return {
            "ok": ok, "reason": reason,
            "cur_min": cur_min, "cur_max": cur_max, "cur_mean": cur_mean,
            "safe_min": safe_min, "safe_max": safe_max,
            "after_min": float(after_df.min().min()), "after_max": float(after_df.max().max()),
            "after_mean": float(after_df.values.mean()),
            "violations": violations, "solved": solved_all,
            "oob_low": oob_low_total, "oob_high": oob_high_total,
        }

    def apply_adjustment(
        self,
        target_label: str,
        target_cols: List[str],
        delta: float = 0.0,
        clamp: bool = False,
        method: str = "delta",
        params: Optional[dict] = None,
    ) -> Tuple[bool, str]:
        resolved_params = dict(params) if params is not None else {"delta": delta}
        if method == "delta" and abs(float(resolved_params.get("delta", delta))) <= EPS:
            return False, "Delta = 0, tidak ada perubahan."
        info = self.preview_adjustment(target_cols, delta=delta, clamp=clamp, method=method, params=resolved_params)
        if not info["ok"]:
            return False, info["reason"]

        boundary = "clamp" if clamp else "strict"
        try:
            new_df, audit = apply_group_adjustment(
                self.raw_df, target_cols, method=method, params=resolved_params, boundary=boundary
            )
        except ValueError as exc:
            return False, str(exc)

        label_tag = f"{method}" if method != "delta" else f"{float(resolved_params.get('delta', delta)):+.2f}"
        self.push_undo(f"Adjust {target_label} ({label_tag})")
        self.raw_df = new_df

        new_vals = self.raw_df[target_cols].astype(float)
        mode_str = "Clamp [0,100]" if clamp else "Strict"
        clamped_cnt = (info["oob_low"] + info["oob_high"]) if clamp else 0
        extra = f" ({clamped_cnt} sel di-clamp)" if clamped_cnt else ""
        delta_logged = float(resolved_params.get("delta", 0.0)) if method == "delta" else round(info["after_mean"] - info["cur_mean"], 4)
        solved_note = f" | solved={audit['columns'][target_cols[0]].get('solved')}" if target_cols and audit["columns"][target_cols[0]].get("solved") else ""
        self._record_log(
            source=f"Adjust ({method})",
            target=target_label,
            detail=f"Metode {method} pada {target_label} [{mode_str}]{extra}{solved_note}.",
            delta=delta_logged,
            mode=mode_str,
            cols_count=len(target_cols),
            before_range=f"{info['cur_min']:.2f} - {info['cur_max']:.2f}",
            after_range=f"{float(new_vals.min().min()):.2f} - {float(new_vals.max().max()):.2f}",
            clamped_cells=clamped_cnt,
        )
        return True, f"Berhasil menerapkan '{method}' ke '{target_label}' [{mode_str}]{extra}."

    # ------------------------------------------------------------------
    # Audit Log JSON (data/output/log_[nama_csv].json)
    # ------------------------------------------------------------------

    def get_log_json_path(self, csv_stem: Optional[str] = None) -> Path:
        ensure_project_dirs()
        stem = sanitize_stem(csv_stem if csv_stem is not None else self.source_name)
        return OUTPUT_DIR / f"log_{stem}.json"

    def write_log_json(self, csv_stem: Optional[str] = None) -> Path:
        """Tulis/sinkronkan seluruh riwayat perubahan ke data/output/log_[nama_file_csv].json."""
        log_path = self.get_log_json_path(csv_stem)
        stem = sanitize_stem(csv_stem if csv_stem is not None else self.source_name)
        by_source: Dict[str, int] = {}
        for item in self.logs:
            src = str(item.get("source", "Unknown"))
            by_source[src] = by_source.get(src, 0) + 1

        payload = {
            "csv_file": f"{stem}.csv",
            "log_file": log_path.relative_to(BASE_DIR).as_posix(),
            "source_name": self.source_name,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_logs": len(self.logs),
            "summary_by_source": by_source,
            "logs": self.logs,
        }
        log_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return log_path

    def _record_log(
        self,
        source: str,
        target: str,
        detail: str,
        delta: float = 0.0,
        mode: str = "-",
        cols_count: int = 0,
        before_range: str = "-",
        after_range: str = "-",
        clamped_cells: int = 0,
        extra_csv_stem: Optional[str] = None,
    ) -> None:
        entry = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": source,
            "target": target,
            "delta": round(float(delta), 4),
            "mode": mode,
            "cols_count": int(cols_count),
            "before_range": before_range,
            "after_range": after_range,
            "clamped_cells": int(clamped_cells),
            "detail": detail,
        }
        self.logs.append(entry)
        self.write_log_json(self.source_name)
        if extra_csv_stem and sanitize_stem(extra_csv_stem) != sanitize_stem(self.source_name):
            self.write_log_json(extra_csv_stem)

    def _load_existing_log_json(self, csv_stem: str) -> None:
        log_path = self.get_log_json_path(csv_stem)
        if not log_path.exists():
            return
        try:
            data = json.loads(log_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("logs"), list):
                existing = data["logs"]
                seen = {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in existing}
                for item in self.logs:
                    sig = json.dumps(item, sort_keys=True, ensure_ascii=False)
                    if sig not in seen:
                        existing.append(item)
                        seen.add(sig)
                self.logs = existing
        except Exception:
            pass

    # ------------------------------------------------------------------
    # SQLite (.db), SQL Dump (.sql), CSV, dan Excel
    # ------------------------------------------------------------------

    def _resolve_db_path(self, path: str, ext: str) -> Path:
        ensure_project_dirs()
        ext_norm = ext if ext.startswith(".") else f".{ext}"
        p = Path(path)
        if not p.is_absolute() and p.parent == Path("."):
            p = DATABASE_DIR / f"{sanitize_stem(p.name)}{ext_norm}"
        elif p.suffix.lower() != ext_norm:
            p = p.with_suffix(ext_norm)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def update_database_info_json(self) -> Path:
        """Pindai semua .db & .sql di data/database/ dan tulis database_info.json."""
        ensure_project_dirs()
        db_files = sorted(DATABASE_DIR.glob("*.db"), key=lambda p: p.name.lower())
        sql_files = sorted(DATABASE_DIR.glob("*.sql"), key=lambda p: p.name.lower())
        db_stems = {p.stem for p in db_files}
        sql_stems = {p.stem for p in sql_files}
        entries: List[dict] = []

        for p in db_files:
            st = p.stat()
            item: dict = {
                "filename": p.name,
                "relative_path": p.relative_to(BASE_DIR).as_posix(),
                "type": "sqlite_db",
                "size_bytes": st.st_size,
                "sha256": sha256_file(p),
                "modified_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "paired_file": f"{p.stem}.sql" if p.stem in sql_stems else None,
                "tables": {},
                "config_summary": None,
                "error": None,
            }
            try:
                with sqlite3.connect(str(p)) as conn:
                    tbls = [
                        r[0]
                        for r in conn.execute(
                            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                        ).fetchall()
                        if not r[0].startswith("sqlite_")
                    ]
                    for tbl in tbls:
                        cols = [
                            {"name": c[1], "type": c[2], "pk": bool(c[5])}
                            for c in conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()
                        ]
                        cnt = int(conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0])
                        item["tables"][tbl] = {"row_count": cnt, "columns": cols}
                    if "app_config" in tbls:
                        row = conn.execute("SELECT value FROM app_config WHERE key='config'").fetchone()
                        if row:
                            cfg = json.loads(row[0])
                            item["config_summary"] = {
                                "main_weights": cfg.get("main_weights", {}),
                                "task_count": len(cfg.get("tasks", [])),
                                "uts_items": len(cfg.get("uts_items", [])),
                                "uas_items": len(cfg.get("uas_items", [])),
                            }
            except Exception as exc:
                item["error"] = str(exc)
            entries.append(item)

        for p in sql_files:
            st = p.stat()
            item = {
                "filename": p.name,
                "relative_path": p.relative_to(BASE_DIR).as_posix(),
                "type": "sql_dump",
                "size_bytes": st.st_size,
                "sha256": sha256_file(p),
                "modified_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "paired_file": f"{p.stem}.db" if p.stem in db_stems else None,
                "line_count": 0,
                "statement_counts": {},
                "detected_tables": [],
                "error": None,
            }
            try:
                text = p.read_text(encoding="utf-8")
                item["line_count"] = len(text.splitlines())
                item["statement_counts"] = {
                    "CREATE_TABLE": len(re.findall(r"\bCREATE\s+TABLE\b", text, flags=re.IGNORECASE)),
                    "INSERT_INTO": len(re.findall(r"\bINSERT\s+INTO\b", text, flags=re.IGNORECASE)),
                    "DROP_TABLE": len(re.findall(r"\bDROP\s+TABLE\b", text, flags=re.IGNORECASE)),
                }
                item["detected_tables"] = sorted(
                    set(
                        re.findall(
                            r'\bCREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+[`"\[]?([A-Za-z0-9_]+)[`"\]]?',
                            text,
                            flags=re.IGNORECASE,
                        )
                    )
                )
            except Exception as exc:
                item["error"] = str(exc)
            entries.append(item)

        manifest = {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "database_directory": DATABASE_DIR.relative_to(BASE_DIR).as_posix(),
            "active_source_name": self.source_name,
            "total_db_files": len(db_files),
            "total_sql_files": len(sql_files),
            "files": entries,
        }
        DB_INFO_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return DB_INFO_FILE

    def save_sqlite(self, path: str) -> Path:
        target = self._resolve_db_path(path, ".db")
        rel = target.relative_to(BASE_DIR).as_posix() if target.is_relative_to(BASE_DIR) else str(target)
        self._record_log("Save DB", target.name, f"Simpan SQLite ke {rel}.")
        with sqlite3.connect(str(target)) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS app_config (key TEXT PRIMARY KEY, value TEXT)")
            conn.execute(
                "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
                ("config", json.dumps(self.config, ensure_ascii=False)),
            )
            conn.execute(
                "INSERT OR REPLACE INTO app_config (key, value) VALUES (?, ?)",
                ("source_name", self.source_name),
            )
            self.raw_df.to_sql("students_scores", conn, if_exists="replace", index=False)
            self.baseline_df.to_sql("baseline_scores", conn, if_exists="replace", index=False)
            self.compute_summary_df().to_sql("summary_scores", conn, if_exists="replace", index=False)
            pd.DataFrame(self.logs, columns=LOG_COLUMNS).to_sql("adjustment_logs", conn, if_exists="replace", index=False)
            conn.commit()
        self.update_database_info_json()
        return target

    def load_sqlite(self, path: str) -> Path:
        target = Path(path)
        if not target.is_absolute() and not target.exists():
            candidate = DATABASE_DIR / target.name
            if candidate.exists():
                target = candidate
        with sqlite3.connect(str(target)) as conn:
            row = conn.execute("SELECT value FROM app_config WHERE key = 'config'").fetchone()
            if not row:
                raise ValueError("Tabel 'app_config' tidak ditemukan atau tidak valid.")
            cfg = json.loads(row[0])
            src_row = conn.execute("SELECT value FROM app_config WHERE key = 'source_name'").fetchone()
            src_name = src_row[0] if src_row else target.stem
            raw_df = pd.read_sql_query("SELECT * FROM students_scores", conn)
            try:
                base_df = pd.read_sql_query("SELECT * FROM baseline_scores", conn)
            except Exception:
                base_df = raw_df.copy(deep=True)
            try:
                logs_df = pd.read_sql_query("SELECT * FROM adjustment_logs", conn)
                for c in LOG_COLUMNS:
                    if c not in logs_df.columns:
                        logs_df[c] = "" if c not in ("delta", "cols_count", "clamped_cells") else 0
                logs = logs_df[LOG_COLUMNS].to_dict(orient="records")
            except Exception:
                logs = []
        self.raw_df = self._align_df_to_config(raw_df, cfg)
        self.baseline_df = self._align_df_to_config(base_df, cfg)
        self.config = copy.deepcopy(cfg)
        self.source_name = sanitize_stem(src_name)
        self.logs = logs
        self._undo_stack.clear()
        rel = target.relative_to(BASE_DIR).as_posix() if target.is_relative_to(BASE_DIR) else str(target)
        self._record_log("Load DB", target.name, f"Muat SQLite dari {rel}.")
        self.update_database_info_json()
        return target

    def export_sql(self, path: str) -> Path:
        """Ekspor dump SQL (DDL + DML) ke data/database/ dan perbarui database_info.json."""
        target = self._resolve_db_path(path, ".sql")
        rel = target.relative_to(BASE_DIR).as_posix() if target.is_relative_to(BASE_DIR) else str(target)
        self._record_log("Export SQL", target.name, f"Ekspor dump SQL ke {rel}.")
        with sqlite3.connect(":memory:") as mem:
            mem.execute("CREATE TABLE app_config (key TEXT PRIMARY KEY, value TEXT)")
            mem.execute(
                "INSERT INTO app_config (key, value) VALUES (?, ?)",
                ("config", json.dumps(self.config, ensure_ascii=False)),
            )
            mem.execute(
                "INSERT INTO app_config (key, value) VALUES (?, ?)",
                ("source_name", self.source_name),
            )
            self.raw_df.to_sql("students_scores", mem, if_exists="replace", index=False)
            self.baseline_df.to_sql("baseline_scores", mem, if_exists="replace", index=False)
            self.compute_summary_df().to_sql("summary_scores", mem, if_exists="replace", index=False)
            pd.DataFrame(self.logs, columns=LOG_COLUMNS).to_sql("adjustment_logs", mem, if_exists="replace", index=False)
            header = f"-- SQL Dump Sistem Bobot Nilai ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})\n"
            target.write_text(header + "\n".join(mem.iterdump()) + "\n", encoding="utf-8")
        self.update_database_info_json()
        return target

    def import_sql(self, path: str, save_paired_db: bool = True) -> Path:
        """Impor dump .sql dari data/database/ dan opsional simpan pasangan .db."""
        target = Path(path)
        if not target.is_absolute() and not target.exists():
            candidate = DATABASE_DIR / target.name
            if candidate.exists():
                target = candidate
        script = target.read_text(encoding="utf-8")
        with sqlite3.connect(":memory:") as mem:
            mem.executescript(script)
            row = mem.execute("SELECT value FROM app_config WHERE key = 'config'").fetchone()
            if not row:
                raise ValueError("Script SQL tidak memuat tabel 'app_config' yang valid.")
            cfg = json.loads(row[0])
            src_row = mem.execute("SELECT value FROM app_config WHERE key = 'source_name'").fetchone()
            src_name = src_row[0] if src_row else target.stem
            raw_df = pd.read_sql_query("SELECT * FROM students_scores", mem)
            try:
                base_df = pd.read_sql_query("SELECT * FROM baseline_scores", mem)
            except Exception:
                base_df = raw_df.copy(deep=True)
            try:
                logs_df = pd.read_sql_query("SELECT * FROM adjustment_logs", mem)
                for c in LOG_COLUMNS:
                    if c not in logs_df.columns:
                        logs_df[c] = "" if c not in ("delta", "cols_count", "clamped_cells") else 0
                logs = logs_df[LOG_COLUMNS].to_dict(orient="records")
            except Exception:
                logs = []
        self.raw_df = self._align_df_to_config(raw_df, cfg)
        self.baseline_df = self._align_df_to_config(base_df, cfg)
        self.config = copy.deepcopy(cfg)
        self.source_name = sanitize_stem(src_name)
        self.logs = logs
        self._undo_stack.clear()
        if save_paired_db:
            self.save_sqlite(f"{target.stem}.db")
        else:
            rel = target.relative_to(BASE_DIR).as_posix() if target.is_relative_to(BASE_DIR) else str(target)
            self._record_log("Import SQL", target.name, f"Impor SQL dari {rel}.")
            self.update_database_info_json()
        return target

    def export_csv(self, path: str, mode: str = "summary") -> None:
        df = self.compute_summary_df() if mode == "summary" else self.raw_df
        df.to_csv(path, index=False, encoding="utf-8-sig")
        self._record_log("Export CSV", os.path.basename(path), f"Ekspor CSV ({mode}) ke {path}.")

    def export_excel(self, path: str) -> None:
        if not HAS_OPENPYXL:
            raise RuntimeError("Modul 'openpyxl' belum terpasang. Jalankan: pip install openpyxl")
        weights_rows = [
            {"Level": "Utama", "Komponen": label, "Bobot_%": self.config["main_weights"][k]}
            for k, label in MAIN_KEYS
        ]
        for t in self.config["tasks"]:
            weights_rows.append({"Level": "Tugas", "Komponen": f"{t['id']} ({t['name']})", "Bobot_%": t["weight"]})
            for it in t["items"]:
                weights_rows.append({"Level": f"Nomor {t['id']}", "Komponen": f"{t['id']}_{it['id']}", "Bobot_%": it["weight"]})
        for key, label in (("uts", "UTS"), ("uas", "UAS")):
            for it in self.config[f"{key}_items"]:
                weights_rows.append({"Level": f"Nomor {label}", "Komponen": f"{label}_{it['id']}", "Bobot_%": it["weight"]})

        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            self.compute_summary_df().to_excel(writer, sheet_name="Ringkasan", index=False)
            self.raw_df.to_excel(writer, sheet_name="Detail_Skor", index=False)
            pd.DataFrame(weights_rows).to_excel(writer, sheet_name="Konfigurasi_Bobot", index=False)
            pd.DataFrame(self.logs, columns=LOG_COLUMNS).to_excel(writer, sheet_name="Log_Adjust", index=False)
        self._record_log("Export Excel", os.path.basename(path), f"Ekspor Excel 4 sheet ke {path}.")

    def import_tabular(self, path: str) -> Tuple[int, int]:
        if path.lower().endswith(".csv"):
            imp = pd.read_csv(path, dtype={"NIM": str, "Nama": str})
        else:
            if not HAS_OPENPYXL:
                raise RuntimeError("Modul 'openpyxl' belum terpasang. Jalankan: pip install openpyxl")
            imp = pd.read_excel(path, dtype={"NIM": str, "Nama": str})
        if "NIM" not in imp.columns:
            raise ValueError("File harus memiliki kolom 'NIM'.")

        imp = imp[imp["NIM"].fillna("").astype(str).str.strip() != ""].reset_index(drop=True)
        expected = get_raw_columns(self.config)
        new_df = pd.DataFrame({
            "NIM": imp["NIM"].astype(str).str.strip(),
            "Nama": imp["Nama"].fillna("").astype(str).str.strip() if "Nama" in imp.columns else "",
        })
        adjusted = 0
        for col in expected:
            if col in ("NIM", "Nama"):
                continue
            if col in imp.columns:
                num = pd.to_numeric(imp[col], errors="coerce")
                adjusted += int((num.isna() | (num < 0.0) | (num > 100.0)).sum())
                new_df[col] = num.fillna(0.0).clip(0.0, 100.0).astype(float)
            else:
                new_df[col] = 0.0
                adjusted += len(new_df)

        self.push_undo(f"Impor {os.path.basename(path)}")
        self.raw_df = new_df.drop_duplicates(subset=["NIM"], keep="last").reset_index(drop=True)[expected]
        self.baseline_df = self.raw_df.copy(deep=True)
        self.source_name = sanitize_stem(os.path.basename(path))
        self._load_existing_log_json(self.source_name)
        self._record_log(
            "Import",
            os.path.basename(path),
            f"Impor {len(self.raw_df)} baris dari {os.path.basename(path)} ({adjusted} sel disesuaikan).",
        )
        return len(self.raw_df), adjusted
