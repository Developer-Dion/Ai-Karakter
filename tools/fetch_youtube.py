"""Ambil transkrip video YouTube untuk satu karakter.

Pemakaian:  python tools/fetch_youtube.py <id_karakter>
Contoh:     python tools/fetch_youtube.py vestia_zeta

Membaca  characters/<id>/sources.txt  (satu link per baris)
Menyimpan characters/<id>/knowledge/raw/<video_id>.txt
"""
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
BAHASA = ["id", "en", "ja"]  # urutan prioritas bahasa subtitle


def ambil_video_id(url):
    url = url.strip()
    if re.fullmatch(r"[\w-]{11}", url):
        return url
    p = urlparse(url)
    if p.hostname and "youtu.be" in p.hostname:
        return p.path.strip("/")[:11]
    if p.path.startswith(("/shorts/", "/live/", "/embed/")):
        return p.path.split("/")[2][:11]
    return parse_qs(p.query).get("v", [None])[0]


def transkrip_subtitle(video_id):
    from youtube_transcript_api import YouTubeTranscriptApi

    hasil = YouTubeTranscriptApi().fetch(video_id, languages=BAHASA)
    return "\n".join(s.text.replace("\n", " ") for s in hasil)


def transkrip_whisper(url):
    """Cadangan: unduh audio lalu ubah jadi teks di komputer sendiri."""
    try:
        import yt_dlp
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError(
            "Video tanpa subtitle. Pasang dulu: pip install yt-dlp faster-whisper"
        )
    with tempfile.TemporaryDirectory() as tmp:
        opsi = {
            "format": "bestaudio/best",
            "outtmpl": str(Path(tmp) / "%(id)s.%(ext)s"),
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(opsi) as ydl:
            info = ydl.extract_info(url, download=True)
            audio = ydl.prepare_filename(info)
        model = WhisperModel("base", device="cpu", compute_type="int8")
        segmen, _ = model.transcribe(audio)
        return "\n".join(s.text.strip() for s in segmen)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Pakai: python tools/fetch_youtube.py <id_karakter>")
    karakter = sys.argv[1]
    folder = ROOT / "characters" / karakter
    sumber = folder / "sources.txt"
    if not sumber.exists():
        raise SystemExit(f"File tidak ditemukan: {sumber}")

    raw = folder / "knowledge" / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    baris = [b.strip() for b in sumber.read_text(encoding="utf-8").splitlines()]
    daftar = [b for b in baris if b and not b.startswith("#")]
    if not daftar:
        raise SystemExit("sources.txt masih kosong. Tambahkan link video dulu.")

    for url in daftar:
        vid = ambil_video_id(url)
        if not vid:
            print(f"[LEWATI] Link tidak dikenali: {url}")
            continue
        tujuan = raw / f"{vid}.txt"
        if tujuan.exists():
            print(f"[ADA]    {vid} sudah diunduh")
            continue
        try:
            teks = transkrip_subtitle(vid)
            cara = "subtitle"
        except Exception as e_sub:
            print(f"[INFO]   {vid}: subtitle tidak tersedia ({type(e_sub).__name__}), coba audio")
            try:
                teks = transkrip_whisper(url)
                cara = "whisper"
            except Exception as e:
                print(f"[GAGAL]  {vid}: {e}")
                continue
        tujuan.write_text(teks, encoding="utf-8")
        print(f"[OK]     {vid} ({cara}, {len(teks.split())} kata)")


if __name__ == "__main__":
    main()
