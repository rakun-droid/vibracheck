# VibraCheck

**Deteksi dini masalah mesin dari getaran — tanpa perlu tunggu mesin rusak dulu.**

Bayangkan sebuah mesin bubut, blower, atau kompresor di bengkel mulai bermasalah:
bearing aus, poros tidak lurus, baut pengikat kendor. Biasanya baru ketahuan
ketika mesin sudah mati total, dan perbaikan jadi mahal.

VibraCheck membaca getaran mesin, lalu menjawab:

| Pertanyaan | Jawabannya |
|---|---|
| Mesin masih **SEHAT** atau **BERMASALAH**? | dari model + ambang ISO |
| **Jenisnya apa kalau rusak?** | unbalance / misalignment / bearing / looseness |
| **Separah apa?** | zona ISO 10816 (A/B/C/D) dalam mm/s |

> **Bisa dicoba SEKARANG tanpa hardware.** Mode simulasi membuat data getaran
> yang mirip mesin nyata, jadi Anda bisa demo ke guru pembimbing besok.

---

## Cara pakai (3 menit)

```bash
git clone https://github.com/rakun-droid/vibracheck && cd vibracheck
export PYTHONPATH=src

# 1. lihat ambang standar ISO 10816
python -m vibracheck standar

# 2. DEMO: alat mengukur 5 kondisi mesin (tanpa sensor!)
python -m vibracheck demo

# 3. analisa satu jenis kerusakan + dikasih tahu langkah fisik apa yang dicoba
python -m vibracheck analyze bearing_fault --severity 0.9

# 4. pantau 20 jendela + simpan CSV & laporan Markdown
python -m vibracheck watch --fault looseness --windows 20 \
      --csv hasil.csv --md laporan.md
```

### Alur bengkel sehari-hari (lebih penting dari demo)

Ini inti pemakaian nyata: **bandingkan dengan ukuran awal, bukan angka tunggal.**

```bash
# pertama kali mesin dikenali → simpan ukuran awal (baseline)
python -m vibracheck rekam 'Mesin Bubut 1'

# besok/lusa → ukur lagi, alat langsung bilang naik berapa persen
python -m vibracheck bandingkan 'Mesin Bubut 1'

# lihat semua mesin yang sudah punya ukuran awal
python -m vibracheck baseline

# alat bilang MERAH/BURUK? terjemahan jadi langkah perbaikan
python -m vibracheck perbaikan looseness --status MERAH

# buat laporan PKL sekaligus (siap dibuka di Word/Google Docs)
python -m vibracheck laporan --siswa "Nama Kamu" --sekolah "SMK ..." \
        --pembimbing "Bpk/Ibu ..." --out laporan-pkl.md
```

Panduan satu halaman yang bisa ditempel di bengkel: **[PANDUAN-PRAKTEK.md](PANDUAN-PRAKTEK.md)**

Hasil demo (nyata dari mesin ini):

```
normal         → [A OK] SEHAT      | normal        (99.7%) | RMS  0.68 mm/s
unbalance      → [D ! ] BERMASALAH | unbalance     (100.0%) | RMS  4.13 mm/s
misalignment   → [C ! ] BERMASALAH | misalignment  (100.0%) | RMS  2.58 mm/s
bearing_fault  → [B ! ] PERLU DICEK | bearing_fault (100.0%) | RMS  1.57 mm/s
looseness      → [D ! ] BERMASALAH | looseness     (100.0%) | RMS  3.10 mm/s
```

Akurasi pada data uji: **96%** — detailnya ada di bagian *Kejujuran hasil*.

---

## Kenapa alat ini ada (cerita PKL)

Saya pelajar **SMK Teknik Mesin**. Di bengkel, mesin biasanya diperbaiki
**setelah rusak**. Padahal menurut standar ISO 10816, tingkat getaran sudah bisa
diukur dan diberi zona SEBELUM mesin benar-benar rusak.

VibraCheck itu jembatan: **tahu mesin** + **bisa baca data**.

---

## Fitur getaran yang dipakai (bukan angka sembarangan)

Semua fitur di `src/vibracheck/features.py` adalah fitur yang benar-benar
dipakai teknisi pemeliharaan mesin:

| Fitur | Arti dalam dunia mesin |
|---|---|
| **RMS kecepatan (mm/s)** | besarnya getaran — diukur menurut **ISO 10816/20816** |
| **Peak** | puncak amplitudo |
| **Crest factor** (peak/RMS) | sinusoidal murni ≈ 1.41; naik ke 4–6 = ada **bentukan** → bearing rusak |
| **Kurtosis** | "ketajaman" distribusi; > 3–4 = bentukan periodik → bearing rusak |
| **Frekuensi dominan (FFT)** | di hubungkan ke RPM mesin |
| **Energi 1× / 2× / 3× RPM** | 1× = **unbalance**, 2× = **misalignment** |
| **Energi pita rendah/sedang/tinggi** | tinggi = pelumasan kurang / gesekan |

