# Sistem Pembobotan & Manajemen Nilai Mahasiswa

Aplikasi desktop berbasis **CustomTkinter**, **Pandas DataFrame**, dan **SQLite (`.db` / `.sql`)** untuk mengelola nilai mahasiswa dengan bobot hierarkis (multi-tugas, multi-nomor), penyesuaian nilai massal ($\pm\Delta$) yang aman pada interval $[0, 100]$, serta pencatatan audit log otomatis.

---

## Struktur Proyek

```text
testing/
├── app.py                              # Entry point utama (memanggil core.launch_app)
├── config.py                           # Konstanta, path proyek, konfigurasi bobot & validasi skema
├── preprocess_raw_data.ipynb           # Notebook preprocessing file dari data/raw/ ke template app.py
├── manual_sistem_pembobotan_nilai.md   # Manual aturan matematis & penggunaan tab
├── README.md
├── core/
│   ├── __init__.py
│   ├── app_runner.py                   # Pemanggil / launcher antarmuka GUI
│   └── gradebook.py                    # Engine DataFrame (CRUD, hitung nilai, adjust, undo, SQLite/SQL/CSV/Excel, audit JSON)
├── interface/
│   ├── __init__.py
│   ├── main_window.py                  # GradingSystemApp (jendela utama, topbar, tabview, status bar)
│   ├── components/
│   │   ├── __init__.py
│   │   ├── data_table.py               # Tabel ttk.Treeview dengan sorting & tema Dark/Light
│   │   ├── student_dialog.py           # Dialog tambah/edit nilai mahasiswa
│   │   └── ui_helpers.py               # Utilitas widget CustomTkinter
│   └── tabs/
│       ├── __init__.py
│       ├── summary_tab.py              # Tab 1: Ringkasan & Nilai Akhir
│       ├── detail_tab.py               # Tab 2: Detail Nilai (Per Nomor)
│       ├── adjust_tab.py               # Tab 3: Adjust Kolom (+-d) & Audit Log
│       ├── settings_tab.py             # Tab 4: Settings Bobot Hierarkis
│       └── io_tab.py                   # Tab 5: Data & Database (.db, .sql, .csv, .xlsx)
└── data/
    ├── raw/                            # Letakkan file nilai mentah (.csv/.xlsx) untuk preprocessing
    ├── input/                          # File hasil preprocessing siap impor ke app.py
    ├── output/                         # Hasil ekspor .csv, .xlsx, dan log_[nama].json
    └── database/                       # Database SQLite (.db), dump (.sql), dan database_info.json
```

---

## Instalasi & Menjalankan

```bash
pip install customtkinter pandas numpy openpyxl matplotlib
python app.py
```

* `openpyxl` diperlukan untuk membaca/mengekspor file Excel (`.xlsx`).
* `ipywidgets` (opsional) membuat dropdown pemilihan file lebih interaktif di `preprocess_raw_data.ipynb`.

---

## Alur Preprocessing Data (`preprocess_raw_data.ipynb`)

1. Letakkan file mentah (`.csv`, `.xlsx`, atau `.xls`) ke folder `data/raw/`.
2. Buka dan jalankan `preprocess_raw_data.ipynb` di Jupyter / VS Code.
3. Pilih file dari `data/raw/`, lalu tinjau atau sesuaikan `COLUMN_MAPPING` agar cocok dengan kolom template `app.py` (`NIM`, `Nama`, `Kehadiran`, `Keaktifan`, `T1_N1`, `T1_N2`, `T2_N1`, `T2_N2`, `UTS_N1`–`UTS_N3`, `UAS_N1`–`UAS_N3`).
4. Notebook akan memverifikasi jumlah baris dan jumlah NIM unik mahasiswa sebelum dan sesudah proses agar **tidak ada data mahasiswa yang hilang**, menampilkan tabel **Before** dan **After**, serta menyimpan hasilnya ke `data/input/<nama>_preprocessed.csv`.
5. Jalankan `python app.py`, buka tab **Data & Database**, lalu klik **Impor CSV / Excel** untuk memuat file dari `data/input/`.

---

## Fitur Utama Aplikasi

| Tab | Fungsi |
|---|---|
| **Ringkasan & Nilai Akhir** | Statistik kelas (jumlah, rata-rata, min, max, std dev), pencarian NIM/Nama, sorting, CRUD mahasiswa, dan Undo. |
| **Detail Nilai (Per Nomor)** | Menampilkan skor mentah per komponen dengan filter kategori; klik dua kali baris untuk edit. |
| **Adjust Kolom (+-d)** | Penyesuaian nilai massal pada kolom komponen dengan mode `Strict` atau `Clamp [0,100]`, preview dampak, dan Audit Log. |
| **Settings Bobot** | Mengatur bobot utama $a_1\text{–}a_5$, daftar tugas & nomornya, serta nomor UTS/UAS (masing-masing level berjumlah $100\%$). |
| **Data & Database** | Simpan/muat SQLite `.db`, ekspor/impor `.sql`, ekspor/impor `.csv` & `.xlsx`, serta generate data dummy. |
