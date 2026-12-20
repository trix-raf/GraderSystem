"""
Interface caller / launcher untuk menjalankan GUI Sistem Pembobotan Nilai.
"""

from __future__ import annotations

from config import ensure_project_dirs


def launch_app() -> None:
    """Inisialisasi direktori proyek dan jalankan antarmuka utama."""
    ensure_project_dirs()
    from interface import GradingSystemApp

    app = GradingSystemApp()
    app.mainloop()