Rumus yang dipakai dijelaskan di kode, bukan disembunyikan.

## Ambang ISO 10816 (mesin kelas II, 15–300 kW)

```
RMS kecepatan getaran (mm/s)  |  Zona  |  Arti
──────────────────────────────┼────────┼────────────────────────
        ≤ 1.12                |   A    |  bagus (mesin baru)
        ≤ 1.80                |   B    |  aman, jalan terus
        ≤ 2.80                |   C    |  waspada, periksa
        ≤ 4.50                |   D    |  bahaya, stop/perbaiki
            > 4.50            |   D    |  merusak mesin
```

`python -m vibracheck standar` menampilkan tabel ini langsung.

## Cara kerja

```
sensor (percepatan)
   │
   ├─► fitur getaran (features.py)     ← RMS, crest factor, kurtosis, FFT…
   ├─► kecepatan mm/s (iso10816.py)    ← zona A/B/C/D
   ├─► model (model.py)                ← Gaussian Naive Bayes, 0 dependency
   └─► diagnosa aturan (model.py)      ← "kenapa" model jadi begitu
        │
        └─► laporan CSV + Markdown untuk guru PKL
```

### Kenapa modelnya ditulis sendiri?

`src/vibracheck/model.py` hanyalah Gaussian Naive Bayes ± 40 baris. Dipilih
sendiri supaya:
1. **bisa jalan di komputer sekolah tanpa pip install** (cuma butuh numpy),
2. **bisa dibaca dipahami** — bukan kotak hitam,
3. **bisa diubah siswa** — misal jadi k-NN, atau tambah fitur sendiri.

---

## Kalau sudah punya sensor

Bagian `firmware/esp32_getaran/esp32_getaran.ino` untuk **ESP32 + MPU6050**
(catatan pemasangan + skema kabel ada di dalam file).

```bash
pip install -e .[hardware]        # untuk pyserial
python -m vibracheck sensor --port /dev/ttyUSB0 --fs 1000
```

Sensor yang dipasang di **permukaan mesin**, bukan di poros berputar. Di kode
ada catatan keselamatan pemasangan — mohon dibaca.

---

## Kejujuran hasil

Apa saja yang **belum** bisa / perlu diperbaiki:

- **Akurasi 96%** pada data simulasi, dan 100% untuk 4 dari 5 jenis kerusakan.
  4% sisanya adalah mesin **normal** yang terdeteksi sebagai kerusakan ringan —
  batas wajar, karena getaran sehat memang kadang punya bentukan. Statusnya
  saya buat `PERLU DICEK`, bukan `BERMASALAH`, supaya laporan tidak berlebihan.
- Konversi **percepatan → kecepatan** memakai integrasi numerik + filter pita.
  Ini pendekatan praktis; alat kalibrasi resmi memakai sensor kecepatan
  terpisah. Angka mm/s di sini baik untuk **perbandingan relatif antar jendela**,
  bukan pengganti pengukuran bersertifikat.
- Data latih berasal dari **simulasi**, belum dari mesin sungguhan. Untuk PKL,
  langkah berikutnya wajib merekam mesin asli dan melatih ulang model
  (`fit(sinyal, label, fs, rpm)`).
- Untuk membedakan jenis kerusakan mesin yang mirip (misal misalignment ringan vs
  loosseness ringan), percobaan asli di lapangan tetap dibutuhkan.

Artinya: alat ini **jujur menunjukkan status "perlu dicek"** alih-alih mengarang.

---

## Struktur

```
src/vibracheck/
  features.py    fitur getaran + FFT (inti sainsnya)
  iso10816.py    zona ISO 10816 & saran perbaikan
  lampu.py       status praktis 🟢 HIJAU / 🟡 KUNING / 🔴 MERAH (tanpa teori)
  baseline.py    rekam ukuran awal + bandingkan (verdict buruk/perhatikan/stabil)
  rekaman.py     perekam & pembaca CSV + normalisasi satuan (inti data sendiri)
  latih.py       latih model dari rekaman sendiri + evaluasi terpisah yang jujur
  perbaikan.py   checklist fisik per jenis kerusakan (bahasa tukang bengkel)
  laporan.py     generator laporan PKL markdown dari catatan harian
  simulate.py    simulasi 5 jenis kerusakan (tanpa hardware)
  model.py       Gaussian Naive Bayes dari nol + diagnosa aturan
  detect.py      sambung semuanya → SEHAT/PERLU DICEK/BERMASALAH
  capture.py     baca dari ESP32 (opsional)
  report.py      laporan CSV + Markdown untuk guru PKL
  cli.py         perintah `python -m vibracheck …`
tests/           73 tes: RMS, kurtosis, FFT, urutan zona ISO, ambang lampu,
                 rasio baseline, checklist perbaikan, pembaca CSV (termasuk
                 jaminan kolom waktu tidak ikut dihitung), pemisahan latih/uji,
                 pesan "tidak-dikenal" untuk kerusakan yang belum dilatih, dan
                 jaminan "mesin sehat tidak boleh dilaporkan rusak"
firmware/        sketch Arduino ESP32 + MPU6050
PANDUAN-PRAKTEK.md  satu halaman, bisa ditempel di dekat mesin
```

