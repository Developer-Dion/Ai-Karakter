"""Masukkan transkrip karakter ke ChromaDB sebagai pengetahuan.

Pemakaian:
  python tools/build_knowledge.py <id>                   tambah video yang belum diproses
  python tools/build_knowledge.py <id> --rebuild         hapus semua lalu bangun ulang
  python tools/build_knowledge.py <id> --remove <video>  hapus data satu video
"""
import argparse
import re
from pathlib import Path

import chromadb

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "data" / "chroma"
UKURAN_POTONGAN = 120  # kata per potongan
TUMPANG_TINDIH = 20  # kata yang diulang antar potongan


def bersihkan(teks):
    teks = re.sub(r"\[[^\]]*\]", " ", teks)  # buang penanda seperti [Music]
    return re.sub(r"\s+", " ", teks).strip()


def potong(teks):
    kata = teks.split()
    langkah = UKURAN_POTONGAN - TUMPANG_TINDIH
    return [
        " ".join(kata[i : i + UKURAN_POTONGAN])
        for i in range(0, len(kata), langkah)
        if kata[i : i + UKURAN_POTONGAN]
    ]


def buka_koleksi(client, nama):
    return client.get_or_create_collection(nama)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("karakter")
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--remove", metavar="VIDEO_ID")
    args = ap.parse_args()

    nama = f"{args.karakter}_knowledge"
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    if args.remove:
        koleksi = buka_koleksi(client, nama)
        koleksi.delete(where={"video_id": args.remove})
        print(f"Data video {args.remove} dihapus.")
        return

    if args.rebuild:
        try:
            client.delete_collection(nama)
        except Exception:
            pass
        print("Koleksi lama dihapus.")

    koleksi = buka_koleksi(client, nama)
    raw = ROOT / "characters" / args.karakter / "knowledge" / "raw"
    berkas = sorted(raw.glob("*.txt"))
    if not berkas:
        raise SystemExit(f"Tidak ada transkrip di {raw}. Jalankan fetch_youtube.py dulu.")

    for f in berkas:
        vid = f.stem
        if koleksi.get(where={"video_id": vid}, limit=1)["ids"]:
            print(f"[ADA]  {vid} sudah ada di database")
            continue
        potongan = potong(bersihkan(f.read_text(encoding="utf-8")))
        if not potongan:
            print(f"[KOSONG] {vid}")
            continue
        for i in range(0, len(potongan), 64):
            bagian = potongan[i : i + 64]
            koleksi.add(
                ids=[f"{vid}_{i + j}" for j in range(len(bagian))],
                documents=bagian,
                metadatas=[{"video_id": vid, "chunk": i + j} for j in range(len(bagian))],
            )
        print(f"[OK]   {vid}: {len(potongan)} potongan")

    print(f"Total potongan di '{nama}': {koleksi.count()}")


if __name__ == "__main__":
    main()
