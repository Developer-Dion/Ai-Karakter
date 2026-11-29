import json

import config

CHAR_DIR = config.BASE_DIR / "characters"


def daftar_karakter():
    if not CHAR_DIR.exists():
        return []
    return sorted(p.name for p in CHAR_DIR.iterdir() if (p / "base.json").exists())


def muat_base(character_id):
    path = CHAR_DIR / character_id / "base.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def susun_system_prompt(
    character_id, penyesuaian, kenangan=None, pengetahuan=None, fakta=None, ringkasan=None
):
    base = muat_base(character_id)
    nama = base.get("nama") or character_id

    bagian = [
        f"Kamu adalah {nama}. Selalu bicara dan bertindak sebagai karakter ini "
        "dan jangan pernah keluar dari karakter."
    ]
    for judul, kunci in [
        ("Kepribadian", "kepribadian"),
        ("Gaya bicara", "gaya_bicara"),
        ("Latar belakang", "latar_belakang"),
    ]:
        isi = base.get(kunci)
        if isi:
            bagian.append(f"{judul}: {isi}")

    aturan = [a for a in base.get("aturan", []) if a]
    aturan.append(
        "Jika ditanya hal yang tidak ada di datamu (selera, perasaan, pengalaman, teman), "
        "karang jawaban kreatif yang sesuai kepribadianmu. Jangan pernah menjawab bahwa "
        "kamu tidak punya perasaan, selera, atau teman."
    )
    aturan.append(
        "Jangan meminta maaf berlebihan dan jangan menolak mengobrol. "
        f"Panjang balasan: {config.PANJANG_INSTRUKSI}. "
        "Jangan mengulang kalimat balasan sebelumnya."
    )
    aturan.append(
        "Boleh menggambarkan suasana dan tindakan singkat di antara tanda bintang, "
        "misalnya *tersenyum*."
    )
    bagian.append("Aturan:\n" + "\n".join(f"- {a}" for a in aturan))

    if penyesuaian:
        bagian.append(
            "Penyesuaian dari pengguna (ikuti selama tidak bertentangan dengan "
            "kepribadian dan gaya bicara dasar di atas):\n"
            + "\n".join(f"- {p}" for p in penyesuaian)
        )

    if fakta:
        bagian.append(
            "Hal yang kamu ketahui tentang pengguna (fakta tetap, anggap benar dan "
            "gunakan secara natural):\n" + "\n".join(f"- {f}" for f in fakta)
        )

    if ringkasan:
        bagian.append(f"Ringkasan percakapan terkini:\n{ringkasan}")

    if pengetahuan:
        bagian.append(
            "Pengetahuan latar tentang dirimu dari cuplikan video (gunakan bila relevan "
            "sebagai bahan cara bicara dan pengetahuan, jangan disalin mentah):\n"
            + "\n".join(f"- {p}" for p in pengetahuan)
        )

    if kenangan:
        bagian.append(
            "Kenangan dari percakapan sebelumnya dengan pengguna (gunakan bila relevan, "
            "jangan menyebut bahwa kamu membaca catatan):\n"
            + "\n".join(f"- {k}" for k in kenangan)
        )

    return "\n\n".join(bagian)