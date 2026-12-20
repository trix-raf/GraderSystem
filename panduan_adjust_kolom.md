# Panduan Rumus & Penggunaan 20 Metode Adjust Kolom

Dokumen ini menjelaskan secara lengkap rumus matematis, parameter, syarat validasi, dan skenario penggunaan untuk seluruh metode penyesuaian kolom yang tersedia di tab **Adjust Kolom (+-d)** (diimplementasikan pada [`core/adjustments.py`](core/adjustments.py)).

---

## Konsep Dasar & Aturan Umum

1. **Target Kolom (Leaf Only)**  
   Penyesuaian hanya dapat diterapkan pada kolom komponen tingkat akhir (*leaf*): `Kehadiran`, `Keaktifan`, `T*_N*`, `UTS_N*`, dan `UAS_N*`. Kolom agregat (`Tugas`, `UTS`, `UAS`, `Nilai_Akhir`, `Huruf`) dihitung ulang secara otomatis setelah penyesuaian.
2. **Domain & Pembulatan**  
   Setiap skor masukan $x$ berada pada interval $[0, 100]$ (nilai kosong/`NaN` dianggap `0.0`). Hasil transformasi $y = f(x)$ dibulatkan hingga 2 angka di belakang koma:
   $$y_{\text{final}} = \operatorname{round}\!\bigl(\operatorname{clip}(y,\, 0,\, 100),\, 2\bigr)$$
3. **Mode Validasi Batas `[0, 100]`**
   * **`Strict`**: Menolak seluruh perubahan jika terdapat minimal 1 sel dengan $y < 0$ atau $y > 100$.
   * **`Clamp [0,100]`**: Tetap menerapkan perubahan, memotong sel yang melewati batas menjadi `0.00` atau `100.00`, dan mencatat jumlah sel yang terpotong (*clamped*) ke Audit Log.
4. **Grafik Kurva & Batas Grade**  
   Panel kanan menampilkan kurva $f(x)$ terhadap garis identitas $y = x$, sebaran data mahasiswa (titik kuning), serta pita batas nilai huruf (`A` $\ge 80$, `B+` $\ge 75$, `B` $\ge 69$, `C+` $\ge 60$, `C` $\ge 55$, `D+` $\ge 50$, `D` $\ge 44$, `E` $< 44$).

---

## Daftar Metode Berdasarkan Kategori

### A. Transformasi Linear & Kalibrasi

#### 1. `Additive Shift (Delta)` — ID: `delta`
* **Rumus:**
  $$f(x) = x + \Delta$$
* **Parameter & Default:** `delta = 5.0` (tersedia tombol cepat `-5`, `-2`, `-1`, `+1`, `+2`, `+5`).
* **Syarat:** Untuk mode `Strict`, harus memenuhi $-\min(x) \le \Delta \le 100 - \max(x)$. Nilai `delta = 0` tidak dapat diterapkan.
* **Kapan digunakan:** Memberikan tambahan/pengurangan poin seragam ke seluruh mahasiswa (misalnya kompensasi 1 soal bonus/kesalahan kunci soal bernilai 5 poin).

#### 2. `Multiply (Factor)` — ID: `multiply`
* **Rumus:**
  $$f(x) = k \cdot x$$
* **Parameter & Default:** `factor = 1.05` ($k$).
* **Syarat:** $k \ge 0$.
* **Kapan digunakan:** Menaikkan atau menurunkan skor secara proporsional terhadap nilai awal (misal `1.10` untuk menaikkan 10%). Mahasiswa dengan skor `0` tetap `0`.

#### 3. `Linear Max Scale` — ID: `max_scale`
* **Rumus:**
  $$f(x) = x \cdot \frac{\text{target\_max}}{\text{divisor}}$$
