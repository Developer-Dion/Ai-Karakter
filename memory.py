import sqlite3
import uuid
from datetime import datetime

import chromadb

import config

DB_PATH = config.BASE_DIR / "data" / "chat.db"


def _run(sql, params=(), fetch=False):
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(sql, params)
        rows = cur.fetchall() if fetch else None
        conn.commit()
        return rows
    finally:
        conn.close()


def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                character_id TEXT,
                role TEXT,
                content TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS adjustments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                character_id TEXT,
                content TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
                chat_id INTEGER PRIMARY KEY,
                character_id TEXT
            );
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                character_id TEXT,
                content TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS summaries (
                chat_id INTEGER,
                character_id TEXT,
                content TEXT,
                updated_at TEXT,
                PRIMARY KEY (chat_id, character_id)
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def _now():
    return datetime.now().isoformat(timespec="seconds")


def simpan_pesan(chat_id, character_id, role, content):
    _run(
        "INSERT INTO messages (chat_id, character_id, role, content, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (chat_id, character_id, role, content, _now()),
    )


def ambil_riwayat(chat_id, character_id, limit):
    """Kembalikan pesan terakhir (urut dari lama ke baru) sebagai format LLM."""
    rows = _run(
        "SELECT role, content FROM messages "
        "WHERE chat_id = ? AND character_id = ? ORDER BY id DESC LIMIT ?",
        (chat_id, character_id, limit),
        fetch=True,
    )
    return [{"role": r, "content": c} for r, c in reversed(rows)]


def simpan_penyesuaian(character_id, teks):
    _run(
        "INSERT INTO adjustments (character_id, content, created_at) VALUES (?, ?, ?)",
        (character_id, teks, _now()),
    )


def ambil_penyesuaian(character_id):
    rows = _run(
        "SELECT content FROM adjustments WHERE character_id = ? ORDER BY id",
        (character_id,),
        fetch=True,
    )
    return [r[0] for r in rows]


def hapus_penyesuaian(character_id):
    _run("DELETE FROM adjustments WHERE character_id = ?", (character_id,))


def set_karakter(chat_id, character_id):
    _run(
        "INSERT INTO settings (chat_id, character_id) VALUES (?, ?) "
        "ON CONFLICT(chat_id) DO UPDATE SET character_id = excluded.character_id",
        (chat_id, character_id),
    )


def get_karakter(chat_id):
    rows = _run(
        "SELECT character_id FROM settings WHERE chat_id = ?", (chat_id,), fetch=True
    )
    return rows[0][0] if rows else None


# ---------- Memori jangka panjang (ChromaDB) ----------

_chroma = None


def _koleksi(nama):
    global _chroma
    if _chroma is None:
        path = config.BASE_DIR / "data" / "chroma"
        path.mkdir(parents=True, exist_ok=True)
        _chroma = chromadb.PersistentClient(path=str(path))
    return _chroma.get_or_create_collection(nama)


def _cari(nama_koleksi, query, jumlah, where=None):
    koleksi = _koleksi(nama_koleksi)
    total = koleksi.count()
    if total == 0:
        return []
    hasil = koleksi.query(
        query_texts=[query], n_results=min(jumlah, total), where=where
    )
    return hasil["documents"][0]


def simpan_kenangan(chat_id, character_id, nama_karakter, teks_user, jawaban):
    """Simpan satu pertukaran pesan sebagai kenangan yang bisa dicari berdasarkan makna."""
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M")
    teks_user = teks_user[: config.MAKS_KENANGAN_USER]
    if len(jawaban) > config.MAKS_KENANGAN_JAWABAN:
        jawaban = jawaban[: config.MAKS_KENANGAN_JAWABAN].rstrip() + "..."
    dokumen = f"[{waktu}] Pengguna: {teks_user}\n{nama_karakter}: {jawaban}"
    _koleksi(f"{character_id}_memory").add(
        ids=[uuid.uuid4().hex],
        documents=[dokumen],
        metadatas=[{"chat_id": chat_id, "waktu": waktu}],
    )


def cari_kenangan(chat_id, character_id, query, jumlah):
    return _cari(f"{character_id}_memory", query, jumlah, where={"chat_id": chat_id})


def cari_pengetahuan(character_id, query, jumlah):
    return _cari(f"{character_id}_knowledge", query, jumlah)


def hapus_riwayat(chat_id, character_id):
    """Hapus riwayat pesan dan kenangan jangka panjang satu karakter di satu chat."""
    for tabel in ("messages", "facts", "summaries"):
        _run(
            f"DELETE FROM {tabel} WHERE chat_id = ? AND character_id = ?",
            (chat_id, character_id),
        )
    _koleksi(f"{character_id}_memory").delete(where={"chat_id": chat_id})


# ---------- Ingatan otomatis: fakta tetap dan ringkasan terkini ----------


def simpan_fakta(chat_id, character_id, teks):
    _run(
        "INSERT INTO facts (chat_id, character_id, content, created_at) VALUES (?, ?, ?, ?)",
        (chat_id, character_id, teks, _now()),
    )


def ambil_fakta(chat_id, character_id, limit=None):
    """Fakta tentang pengguna, urut dari lama ke baru. Jika limit diisi, ambil yang terbaru."""
    rows = _run(
        "SELECT content FROM facts WHERE chat_id = ? AND character_id = ? ORDER BY id",
        (chat_id, character_id),
        fetch=True,
    )
    fakta = [r[0] for r in rows]
    return fakta[-limit:] if limit else fakta


def simpan_ringkasan(chat_id, character_id, teks):
    _run(
        "INSERT INTO summaries (chat_id, character_id, content, updated_at) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(chat_id, character_id) DO UPDATE SET "
        "content = excluded.content, updated_at = excluded.updated_at",
        (chat_id, character_id, teks, _now()),
    )


def ambil_ringkasan(chat_id, character_id):
    rows = _run(
        "SELECT content FROM summaries WHERE chat_id = ? AND character_id = ?",
        (chat_id, character_id),
        fetch=True,
    )
    return rows[0][0] if rows else ""


def ambil_pesan_user(chat_id, character_id, limit):
    """Pesan terakhir dari pengguna saja (urut dari lama ke baru)."""
    rows = _run(
        "SELECT content FROM messages WHERE chat_id = ? AND character_id = ? "
        "AND role = 'user' ORDER BY id DESC LIMIT ?",
        (chat_id, character_id, limit),
        fetch=True,
    )
    return [r[0] for r in reversed(rows)]


def hitung_pesan_user(chat_id, character_id):
    rows = _run(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND character_id = ? "
        "AND role = 'user'",
        (chat_id, character_id),
        fetch=True,
    )
    return rows[0][0]