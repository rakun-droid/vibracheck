"""Checklist perbaikan — bahasa tukang bengkel, bukan teori.

Model kita boleh sangat pintar mendeteksi "bearing rusak". Tetapi apa yang
harus **dilakukan** orangnya? Itu yang modul ini jawab.

Prinsipnya: setiap dugaan kerusakan diterjemahkan jadi daftar langkah fisik
yang bisa dicek dalam 5–10 menit dengan alat sederhana, plus "kalau sudah
dicek semua tapi masih merah, lapor ke pembimbing".

Ini sengaja TIDAK berisi rumus frekuensi, FFT, atau angka teori — itu tugas
fitur.py. Di sini tugasnya: jangan sampai siswa cuma dapat label kata-kata
asing tanpa tahu gerakan selanjutnya.
"""

from __future__ import annotations

# urutan: langkah paling mudah dulu, yang butuh pembongkaran belakangan.
CHECKLISTS: dict[str, list[str]] = {
    "normal": [
        "Tidak ada langkah khusus — mesin dalam kondisi wajar.",
        "Catat angka RMS hari ini supaya jadi pembanding kalau nanti berubah.",
    ],
    "unbalance": [
        "Matikan mesin, cek apakah ada kotoran/lumpur menempel pada bagian yang berputar (baut, katrol, roda). "
        "Kunci jawaban: jam/kebersihan menempel = penyebab paling sering.",
        "Periksa baut pemasangan katrol/poros — longgar sedikit sudah cukup bikin bergetar.",
        "Kalau mesin punya roda/poros yang bisa dibongkar: putar 180° lalu pasang ulang, ukur lagi (tes mudah tanpa alat seimbang).",
        "Beri tanda taksa spidol di poros; putar manual. Kalau poros selalu berhenti di posisi yang sama, berarti ada sisi berat.",
        "Kalau tetap bergetar setelah semua di atas → lapor pembimbing, butuh penyeimbangan dinamis.",
    ],
    "misalignment": [
        "Cek kopling penghubung dua poros: apakah kedua poros segaris lurus dilihat dari samping?",
        "Naikkan/turunkan kaki mesin sedikit (pakai shim/bubungan tipis) lalu ukur lagi — sering perbaikan cukup beberapa milimeter.",
        "Periksa baut kaki mesin: kendor bikin mesin bergeser sendiri.",
        "Cek apakah bantalan mesin sudah dibuat sejajar dengan alat ukur sederhana (mistar garis + penggaris).",
        "Kalau kopling terlihat aus/retak → ganti kopling, lalu ukur ulang.",
        "Kalau masih merah → lapor pembimbing, ini perlu penyetelan presisi.",
    ],
    "bearing_fault": [
        "Bersihkan sekitar bantalan (bearing), lalu sentuh pelindung debu — apakah ada suara kasar?",
        "Putar poros dengan tangan: kalau terasa kasar, tersendat, atau bunyi 'krek', itu tanda awal bantalan rusak.",
        "Cek pelumas: level minyak cukup? Tua/kering? Bantalan paling sering rusak karena kurang oli.",
        "Cek suhu bantalan dengan punggung tangan setelah 10–15 menit jalan (hati-hati). Kalau jauh lebih panas dari biasanya, curiga.",
        "Jangan langsung bongkar bantalan — catat angka RMS-nya dulu sebagai bukti.",
        "Kalau terkonfirmasi kasar/suara tidak wajar → lapor pembimbing untuk penggantian bantalan.",
    ],
    "looseness": [
        "Cek SEMUA baut kaki mesin dan baut penahan dengan kunci — longgar 1–2 putaran sudah cukup bikin getaran besar.",
        "Cek baut pada pelat dasar/pensetel; pastikan tidak ada yang hilong.",
        "Cek apakah mesin menempel pada dinding/meja dekatnya — getaran bisa berasal dari benda di sebelahnya, bukan mesinnya.",
        "Cek penyangga pipa/blower yang dilewatkan mesin: pipa longgar ikut bergetar.",
        "Pasang karet anti getaran di kaki mesin kalau belum ada.",
        "Kalau semua baut sudah kencang tapi masih merah → lapor pembimbing, mungkin ada retak dasar/pengelasanan.",
    ],
}

