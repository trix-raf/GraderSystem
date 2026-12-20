# Sistem Pembobotan & Penilaian Mahasiswa

Aplikasi desktop berbasis **`customtkinter`**, **`pandas` DataFrame**, dan **SQLite (`.db`)** untuk mengelola nilai mahasiswa dengan bobot hierarkis (multi-tugas, multi-nomor) serta penyesuaian kolom ($\pm\Delta$) yang aman pada interval $[0, 100]$.

---

## 1. Struktur Folder Proyek

Pastikan struktur folder sejajar dengan file utama `.py` seperti berikut:

```text
proyek_nilai/
├── app.py
├── manual/
│   └── README.md
└── data/
    ├── input/     # Letakkan file .csv / .xlsx sumber di sini
    └── output/    # Hasil ekspor .csv, .xlsx, dan .db disimpan di sini
```

---

## 2. Instalasi & Menjalankan

```bash
pip install customtkinter pandas openpyxl matplotlib
python sistem_bobot_nilai.py
```

* `openpyxl` bersifat opsional (diperlukan untuk impor/ekspor Excel `.xlsx`).
* `sqlite3` sudah tersedia sebagai pustaka bawaan Python.

---

## 3. Aturan Matematis & Validasi

Semua nilai berada pada interval $[0, 100]$ dan setiap level bobot wajib berjumlah tepat $100\%$:

1. **Nilai Akhir** (dengan $\sum_{i=1}^{5} a_i = 100\%$):
   $$\text{Nilai Akhir} = \frac{a_1}{100}\text{Kehadiran} + \frac{a_2}{100}\text{Tugas} + \frac{a_3}{100}\text{UTS} + \frac{a_4}{100}\text{UAS} + \frac{a_5}{100}\text{Keaktifan}$$

2. **Tugas Hierarkis (Multi-Tugas & Multi-Nomor):**
   $$T_k = \sum_{j=1}^{M_k} \frac{b_{k,j}}{100}\, x_{k,j}, \qquad \text{Tugas} = \sum_{k=1}^{N} \frac{w_{T_k}}{100}\, T_k$$
   dengan $\sum_j b_{k,j} = 100\%$ untuk setiap tugas $k$ dan $\sum_k w_{T_k} = 100\%$.

3. **UTS & UAS (Multi-Nomor):**
   $$\text{UTS} = \sum_j \frac{b_{\text{UTS},j}}{100}\, x_{\text{UTS},j}, \qquad \text{UAS} = \sum_j \frac{b_{\text{UAS},j}}{100}\, x_{\text{UAS},j}$$

4. **Batas Aman Adjust Kolom ($\pm\Delta$):**
   $$-\min(X) \le \Delta \le 100 - \max(X)$$

---

## 4. Penjelasan Fitur Penting

### A. `[Agregat] T2` vs `T2_N1` / `T2_N2`
* **`[Agregat] T2`**: Menggeser seluruh nomor penyusun T2 (`T2_N1`, `T2_N2`, dst.) dengan $\Delta$ yang sama. Total T2 otomatis bergeser tepat sebesar $\Delta$ dan rincian per nomor tetap konsisten.
* **`T2_N1` / `T2_N2` (satuan)**: Hanya mengubah satu nomor tertentu. Pengaruh ke total T2 adalah $\Delta \times \frac{b_{k,j}}{100}$.

### B. Melihat Kolom yang Teredit
* **Riwayat Adjust (Audit Log)** di tab **Adjust Kolom** mencatat `timestamp`, `target`, `delta`, `mode`, `cols_count`, `before_range`, `after_range`, dan `clamped_cells`.
* **Detail Nilai (Per Nomor)** menampilkan seluruh skor mentah dengan filter kategori (`Semua`, `Kehadiran & Keaktifan`, tiap `Tugas`, `UTS`, `UAS`).

### C. Perbedaan Mode `Strict` vs `Clamp [0,100]`
| Mode | Perilaku saat ada sel $< 0$ atau $> 100$ |
|---|---|
| **`Strict`** | Menolak seluruh perubahan dan menampilkan batas $\Delta$ aman. Semua baris tetap konsisten. |
| **`Clamp [0,100]`** | Tetap menerapkan perubahan, namun memotong nilai yang melewati batas ke `0` atau `100`. |

---

## 5. Menggunakan Folder `data/input` & `data/output`

1. Simpan file nilai mentah berformat `.csv` (minimal memiliki kolom `NIM`) ke dalam folder `data/input/`.
2. Pada tab **Data & Database**, gunakan menu impor untuk memilih file `.csv` dari `data/input/`.
3. Seluruh hasil ekspor (`.csv`, `.xlsx`, atau `.db`) disimpan di `data/output/`.
4. Saat menyimpan ke SQLite `.db`, sistem membuat 4 tabel otomatis: `app_config`, `students_scores`, `summary_scores`, dan `adjustment_logs`.

---

## 6. Panduan Singkat per Tab

| Tab | Fungsi |
|---|---|
| **Ringkasan & Nilai Akhir** | Statistik kelas, pencarian NIM/Nama, sorting header, CRUD mahasiswa. |
| **Detail Nilai (Per Nomor)** | Tampilan skor mentah per nomor dengan filter kategori; klik dua kali baris untuk edit. |
| **Adjust Kolom (+-d)** | Penambahan/pengurangan nilai massal per kolom atau agregat, preview dampak, dan Audit Log. |
| **Settings Bobot** | Mengatur bobot utama $a_1\text{–}a_5$, jumlah tugas & nomornya, serta nomor UTS/UAS. |
| **Data & Database** | Simpan/muat `.db`, impor/ekspor `.csv` & `.xlsx`, dan generate data dummy. |