* **Parameter & Default:** `target_max = 100.0`, `divisor = 95.0`.
* **Syarat:** $\text{divisor} > 0$.
* **Kapan digunakan:** Menyetarakan nilai tertinggi kelas (atau skor maksimal realistis ujian, misal `95`) agar mencapai `target_max` (misal `100`), sambil menskalakan nilai lain secara proporsional.

#### 4. `Proportional Headroom` — ID: `headroom`
* **Rumus:**
  $$f(x) = x + \alpha \cdot (100 - x)$$
* **Parameter & Default:** `alpha = 0.25` ($\alpha$).
* **Syarat:** $0 \le \alpha \le 1$.
* **Kapan digunakan:** Menaikkan nilai seluruh mahasiswa sebesar proporsi $\alpha$ dari jaraknya menuju `100`. **Dijamin aman (tidak pernah melebihi 100)** sehingga selalu lolos mode `Strict`. Nilai rendah mendapat dorongan lebih besar daripada nilai tinggi, tanpa mengubah urutan peringkat.

#### 5. `Min-Max Rescale` — ID: `min_max`
* **Rumus:**
  $$f(x) = a + \frac{x - x_{\min}}{x_{\max} - x_{\min}} \cdot (b - a)$$
  dengan $x_{\min} = \min(x)$ dan $x_{\max} = \max(x)$ dari data aktual kolom.
* **Parameter & Default:** `target_min = 40.0` ($a$), `target_max = 100.0` ($b$).
* **Syarat:** $x_{\max} > x_{\min}$ (tidak semua mahasiswa bernilai sama).
* **Kapan digunakan:** Merentangkan sebaran nilai kelas agar persis menempati rentang $[a, b]$.

#### 6. `Winsorized Percentile Scale` — ID: `winsor_minmax`
* **Rumus:**
  $$f(x) = a + \frac{x - Q_{p_{\text{low}}}}{Q_{p_{\text{high}}} - Q_{p_{\text{low}}}} \cdot (b - a)$$
  di mana $Q_{p_{\text{low}}}$ dan $Q_{p_{\text{high}}}$ adalah persentil ke-$p_{\text{low}}$ dan ke-$p_{\text{high}}$ dari data.
* **Parameter & Default:** `p_low = 5.0`, `p_high = 95.0`, `target_min = 40.0` ($a$), `target_max = 100.0` ($b$).
* **Syarat:** $0 \le p_{\text{low}} < p_{\text{high}} \le 100$ dan $Q_{p_{\text{high}}} > Q_{p_{\text{low}}}$.
* **Kapan digunakan:** Sama seperti *Min-Max Rescale*, tetapi **tahan terhadap outlier** (misal 1 mahasiswa bernilai `0` atau `100` sendirian tidak merusak skala mahasiswa lainnya). Disarankan memakai mode `Clamp [0,100]` karena nilai di luar persentil akan melewati $[a, b]$.

#### 7. `2-Point Affine Calibration` — ID: `affine_2pt`
* **Rumus:**
  $$f(x) = y_1 + \frac{y_2 - y_1}{x_2 - x_1} \cdot (x - x_1)$$
* **Parameter & Default:** `x1 = 40.0`, `y1 = 55.0`, `x2 = 90.0`, `y2 = 95.0`.
* **Syarat:** $x_2 \neq x_1$.
* **Kapan digunakan:** Ketika dosen memiliki 2 titik patokan pasti, misalnya: *"nilai 40 harus menjadi 55 (lulus D/C), dan nilai 90 harus menjadi 95"*, lalu nilai lainnya mengikuti garis lurus yang melewati kedua titik tersebut.

---

### B. Kurva Monoton Cekung / Non-Linear

Semua metode pada kelompok ini memetakan $0 \to 0$ dan $100 \to 100$ (kecuali `log_curve` & `rational_curve` juga memenuhi $f(0)=0$ dan $f(100)=100$), sehingga **tidak pernah overflow** dan menjaga urutan peringkat.