STATUS_LAIN = {
    "HIJAU": [
        "Aman — catat angka RMS di buku log.",
        "Tidak perlu pembongkaran apa pun.",
    ],
    "KUNING": [
        "Jangan bongkar mesin dulu. Cukup catat angka & tanggalnya.",
        "Ulangi ukuran di waktu lain (misal besok pagi) untuk memastikan angkanya benar.",
        "Siapkan pengamatan: jika naik lagi 30% dari angka itu, baru laporkan.",
    ],
    "MERAH": [
        "HENTIKAN pemakaian kalau bisa — jangan dipaksa jalan.",
        "Jalankan checklist sesuai dugaan kerusakan di bawah ini.",
        "Lapor ke guru/pembimbing beserta angka RMS dan tanggal.",
    ],
}

# kalau baseline naik tapi status lampu masih hijau, tetap ada langkah nyata.
# Kasus ini penting: mesin yang "sehat" tapi getarannya naik 2x tetap perlu dicek.
KONTROL_AKUT = [
    "Ingat: perbandingan dengan baseline lebih sensitif daripada angka tunggal.",
    "Mesin dengan RMS hijau tapi 2x dari baseline sebaiknya tetap diperiksa.",
    "Fokus pada baut, oli, dan kebersihan — penyebab paling murah diperbaiki.",
]


def checklist(fault: str, status: str = "") -> list[str]:
    """Daftar langkah perbaikan untuk sebuah dugaan kerusakan."""
    fault = (fault or "normal").strip().lower()
    steps = list(CHECKLISTS.get(fault, CHECKLISTS["normal"]))
    if status and status.upper() in STATUS_LAIN:
        st = [f"[status {status.upper()}]", *STATUS_LAIN[status.upper()]]
        # status didahulukan supaya siswa tahu harus berhenti atau lanjut
        steps = st + steps
    return steps


def tampilkan(fault: str, status: str = "", indent: str = "  ") -> str:
    """Sama dengan checklist() tapi sudah siap cetak."""
    fault = (fault or "normal").strip().lower()
    status = (status or "").upper()
    judul = {
        "normal": "Tidak ada langkah khusus",
        "unbalance": "Dugaan: TIDAK SEIMBANG (berputar, tiap 1x putaran)",
        "misalignment": "Dugaan: TIDAK SEJAJAR (poros/kedua mesin)",
        "bearing_fault": "Dugaan: BANTALAN (BEARING) MULAI RUSAK",
        "looseness": "Dugaan: KENDOR (baut/dasar mesin)",
    }.get(fault, f"Dugaan: {fault}")
    baris = [f"{indent}{judul}"]
    if status and status in STATUS_LAIN:
        baris.append(f"{indent}--- status {status} ---")
        for s in STATUS_LAIN[status]:
            baris.append(f"{indent}• {s}")
    baris.append(f"{indent}--- langkah perbaikan ---")
    steps = list(CHECKLISTS.get(fault, CHECKLISTS["normal"]))
    for i, s in enumerate(steps, 1):
        baris.append(f"{indent}{i}. {s}")
    return "\n".join(baris)


def ringkas(fault: str, status: str = "", rms_mm_s: float = 0.0) -> dict[str, object]:
    """Struktur siap dipakai laporan PKL / antarmuka lain."""
    return {
        "dugaan": fault,
        "status": status,
        "rms_mm_s": round(float(rms_mm_s), 3) if rms_mm_s else None,
        "langkah": checklist(fault, status),
    }


def semua_dugaan() -> list[str]:
    return [k for k in CHECKLISTS if k != "normal"]