import asyncio
import logging

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import config
import guard
import ingatan
import memory
import persona
from llm import tanya_llm

logging.basicConfig(level=logging.INFO)


async def mulai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot aktif. Pilih karakter dengan /karakter <id>, lalu kirim pesan."
    )


async def pilih_karakter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    daftar = persona.daftar_karakter()
    if not context.args:
        teks = "Karakter tersedia:\n" + "\n".join(f"- {k}" for k in daftar)
        teks += "\n\nPakai: /karakter <id>"
        await update.message.reply_text(teks)
        return
    pilihan = context.args[0]
    if pilihan not in daftar:
        await update.message.reply_text("Karakter tidak ditemukan. Ketik /karakter untuk melihat daftar.")
        return
    memory.set_karakter(update.effective_chat.id, pilihan)
    await update.message.reply_text(f"Karakter aktif: {pilihan}")


async def atur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    karakter = memory.get_karakter(update.effective_chat.id)
    if not karakter:
        await update.message.reply_text("Pilih karakter dulu dengan /karakter <id>.")
        return
    teks = " ".join(context.args).strip()
    if not teks:
        await update.message.reply_text("Pakai: /atur <instruksi>, contoh: /atur bicara lebih santai")
        return
    memory.simpan_penyesuaian(karakter, teks)
    await update.message.reply_text("Penyesuaian disimpan.")


async def reset_atur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    karakter = memory.get_karakter(update.effective_chat.id)
    if not karakter:
        await update.message.reply_text("Pilih karakter dulu dengan /karakter <id>.")
        return
    memory.hapus_penyesuaian(karakter)
    await update.message.reply_text("Semua penyesuaian dihapus.")


def cari_konteks(chat_id, karakter, teks):
    """Cari kenangan dan pengetahuan. Jika gagal, obrolan tetap jalan tanpa keduanya."""
    try:
        kenangan = memory.cari_kenangan(chat_id, karakter, teks, config.JUMLAH_KENANGAN)
        pengetahuan = memory.cari_pengetahuan(karakter, teks, config.JUMLAH_PENGETAHUAN)
        return kenangan, pengetahuan
    except Exception:
        logging.exception("Gagal mencari memori jangka panjang")
        return [], []


BATAS_TELEGRAM = 4000


async def kirim_panjang(update: Update, teks: str):
    """Telegram membatasi satu pesan sekitar 4096 karakter, jadi teks panjang dipecah."""
    while len(teks) > BATAS_TELEGRAM:
        potong = teks.rfind("\n", 0, BATAS_TELEGRAM)
        if potong < BATAS_TELEGRAM // 2:
            potong = teks.rfind(" ", 0, BATAS_TELEGRAM)
        if potong <= 0:
            potong = BATAS_TELEGRAM
        await update.message.reply_text(teks[:potong])
        teks = teks[potong:].lstrip()
    await update.message.reply_text(teks)


async def jalankan_perbarui(chat_id, karakter):
    try:
        await asyncio.to_thread(ingatan.perbarui, chat_id, karakter)
    except Exception:
        logging.exception("Gagal memperbarui ingatan otomatis")


async def lihat_fakta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    karakter = memory.get_karakter(chat_id)
    if not karakter:
        await update.message.reply_text("Pilih karakter dulu dengan /karakter <id>.")
        return
    fakta = memory.ambil_fakta(chat_id, karakter)
    ringkasan = memory.ambil_ringkasan(chat_id, karakter)
    teks = "Fakta tentang kamu:\n"
    teks += "\n".join(f"- {f}" for f in fakta) if fakta else "(belum ada)"
    teks += "\n\nRingkasan percakapan terkini:\n" + (ringkasan or "(belum ada)")
    await kirim_panjang(update, teks)


async def lupakan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    karakter = memory.get_karakter(chat_id)
    if not karakter:
        await update.message.reply_text("Pilih karakter dulu dengan /karakter <id>.")
        return
    await asyncio.to_thread(memory.hapus_riwayat, chat_id, karakter)
    await update.message.reply_text(
        f"Riwayat dan kenangan {karakter} di chat ini dihapus."
    )