#### 8. `Square-Root Curve (10√x)` — ID: `sqrt_curve`
* **Rumus:**
  $$f(x) = 10 \sqrt{x} = 100 \left(\frac{x}{100}\right)^{0.5}$$
* **Parameter & Default:** *(Tidak memerlukan parameter)*.
* **Syarat:** Selalu valid untuk $x \in [0, 100]$.
* **Kapan digunakan:** Kurva akar kuadrat klasik untuk ujian yang terlalu sulit; menaikkan nilai menengah-bawah cukup signifikan (misal $36 \to 60$, $64 \to 80$).

#### 9. `Power / Gamma Curve` — ID: `power_gamma`
* **Rumus:**
  $$f(x) = 100 \left(\frac{x}{100}\right)^{\gamma}$$
* **Parameter & Default:** `gamma = 0.7` ($\gamma$).
* **Syarat:** $\gamma > 0$.
  * $\gamma < 1$: kurva cekung (**menaikkan** nilai).
  * $\gamma = 1$: identitas ($y = x$).
  * $\gamma > 1$: kurva cembung (**menurunkan** nilai).
* **Kapan digunakan:** Versi fleksibel dari `sqrt_curve` ketika ingin mengatur seberapa kuat dorongan kurva.

#### 10. `Power Curve (1-Point Anchor)` — ID: `power_anchor`
* **Rumus:**
  $$f(x) = 100 \left(\frac{x}{100}\right)^{\gamma}, \qquad \gamma = \frac{\ln(y_{\text{anchor}} / 100)}{\ln(x_{\text{anchor}} / 100)}$$
* **Parameter & Default:** `x_anchor = 60.0`, `y_anchor = 75.0`.
* **Syarat:** $0 < x_{\text{anchor}} < 100$ dan $0 < y_{\text{anchor}} < 100$. Nilai $\gamma$ hasil perhitungan ditampilkan di preview (`solved`).
* **Kapan digunakan:** Ingin memakai kurva pangkat dengan menentukan 1 titik target, misalnya *"skor 60 harus terangkat menjadi 75"*.

#### 11. `Auto-Gamma (Target Mean)` — ID: `auto_gamma_mean`
* **Rumus:**
  Mencari nilai $\gamma > 0$ secara numerik (metode *bisection*) sehingga rata-rata kelas memenuhi:
  $$\frac{1}{n}\sum_{i=1}^{n} 100 \left(\frac{x_i}{100}\right)^{\gamma} = \text{target\_mean}$$
* **Parameter & Default:** `target_mean = 78.0`.
* **Syarat:** Minimal terdapat 1 skor di dalam $(0, 100)$, dan $\text{target\_mean} \in (m_{\min}, m_{\max})$ di mana $m_{\min} = \frac{\text{jumlah}(x=100)}{n} \cdot 100$ dan $m_{\max} = \frac{\text{jumlah}(x>0)}{n} \cdot 100$.
* **Kapan digunakan:** Saat Anda ingin menaikkan (atau menurunkan) **rata-rata kelas tepat ke angka target tertentu** (misal rata-rata kelas jadi `78.0`) tanpa ada nilai yang melebihi `100` dan tanpa mengubah nilai `0`.

#### 12. `Logarithmic Curve` — ID: `log_curve`
* **Rumus:**
  $$f(x) = 100 \cdot \frac{\ln\!\left(1 + c \cdot \frac{x}{100}\right)}{\ln(1 + c)}$$
* **Parameter & Default:** `c = 5.0`.
* **Syarat:** $c > 0$. Semakin besar $c$, semakin cekung kurva (dorongan di nilai rendah semakin besar).
* **Kapan digunakan:** Alternatif kurva pangkat dengan pertumbuhan logaritmik yang halus di skor menengah ke atas.

#### 13. `Rational Concave Curve` — ID: `rational_curve`
* **Rumus:**
  $$f(x) = 100 \cdot \frac{(1 + \beta)\, x}{x + \beta \cdot 100}$$