## Melatih alat dengan data mesin KAMU SENDIRI (bagian paling penting)

Model bawaan dilatih dari simulasi. Begitu kamu punya rekaman mesin asli,
alat belajar dari mesin itu sendiri:

```bash
# 1. catat rekaman sebagai data latih
python -m vibracheck data tambah berkas.csv --label normal --mesin 'Mesin CNC' --rpm 1750

# ulangi untuk kondisi lain: unbalance, misalignment, bearing_fault, looseness

# 2. lihat apa yang sudah ada & apa yang masih kurang
python -m vibracheck data list

# 3. latih
python -m vibracheck latih

# 4. pakai — analyze/bandingkan otomatis pakai modelmu sendiri
python -m vibracheck cek-csv rekaman-baru.csv --rpm 1750
python -m vibracheck model            # model aktif sekarang
```

Yang perlu diperhatikan supaya hasilnya tidak ngawur:

| Hal | Penjelasan |
|---|---|
| **Kolom waktu** | Dideteksi otomatis & dilewati. Kalau tadi ikut dihitung sebagai sumbu, hasil jadi sampah. Kalau ada `time,ax,ay,az`, sample rate ikut terdeteksi sendiri. |
| **Satuan** | `--satuan g` (default), `--satuan ms2`, atau `--satuan biar`. Semua dinormalkan ke m/s², campur satuan tetap aman. |
| **Sumbu** | `--sumbu magnitudo` (default, gabungan 3 sumbu) atau `--sumbu <angka>` satu sumbu saja. |
| **RPM** | Isi `--rpm` kalau tahu — fitur "harmonik putaran" jadi berguna. |
| **Akurasi** | Dihitung dengan memisahkan **REKAMAN**, bukan potongan. Kalau sebuah label cuma punya 1 rekaman, alat bilang jujur "tidak bisa diuji terpisah". |
| **Kerusakan baru** | Kalau getaran jauh dari semua kondisi yang dilatih, alat bilang **`tidak-dikenal`** — bukan mengarang nama kerusakan lain. |
| **Simulasi vs data sendiri** | Setelah punya model sendiri, perintah `analyze --simulasi` tidak bisa dipercaya (skala beda). Pakai `cek-csv` dengan berkas sungguhan. |

Dengan 1–2 label saja, **jangan pakai ML** — cukup `rekam` + `bandingkan`
(perbandingan dengan ukuran awal), itu tidak butuh pelatihan sama sekali.

## Semua perintah

| Perintah | Fungsi |
|---|---|
| `standar` | ambang ISO 10816 (A/B/C/D) |
| `demo` | alat mengukur 5 kondisi mesin (simulasi) |
| `analyze <fault>` | analisa satu jenis kerusakan + langkah perbaikan |
| `watch` | pantau 20 jendela + simpan CSV & Markdown |
| `coba-semua --n` | uji akurasi model |
| `rekam '<mesin>'` | **simpan ukuran awal** (baseline) |
| `bandingkan '<mesin>'` | **ukur lagi & lihat naik berapa %** |
| `baseline` | daftar mesin yang sudah punya ukuran awal |
| `perbaikan <fault>` | checklist fisik perbaikan |
| `data tambah` | rekam sebuah CSV jadi data latih |
| `data list` | lihat rekaman & apa yang masih kurang |
| `data hapus` | buang satu rekaman |
| `data rekam` | rekam langsung dari ESP32 (butuh hardware) |
| `cek-csv` | analisa sebuah berkas rekaman pakai model aktif |
| `latih` | latih model dari rekaman sendiri |
| `model` | model aktif sekarang (dan `--pakai-simulasi` untuk kembali) |
| `laporan` | **laporan PKL otomatis** dari catatan harian |
| `sensor --port` | baca ESP32 (butuh hardware) |

## Jalankan tes

```bash
python3 run_tests.py                     # 49 tes, tanpa perlu install apa pun
PYTHONPATH=src python -m pytest tests/ -q  # kalau pytest tersedia
```

Runner mini `run_tests.py` dipakai karena komputer sekolah belum punya pytest.

## Lisensi

MIT.