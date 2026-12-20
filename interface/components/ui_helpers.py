"""
Helper kecil untuk widget CustomTkinter.
"""

from __future__ import annotations

import customtkinter as ctk


def set_entry_text(entry: ctk.CTkEntry, text: str) -> None:
    """Isi ulang teks CTkEntry secara aman."""
    entry.delete(0, "end")
    entry.insert(0, str(text))