* **Parameter & Default:** `beta = 1.0` ($\beta$).
* **Syarat:** $\beta > 0$. Semakin kecil $\beta$, semakin kuat lengkungan ke atasnya.
* **Kapan digunakan:** Memberikan dorongan kurva rasional yang halus dan stabil pada seluruh rentang $[0, 100]$.

#### 14. `Rational Curve (1-Point)` — ID: `rational_anchor`
* **Rumus:**
  $$f(x) = 100 \cdot \frac{(1 + \beta)\, x}{x + \beta \cdot 100}, \qquad \beta = \frac{u(1 - v)}{v - u}$$
  dengan $u = x_{\text{anchor}} / 100$ dan $v = y_{\text{anchor}} / 100$.
* **Parameter & Default:** `x_anchor = 60.0`, `y_anchor = 75.0`.
* **Syarat:** $0 < x_{\text{anchor}} < y_{\text{anchor}} < 100$ (khusus kurva cekung ke atas).
* **Kapan digunakan:** Sama seperti `power_anchor`, tetapi menggunakan bentuk fungsi rasional yang lebih landai di dekat `0` dan lebih cepat mendekati `100` tergantung titik jangkarnya.

---

### C. Kurva-S (Sigmoidal)

#### 15. `Rescaled Sigmoid (S-Curve)` — ID: `sigmoid_rescaled`
* **Rumus:**
  $$f(x) = 100 \cdot \frac{\sigma(k(x - x_0)) - \sigma(-k x_0)}{\sigma(k(100 - x_0)) - \sigma(-k x_0)}, \qquad \sigma(z) = \frac{1}{1 + e^{-z}}$$
* **Parameter & Default:** `k = 0.06` (kecuraman), `x0 = 50.0` (titik belok / pusat).
* **Syarat:** $k > 0$. Selalu memetakan $0 \to 0$ dan $100 \to 100$.
* **Kapan digunakan:** Memperlebar jarak nilai di sekitar titik tengah $x_0$ (memisahkan kelompok menengah-bawah dan menengah-atas secara tegas), sementara nilai ekstrem di ujung bawah dan ujung atas dibuat lebih rapat.

#### 16. `Cubic Smoothstep (S-Curve)` — ID: `smoothstep_cubic`
* **Rumus:**
  $$f(x) = 100 \cdot \left(3t^2 - 2t^3\right), \qquad t = \frac{x}{100}$$
* **Parameter & Default:** *(Tidak memerlukan parameter)*.
* **Syarat:** Selalu valid untuk $x \in [0, 100]$.
* **Kapan digunakan:** Kurva-S simetris bebas parameter: menurunkan sedikit skor $< 50$, menaikkan sedikit skor $> 50$, dan mempertahankan `0`, `50`, serta `100`.

---

### D. Transformasi Berbasis Distribusi & Peringkat

#### 17. `Z-Score Standardization` — ID: `z_score`
* **Rumus:**
  $$f(x) = \mu_{\text{target}} + \sigma_{\text{target}} \cdot \frac{x - \mu}{\sigma}$$
  di mana $\mu$ adalah rata-rata populasi data (`ddof=0`) dan $\sigma$ adalah standar deviasi populasi data.
* **Parameter & Default:** `target_mean = 75.0` ($\mu_{\text{target}}$), `target_std = 12.0` ($\sigma_{\text{target}}$).
* **Syarat:** $\sigma_{\text{target}} > 0$ dan $\sigma > 0$ (tidak semua nilai sama).
* **Kapan digunakan:** Menstandarkan distribusi kelas ke rata-rata dan simpangan baku target tertentu (misal antar kelas paralel dari dosen berbeda agar sebarannya seragam).

#### 18. `Linear Rank Quantile` — ID: `rank_quantile`
* **Rumus:**
  $$f(x) = a + \frac{\operatorname{rank}(x) - 1}{n - 1} \cdot (b - a)$$
  dengan $\operatorname{rank}(x) \in [1, n]$ menggunakan peringkat rata-rata (*average tie-breaking*) untuk nilai kembar.
