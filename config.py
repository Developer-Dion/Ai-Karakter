import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
LMSTUDIO_URL = os.getenv("LMSTUDIO_URL", "http://localhost:1234/v1")
LMSTUDIO_MODEL = os.getenv("LMSTUDIO_MODEL", "")

# Jumlah pesan terakhir yang dikirim ke model setiap giliran
MAX_HISTORY = 10

# Memori jangka panjang: jumlah potongan yang dimasukkan ke prompt tiap giliran
JUMLAH_KENANGAN = 3
JUMLAH_PENGETAHUAN = 2

# Isi .env dengan DEBUG_PROMPT=1 untuk menampilkan prompt lengkap di terminal
DEBUG_PROMPT = os.getenv("DEBUG_PROMPT", "0") == "1"

# Batas panjang yang disimpan ke memori jangka panjang (dalam karakter)
MAKS_KENANGAN_USER = 500
MAKS_KENANGAN_JAWABAN = 200

# Panjang balasan karakter: "singkat", "sedang", atau "panjang".
# Bisa diatur lewat .env, contoh: PANJANG_BALASAN=panjang
_PANJANG = {
    "singkat": ("1 sampai 3 kalimat", 200),
    "sedang": ("3 sampai 6 kalimat", 450),
    "panjang": (
        "6 sampai 12 kalimat dalam beberapa paragraf, dengan penggambaran suasana, "
        "tindakan, dan perasaan yang rinci",
        900,
    ),
}
PANJANG_BALASAN = os.getenv("PANJANG_BALASAN", "sedang").strip().lower()
if PANJANG_BALASAN not in _PANJANG:
    PANJANG_BALASAN = "sedang"
PANJANG_INSTRUKSI, MAX_TOKEN_BALASAN = _PANJANG[PANJANG_BALASAN]

# Ingatan otomatis: fakta dan ringkasan diperbarui setiap N pesan pengguna
PERBARUI_SETIAP = 4
# Jumlah fakta terbaru yang selalu dimasukkan ke prompt
JUMLAH_FAKTA = 12