# Sistem Pembobotan & Manajemen Nilai Mahasiswa

Aplikasi desktop berbasis **CustomTkinter**, **Pandas DataFrame**, **Matplotlib**, dan **SQLite (`.db` / `.sql`)** untuk mengelola nilai mahasiswa dengan bobot hierarkis (multi-tugas, multi-nomor), 20 metode penyesuaian nilai objektif pada interval $[0, 100]$ lengkap dengan visualisasi kurva & batas grade, serta pencatatan audit log otomatis.

---

## Struktur Proyek

```text
GraderSystem/
├── app.py                              # Entry point utama (memanggil core.launch_app)
├── config.py                           # Konstanta, path proyek, skala grade, konfigurasi bobot & validasi skema
├── preprocess_raw_data.ipynb           # Notebook preprocessing file dari data/raw/ ke template app.py
├── manual_sistem_pembobotan_nilai.md   # Manual aturan matematis bobot & panduan singkat tab
├── panduan_adjust_kolom.md             # Dokumentasi lengkap rumus & penggunaan 20 metode Adjust Kolom
├── README.md
├── core/
│   ├── __init__.py
│   ├── adjustments.py                  # Katalog 20 metode transformasi nilai leaf [0, 100] & fan-out atomik
│   ├── app_runner.py                   # Launcher antarmuka GUI (GradingSystemApp)
│   ├── gradebook.py                    # Engine DataFrame (CRUD, hitung nilai, preview/apply adjust, undo, SQLite/SQL/CSV/Excel, audit JSON)
│   └── plotting.py                     # Visualisasi kurva f(x) & pita batas grade A–E dengan Matplotlib
├── interface/
│   ├── __init__.py
│   ├── main_window.py                  # GradingSystemApp (jendela utama, topbar, Undo, tema Dark/Light, tabview, status bar)
│   ├── components/
│   │   ├── __init__.py
│   │   ├── data_table.py               # Tabel ttk.Treeview dengan sorting & tema Dark/Light
│   │   ├── student_dialog.py           # Dialog tambah/edit nilai mahasiswa
│   │   └── ui_helpers.py               # Utilitas widget CustomTkinter
│   └── tabs/
│       ├── __init__.py
│       ├── summary_tab.py              # Tab 1: Ringkasan & Nilai Akhir
│       ├── detail_tab.py               # Tab 2: Detail Nilai (Per Nomor)
│       ├── adjust_tab.py               # Tab 3: Adjust Kolom (20 Metode, Grafik Kurva, Preview & Audit Log)
│       ├── settings_tab.py             # Tab 4: Settings Bobot Hierarkis
│       └── io_tab.py                   # Tab 5: Data & Database (.db, .sql, .csv, .xlsx)
└── data/
    ├── raw/                            # Letakkan file nilai mentah (.csv/.xlsx) untuk preprocessing
    ├── input/                          # File hasil preprocessing siap impor ke app.py
    ├── output/                         # Hasil ekspor .csv, .xlsx, grafik, dan log_[nama].json
    └── database/                       # Database SQLite (.db), dump (.sql), dan database_info.json
```

---

## Instalasi & Menjalankan

```bash
pip install customtkinter pandas numpy openpyxl matplotlib
python app.py
```

* `openpyxl` diperlukan untuk membaca/mengekspor file Excel (`.xlsx`).
* `matplotlib` diperlukan untuk menampilkan grafik kurva & batas grade di tab **Adjust Kolom (+-d)**.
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
| **Ringkasan & Nilai Akhir** | Statistik kelas (jumlah, rata-rata, min, max, std dev), pencarian NIM/Nama, sorting, CRUD mahasiswa, dan tombol **Undo** di topbar (maks. 30 langkah). |
| **Detail Nilai (Per Nomor)** | Menampilkan skor mentah per komponen dengan filter kategori; klik dua kali baris untuk edit mahasiswa. |
| **Adjust Kolom (+-d)** | Penyesuaian nilai massal pada kolom komponen leaf dengan **20 metode objektif** (Linear, Kurva Cekung, Kurva-S, Distribusi/Rank, Piecewise), grafik kurva + batas grade (`A` s/d `E`), mode `Strict` atau `Clamp [0,100]`, preview dampak, dan Audit Log. Lihat [panduan_adjust_kolom.md](panduan_adjust_kolom.md). |
| **Settings Bobot** | Mengatur bobot utama $a_1\text{–}a_5$, daftar tugas & nomornya, serta nomor UTS/UAS (masing-masing level berjumlah $100\%$). |
| **Data & Database** | Simpan/muat SQLite `.db` (5 tabel: `app_config`, `students_scores`, `baseline_scores`, `summary_scores`, `adjustment_logs`), ekspor/impor `.sql`, ekspor `.csv` & `.xlsx` (4 sheet), impor `.csv`/`.xlsx`, serta generate data dummy. |

### Skala Nilai Huruf Default (`config.py`)

| Rentang Nilai Akhir | Huruf |
|---|---|
| $\ge 80.0$ | **A** |
| $75.0 – 79.99$ | **B+** |
| $69.0 – 74.99$ | **B** |
| $60.0 – 68.99$ | **C+** |
| $55.0 – 59.99$ | **C** |
| $50.0 – 54.99$ | **D+** |
| $44.0 – 49.99$ | **D** |
| $< 44.0$ | **E** |