* **Parameter & Default:** `target_min = 50.0` ($a$), `target_max = 100.0` ($b$).
* **Syarat:** Minimal 2 baris data ($n \ge 2$).
* **Kapan digunakan:** Penilaian murni berbasis peringkat kelas (*norm-referenced*) yang menyebar merata (uniform) dari `target_min` sampai `target_max`.

#### 19. `Gaussian Quantile (Probit)` — ID: `normal_quantile`
* **Rumus:**
  $$p_i = \frac{\operatorname{rank}(x_i) - 0.5}{n}, \qquad f(x_i) = \mu_{\text{target}} + \sigma_{\text{target}} \cdot \Phi^{-1}(p_i)$$
  di mana $\Phi^{-1}$ adalah fungsi invers distribusi kumulatif Normal Baku (*probit*) dengan posisi plot Hazen.
* **Parameter & Default:** `target_mean = 75.0` ($\mu_{\text{target}}$), `target_std = 12.0` ($\sigma_{\text{target}}$).
* **Syarat:** $\sigma_{\text{target}} > 0$ dan $n \ge 2$.
* **Kapan digunakan:** Membentuk ulang distribusi nilai kelas yang miring/tidak normal agar mengikuti kurva lonceng (distribusi Normal) dengan rata-rata dan standar deviasi target tertentu.

---

### E. Transformasi Segmen (Piecewise)

#### 20. `Piecewise Linear Breakpoints` — ID: `piecewise_linear`
* **Rumus:**
  Interpolasi linear sepotong-sepotong (*piecewise*) di antara daftar titik $(x_k, y_k)$ yang terurut menaik:
  $$f(x) = y_k + \frac{y_{k+1} - y_k}{x_{k+1} - x_k}(x - x_k), \quad x \in [x_k, x_{k+1}]$$
* **Parameter & Default:** `points = [(0.0, 0.0), (50.0, 65.0), (80.0, 88.0), (100.0, 100.0)]`.
* **Syarat:** Format harus berupa list pasangan koordinat `[(x0, y0), ...]`, nilai $x$ harus unik, $x_{\text{awal}} \le 0$, dan $x_{\text{akhir}} \ge 100$.
* **Kapan digunakan:** Saat kebijakan penilaian memiliki aturan ambang batas bertingkat yang spesifik (misalnya: rentang 0–50 dinaikkan tajam ke 0–65, rentang 50–80 ke 65–88, dan 80–100 ke 88–100).

---

## Panduan Cepat Memilih Metode

| Tujuan Penyesuaian | Metode yang Disarankan |
|---|---|
| Tambah/kurang poin tetap (misal bonus soal) | `Additive Shift (Delta)` (`delta`) |
| Dorong nilai rendah lebih besar tanpa melewati 100 | `Proportional Headroom` (`headroom`) atau `Rational Curve` (`rational_curve`) |
| Capai rata-rata kelas tertentu secara tepat | `Auto-Gamma (Target Mean)` (`auto_gamma_mean`) |
| Naikkan nilai dengan patokan 1 titik (misal `60 -> 75`) | `Power Curve (1-Point Anchor)` (`power_anchor`) atau `Rational Curve (1-Point)` (`rational_anchor`) |
| Naikkan nilai dengan patokan 2 titik | `2-Point Affine Calibration` (`affine_2pt`) |
| Skala nilai tertinggi kelas menjadi 100 | `Linear Max Scale` (`max_scale`) |
| Paksa sebaran mengikuti kurva Normal / Lonceng | `Gaussian Quantile (Probit)` (`normal_quantile`) |
| Samakan rata-rata & std dev antar kelas paralel | `Z-Score Standardization` (`z_score`) |
| Aturan konversi bertingkat khusus | `Piecewise Linear Breakpoints` (`piecewise_linear`) |
