"""Ingatan otomatis: mencatat fakta tentang pengguna dan meringkas percakapan terkini."""
import logging

import config
import guard
import memory
import persona
from llm import tanya_llm


def _poin(teks):
    """Ambil baris berawalan '-', '*', atau bullet dari jawaban model."""
    hasil = []
    for baris in teks.splitlines():
        b = baris.strip()
        if b.startswith(("-", "*", "\u2022")):
            b = b.lstrip("-*\u2022 ").strip()
            if 3 < len(b) <= 150:
                hasil.append(b)
    return hasil


def perbarui_fakta(chat_id, karakter):
    pesan = memory.ambil_pesan_user(chat_id, karakter, config.PERBARUI_SETIAP)
    if not pesan:
        return 0
    daftar = "\n".join(f"- {p[:300]}" for p in pesan)
    isi = (
        f"Pesan-pesan dari pengguna:\n{daftar}\n\n"
        "Tulis fakta penting tentang pengguna yang disebutkan langsung di pesan itu "
        "(nama, usia, kesukaan, pekerjaan atau kuliah, orang terdekat, kejadian, rencana). "
        "Satu fakta per baris, diawali '- ', kalimat pendek dan jelas. "
        "Jangan menebak dan jangan menambah hal yang tidak disebut. "
        "Jika tidak ada fakta penting, tulis: TIDAK ADA"
    )
    jawaban = tanya_llm(
        [
            {"role": "system", "content": "Kamu pencatat yang teliti dan tidak pernah menebak."},
            {"role": "user", "content": isi},
        ],
        0.2,
        200,
    )
    ada = memory.ambil_fakta(chat_id, karakter)
    baru = 0
    for fakta in _poin(jawaban):
        # Lewati duplikat dan teks yang mengandung frasa bermasalah
        if guard.bermasalah(fakta, ada):
            continue
        memory.simpan_fakta(chat_id, karakter, fakta)
        ada.append(fakta)
        baru += 1
    return baru


def perbarui_ringkasan(chat_id, karakter):
    riwayat = memory.ambil_riwayat(chat_id, karakter, config.MAX_HISTORY)
    if not riwayat:
        return
    nama = persona.muat_base(karakter).get("nama") or karakter
    transkrip = "\n".join(
        f"{'Pengguna' if m['role'] == 'user' else nama}: {m['content'][:300]}"
        for m in riwayat
    )
    lama = memory.ambil_ringkasan(chat_id, karakter)
    isi = (
        (f"Ringkasan sebelumnya:\n{lama}\n\n" if lama else "")
        + f"Percakapan terbaru:\n{transkrip}\n\n"
        "Tulis ringkasan baru 2 sampai 3 kalimat yang menggabungkan keduanya: topik yang "
        "sedang dibahas, hal yang direncanakan atau dijanjikan, dan suasana percakapan. "
        "Tulis netral dan jangan menambah hal baru."
    )
    jawaban = tanya_llm(
        [
            {"role": "system", "content": "Kamu peringkas percakapan yang teliti dan netral."},
            {"role": "user", "content": isi},
        ],
        0.2,
        200,
    )
    jawaban = jawaban.strip()
    if jawaban and not guard.bermasalah(jawaban, []):
        memory.simpan_ringkasan(chat_id, karakter, jawaban[:600])


def perbarui(chat_id, karakter):
    """Dipanggil setelah tiap balasan. Bekerja hanya setiap N pesan pengguna."""
    jumlah = memory.hitung_pesan_user(chat_id, karakter)
    if jumlah == 0 or jumlah % config.PERBARUI_SETIAP != 0:
        return
    try:
        baru = perbarui_fakta(chat_id, karakter)
        logging.info("Ingatan otomatis: %s fakta baru", baru)
    except Exception:
        logging.exception("Gagal memperbarui fakta")
    try:
        perbarui_ringkasan(chat_id, karakter)
    except Exception:
        logging.exception("Gagal memperbarui ringkasan")
