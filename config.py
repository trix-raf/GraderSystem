"""
Konfigurasi global, konstanta, path proyek, dan utilitas validasi skema bobot.
"""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import openpyxl  # noqa: F401
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

EPS = 1e-6
WEIGHT_TOL = 1e-2  # Toleransi 0.01% untuk pembulatan (mis. 33.33 + 33.33 + 33.34)
MAX_UNDO = 30

# Skala nilai huruf (bisa disesuaikan sesuai aturan prodi/fakultas)
GRADE_SCALE: List[Tuple[float, str]] = [
    (80.0, "A"),
    (75.0, "B+"),
    (69.0, "B"),
    (60.0, "C+"),
    (55.0, "C"),
    (50.0, "D+"),
    (44.0, "D"),
    (0.0, "E"),
]

MAIN_KEYS: List[Tuple[str, str]] = [
    ("kehadiran", "Kehadiran (a1 %)"),
    ("tugas", "Tugas (a2 %)"),
    ("uts", "UTS (a3 %)"),
    ("uas", "UAS (a4 %)"),
    ("keaktifan", "Keaktifan (a5 %)"),
]

LOG_COLUMNS: List[str] = [
    "timestamp",
    "source",
    "target",
    "delta",
    "mode",
    "cols_count",
    "before_range",
    "after_range",
    "clamped_cells",
    "detail",
]

BASE_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = BASE_DIR / "data"
RAW_DIR: Path = DATA_DIR / "raw"
INPUT_DIR: Path = DATA_DIR / "input"
OUTPUT_DIR: Path = DATA_DIR / "output"
DATABASE_DIR: Path = DATA_DIR / "database"
MANUAL_DIR: Path = BASE_DIR / "manual"
DB_INFO_FILE: Path = DATABASE_DIR / "database_info.json"