---

## FAQ (Kasus Khusus & Troubleshooting)

### 1. Mengapa kolom `Nilai_Akhir`, `Tugas`, `UTS`, atau `UAS` tidak muncul di dropdown Adjust Kolom?
Sistem hanya mengizinkan penyesuaian pada **kolom komponen leaf** (`Kehadiran`, `Keaktifan`, `T*_N*`, `UTS_N*`, `UAS_N*`) agar integritas bobot hierarkis tetap terjaga. Nilai agregat (`Tugas`, `UTS`, `UAS`, `Nilai_Akhir`, `Huruf`) dihitung ulang secara otomatis setiap kali komponen leaf berubah.

### 2. Mengapa tombol **Terapkan Perubahan** nonaktif (disabled) di Tab Adjust Kolom?
Beberapa penyebab umum:
* **Data mahasiswa kosong** — tambahkan mahasiswa atau klik *Generate 15 Data Dummy* terlebih dahulu.
* **Parameter belum valid** — misalnya format `points` pada `Piecewise Linear` bukan list pasangan koordinat `[(x1, y1), ...]`, atau ada input non-angka.
* **Delta bernilai `0`** pada metode `Additive Shift (Delta)`.
* **Ditolak oleh mode `Strict`** — ada minimal 1 nilai hasil transformasi yang keluar dari $[0, 100]$. Periksa tab **Preview Dampak & Validasi** untuk melihat sel yang melanggar, lalu ubah parameter atau pindah ke mode **`Clamp [0,100]`**.

### 3. Mengapa muncul error pada metode tertentu saat Adjust Kolom?
* **`Auto-Gamma (Target Mean)`**: Error *"target_mean harus di (m_min, m_max)"* atau *"Perlu minimal satu skor di dalam interval (0, 100)"*. Karena kurva pangkat $100(x/100)^\gamma$ selalu memetakan $0 \to 0$ dan $100 \to 100$, rata-rata kelas tidak bisa melampaui batas teoretis tersebut. Pastikan target rata-rata berada di rentang $(m_{\min}, m_{\max})$ yang ditampilkan pada pesan error.
* **`Z-Score Standardization`**: Error *"Standar deviasi data = 0"* muncul jika seluruh mahasiswa memiliki nilai yang sama persis pada kolom tersebut.
* **`Linear Rank Quantile` / `Gaussian Quantile`**: Membutuhkan minimal 2 baris data mahasiswa.
* **`Piecewise Linear Breakpoints`**: Titik $x$ harus unik dan mencakup rentang penuh dari $\le 0$ sampai $\ge 100$ (mis. `[(0, 0), (50, 65), (100, 100)]`).

### 4. Mengapa grafik kurva tidak tampil di Tab Adjust Kolom?
Grafik membutuhkan pustaka `matplotlib`. Pastikan sudah terpasang dengan menjalankan:
```bash
pip install matplotlib
```

### 5. Bagaimana cara membatalkan penyesuaian nilai yang sudah terlanjur diterapkan?
Klik tombol **Undo** di bagian kanan atas (topbar). Riwayat Undo menyimpan hingga 30 aksi terakhir di memori.
> **Catatan:** Tumpukan Undo akan dikosongkan saat Anda memuat file database (`.db` / `.sql`), mengimpor file baru, atau mengubah struktur skema kolom di **Settings Bobot**.

### 6. Apa yang terjadi jika file `.csv` / `.xlsx` yang diimpor tidak memiliki semua kolom atau ada nilai di luar $[0, 100]$?
* File wajib memiliki kolom `NIM`. Baris dengan `NIM` kosong akan dilewati.
* Kolom komponen yang tidak ada di file impor akan diisi otomatis dengan `0.0`.
* Nilai yang bukan angka (`NaN`/teks) diisi `0.0`, dan nilai $< 0$ atau $> 100$ otomatis dipotong (*clipped*) ke $[0, 100]$ serta dicatat jumlah selnya di status impor.

### 7. Mengapa muncul peringatan saat menyimpan konfigurasi di Tab **Settings Bobot**?
* **Total bobot bukan 100%**: Setiap level (bobot utama $a_1\text{–}a_5$, bobot antar Tugas, bobot nomor tiap Tugas, nomor UTS, dan nomor UAS) wajib berjumlah tepat `100.00%` (toleransi `0.01%`).
* **Kolom terhapus masih berisi data**: Jika Anda menghapus Tugas/Nomor yang sudah memiliki nilai $> 0$ pada data mahasiswa, aplikasi akan meminta konfirmasi sebelum menghapus kolom tersebut dari tabel aktif.

### 8. Di mana file Audit Log dan informasi Database disimpan?
* **Database SQLite & Dump**: Disimpan di `data/database/` bersama manifest `database_info.json` yang mencatat checksum SHA-256 dan jumlah baris.
* **Audit Log JSON**: Disimpan otomatis ke `data/output/log_[nama_sumber].json` setiap kali ada pencatatan log, dan juga tersimpan di tabel `adjustment_logs` di dalam file `.db` / `.sql` serta sheet `Log_Adjust` saat ekspor Excel.