CATATAN_ULANG = (
    "Jawab langsung pertanyaan terbaru pengguna dengan kata-kata baru dan tetap sebagai "
    "karakter. Jangan mengulang atau menyalin balasan sebelumnya."
)


async def hasilkan_jawaban(messages, riwayat):
    """Minta jawaban ke LLM. Jika menolak atau mengulang, coba lagi sampai 3 kali."""
    balasan_lama = [m["content"] for m in riwayat if m["role"] == "assistant"][-3:]
    percobaan = [(0.8, False), (1.0, True), (1.1, True)]
    for suhu, tambah_catatan in percobaan:
        msgs = messages
        if tambah_catatan:
            sistem = messages[0]["content"] + "\n\n" + CATATAN_ULANG
            msgs = [{"role": "system", "content": sistem}] + messages[1:]
        jawaban = await asyncio.to_thread(tanya_llm, msgs, suhu)
        if not guard.bermasalah(jawaban, balasan_lama):
            return jawaban
        logging.warning("Jawaban ditolak (menolak/berulang), mencoba lagi: %s", jawaban[:80])
    return None


async def balas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    karakter = memory.get_karakter(chat_id)
    if not karakter:
        await update.message.reply_text("Pilih karakter dulu dengan /karakter <id>.")
        return

    teks_user = update.message.text
    kenangan, pengetahuan = await asyncio.to_thread(
        cari_konteks, chat_id, karakter, teks_user
    )
    system_prompt = persona.susun_system_prompt(
        karakter,
        memory.ambil_penyesuaian(karakter),
        kenangan,
        pengetahuan,
        memory.ambil_fakta(chat_id, karakter, config.JUMLAH_FAKTA),
        memory.ambil_ringkasan(chat_id, karakter),
    )
    if config.DEBUG_PROMPT:
        logging.info("SYSTEM PROMPT:\n%s", system_prompt)
    riwayat = memory.ambil_riwayat(chat_id, karakter, config.MAX_HISTORY)
    messages = (
        [{"role": "system", "content": system_prompt}]
        + riwayat
        + [{"role": "user", "content": teks_user}]
    )

    try:
        jawaban = await hasilkan_jawaban(messages, riwayat)
    except Exception:
        logging.exception("Gagal memanggil LM Studio")
        await update.message.reply_text(
            "Gagal menghubungi LM Studio. Pastikan server lokal aktif dan model sudah dimuat."
        )
        return

    if jawaban is None:
        await update.message.reply_text(
            "(Jawabannya kurang tepat, coba ulangi dengan kalimat lain.)"
        )
        return

    memory.simpan_pesan(chat_id, karakter, "user", teks_user)
    memory.simpan_pesan(chat_id, karakter, "assistant", jawaban)
    try:
        nama = persona.muat_base(karakter).get("nama") or karakter
        await asyncio.to_thread(
            memory.simpan_kenangan, chat_id, karakter, nama, teks_user, jawaban
        )
    except Exception:
        logging.exception("Gagal menyimpan kenangan jangka panjang")
    await kirim_panjang(update, jawaban)
    context.application.create_task(jalankan_perbarui(chat_id, karakter))


def main():
    if not config.TELEGRAM_TOKEN or config.TELEGRAM_TOKEN.startswith("isi_"):
        raise SystemExit("TELEGRAM_TOKEN belum diisi di file .env")

    memory.init_db()
    app = ApplicationBuilder().token(config.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", mulai))
    app.add_handler(CommandHandler("karakter", pilih_karakter))
    app.add_handler(CommandHandler("atur", atur))
    app.add_handler(CommandHandler("resetatur", reset_atur))
    app.add_handler(CommandHandler("lupakan", lupakan))
    app.add_handler(CommandHandler("fakta", lihat_fakta))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, balas))
    app.run_polling()


if __name__ == "__main__":
    main()