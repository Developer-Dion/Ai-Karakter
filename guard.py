import re
from difflib import SequenceMatcher

# Frasa yang menandakan model keluar dari karakter atau menolak.
# Tambah atau hapus sesuai kebutuhan.
FRASA_BERMASALAH = [
    "maaf atas kesalahpahaman",
    "tidak memiliki kecenderungan",
    "tidak memiliki preferensi",
    "tidak punya preferensi",
    "saya tidak bisa membantu",
    "sebagai model bahasa",
]
POLA_AI = re.compile(r"\bsebagai (sebuah )?ai\b")

# 0.8 = dianggap sama jika kemiripan teks 80% atau lebih
AMBANG_MIRIP = 0.8


def kemiripan(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def bermasalah(jawaban, balasan_lama):
    """True jika jawaban kosong, menolak/keluar karakter, atau mengulang balasan sebelumnya."""
    teks = jawaban.strip().lower()
    if not teks:
        return True
    if any(f in teks for f in FRASA_BERMASALAH) or POLA_AI.search(teks):
        return True
    return any(kemiripan(teks, b) >= AMBANG_MIRIP for b in balasan_lama)