def ensure_project_dirs() -> None:
    """Pastikan folder data/raw, data/input, data/output, data/database, dan manual tersedia."""
    for folder in (RAW_DIR, INPUT_DIR, OUTPUT_DIR, DATABASE_DIR, MANUAL_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def sanitize_stem(name: str) -> str:
    """Ambil nama dasar file yang aman untuk nama file Windows/Linux."""
    raw = str(name or "").strip()
    if not raw:
        return "session"
    p = Path(raw)
    stem = p.stem if p.suffix.lower() in (".csv", ".xlsx", ".xls", ".db", ".sql", ".json") else p.name
    stem = re.sub(r'[<>:"/\\|?*]+', "_", stem).strip(" .")
    return stem or "session"


def sha256_file(path: Path) -> str:
    """Hitung checksum SHA-256 sebuah file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def list_database_files(exts: Tuple[str, ...] = (".db", ".sql")) -> List[str]:
    """Kembalikan daftar file .db / .sql di data/database/."""
    ensure_project_dirs()
    return [
        p.name
        for p in sorted(DATABASE_DIR.iterdir(), key=lambda x: x.name.lower())
        if p.is_file() and p.suffix.lower() in exts
    ]


def parse_float(raw: str, label: str = "Nilai") -> float:
    """Parse string angka (mendukung koma/titik) menjadi float hingga."""
    txt = str(raw).strip().replace(",", ".")
    if not txt:
        raise ValueError(f"{label} tidak boleh kosong.")
    try:
        val = float(txt)
    except ValueError as exc:
        raise ValueError(f"{label} ('{raw}') bukan angka valid.") from exc
    if not math.isfinite(val):
        raise ValueError(f"{label} harus berupa angka hingga.")
    return val


def score_to_grade(score: float) -> str:
    """Konversi skor numerik [0, 100] ke nilai huruf berdasarkan GRADE_SCALE."""
    for threshold, letter in GRADE_SCALE:
        if score >= threshold - EPS:
            return letter
    return "E"


def even_weights(n: int) -> List[float]:
    """Bagi bobot 100% secara merata ke n item."""
    if n <= 0:
        return []
    base = round(100.0 / n, 2)
    ws = [base] * n
    ws[-1] = round(100.0 - sum(ws[:-1]), 2)
    return ws


def normalize_weights(ws: List[float]) -> List[float]:
    """Normalisasi daftar bobot agar berjumlah tepat 100.00%."""
    if not ws:
        return []
    clamped = [max(0.0, float(w)) for w in ws]
    total = sum(clamped)
    if total <= EPS:
        return even_weights(len(ws))
    norm = [round(w / total * 100.0, 2) for w in clamped]
    norm[-1] = round(100.0 - sum(norm[:-1]), 2)
    return norm


def next_prefixed_id(existing_ids: List[str], prefix: str) -> str:
    """Hasilkan ID berawalan prefix dengan nomor urut berikutnya (mis. T1 -> T2)."""
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    max_num = max((int(m.group(1)) for eid in existing_ids if (m := pattern.match(eid))), default=0)
    return f"{prefix}{max_num + 1}"


def default_config() -> dict:
    """Konfigurasi bobot hierarkis bawaan."""
    return {
        "main_weights": {
            "kehadiran": 10.0,
            "tugas": 25.0,
            "uts": 25.0,
            "uas": 30.0,
            "keaktifan": 10.0,
        },
        "tasks": [
            {
                "id": "T1",
                "name": "Tugas 1",
                "weight": 50.0,
                "items": [{"id": "N1", "weight": 40.0}, {"id": "N2", "weight": 60.0}],
            },
            {
                "id": "T2",
                "name": "Tugas 2",
                "weight": 50.0,
                "items": [{"id": "N1", "weight": 50.0}, {"id": "N2", "weight": 50.0}],
            },
        ],
        "uts_items": [
            {"id": "N1", "weight": 30.0},
            {"id": "N2", "weight": 30.0},
            {"id": "N3", "weight": 40.0},
        ],
        "uas_items": [
            {"id": "N1", "weight": 25.0},
            {"id": "N2", "weight": 25.0},
            {"id": "N3", "weight": 50.0},
        ],
    }


def validate_config(cfg: dict) -> List[str]:
    """Validasi konsistensi bobot di setiap level hierarki (masing-masing = 100%)."""
    errors: List[str] = []
    mw = cfg["main_weights"]
    for key, label in MAIN_KEYS:
        val = float(mw.get(key, 0.0))
        if val < -EPS or val > 100.0 + EPS:
            errors.append(f"Bobot {label} harus berada pada [0, 100].")

    s_main = sum(float(mw.get(k, 0.0)) for k, _ in MAIN_KEYS)
    if abs(s_main - 100.0) > WEIGHT_TOL:
        errors.append(f"Total bobot utama (sigma a_i) = {s_main:.2f}% (harus 100.00%).")

    tasks = cfg.get("tasks", [])
    if float(mw.get("tugas", 0.0)) > EPS:
        if not tasks:
            errors.append("Bobot Tugas > 0%, sehingga minimal harus ada 1 Tugas.")
        else:
            s_tasks = sum(float(t["weight"]) for t in tasks)
            if abs(s_tasks - 100.0) > WEIGHT_TOL:
                errors.append(f"Total bobot antar Tugas = {s_tasks:.2f}% (harus 100.00%).")
            for t in tasks:
                tw = float(t["weight"])
                if tw < -EPS or tw > 100.0 + EPS:
                    errors.append(f"Bobot {t['name']} ({t['id']}) harus di [0, 100].")
                items = t.get("items", [])
                if not items:
                    errors.append(f"{t['name']} ({t['id']}) minimal harus punya 1 nomor.")
                else:
                    s_items = sum(float(it["weight"]) for it in items)
                    if abs(s_items - 100.0) > WEIGHT_TOL:
                        errors.append(f"Total bobot nomor {t['id']} = {s_items:.2f}% (harus 100.00%).")
                    for it in items:
                        iw = float(it["weight"])
                        if iw < -EPS or iw > 100.0 + EPS:
                            errors.append(f"Bobot {t['id']}_{it['id']} harus di [0, 100].")

    for key, label in (("uts", "UTS"), ("uas", "UAS")):
        items = cfg.get(f"{key}_items", [])
        if float(mw.get(key, 0.0)) > EPS:
            if not items:
                errors.append(f"Bobot {label} > 0%, sehingga minimal harus ada 1 nomor.")
            else:
                s_items = sum(float(it["weight"]) for it in items)
                if abs(s_items - 100.0) > WEIGHT_TOL:
                    errors.append(f"Total bobot nomor {label} = {s_items:.2f}% (harus 100.00%).")
                for it in items:
                    iw = float(it["weight"])
                    if iw < -EPS or iw > 100.0 + EPS:
                        errors.append(f"Bobot {label}_{it['id']} harus di [0, 100].")
    return errors


def get_raw_columns(cfg: dict) -> List[str]:
    """Kembalikan daftar kolom mentah sesuai konfigurasi bobot aktif."""
    cols = ["NIM", "Nama", "Kehadiran", "Keaktifan"]
    for t in cfg["tasks"]:
        cols.extend(f"{t['id']}_{it['id']}" for it in t["items"])
    cols.extend(f"UTS_{it['id']}" for it in cfg["uts_items"])
    cols.extend(f"UAS_{it['id']}" for it in cfg["uas_items"])
    return cols


def get_adjustable_targets(cfg: dict) -> Dict[str, List[str]]:
    """
    Mengembalikan target kolom komponen (leaf) yang boleh disesuaikan (+-delta).
    """
    targets: Dict[str, List[str]] = {
        "Kehadiran": ["Kehadiran"],
        "Keaktifan": ["Keaktifan"],
    }
    for t in cfg["tasks"]:
        for it in t["items"]:
            col = f"{t['id']}_{it['id']}"
            targets[col] = [col]
    for key, label in (("uts", "UTS"), ("uas", "UAS")):
        for it in cfg[f"{key}_items"]:
            col = f"{label}_{it['id']}"
            targets[col] = [col]
    return targets
