"""Riset tema Adobe Stock: Gemini untuk ide/keyword, FLUX untuk gambar."""
import csv, json, os, re, sys
from pathlib import Path
import requests
from .ai import CloudflareAI
from .art import open_rgb, upscale
from .checks import image_hash
from .exports import to_bytes

TEMA = Path("riset/tema.csv")
KOLOM = ["tema", "kebutuhan_pembeli", "kata_cari", "jumlah_hasil", "status"]

IDE = """You research stock image niches. Suggest {n} specific themes that businesses,
bloggers or designers plausibly need, and that are likely under-served (avoid generic
backgrounds, flowers, sunsets, generic office teamwork). No brands, people's names or
trademarks. Do not repeat: {lama}.
Reply with JSON only: {{"themes": [{{"tema": "", "kebutuhan_pembeli": "", "kata_cari": "3-5 English words"}}]}}"""

KONSEP = """Theme: {tema}. Buyer need: {kebutuhan}.
Create 3 clearly DIFFERENT image concepts. They must differ in subject, action, setting
AND camera angle (one top-down, one eye-level close-up, one wide shot). Changing only
color or crop is forbidden. Each leaves large clean empty space for text, on a different
side. No text, logos, brands, real people, artist names or characters.
Do not include tools, scissors, pliers, machines or hands.
Reply with JSON only: {{"concepts": [{{"prompt": "60-90 words, English", "title": "clear
literal English title, max 100 chars", "keywords": ["25-40 English keywords, most important first"]}}]}}"""


def gemini(prompt):
    model = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=120,
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    if not r.ok:
        sys.exit(f"Gemini {r.status_code}: {r.text[:300]}")
    text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(re.search(r"\{.*\}", text, re.S).group(0))


def baca():
    if not TEMA.exists():
        return []
    # Excel berbahasa Indonesia sering memakai titik koma.
    isi = TEMA.read_text(encoding="utf-8-sig")
    sep = ";" if ";" in isi.splitlines()[0] else ","
    return list(csv.DictReader(isi.splitlines(), delimiter=sep))


def tulis(rows):
    TEMA.parent.mkdir(exist_ok=True)
    with TEMA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, KOLOM)
        w.writeheader()
        w.writerows(rows)


def cari_tema(ask, jumlah=15):
    rows = baca()
    lama = "; ".join(r["tema"] for r in rows) or "-"
    for t in ask(IDE.format(n=jumlah, lama=lama))["themes"]:
        rows.append({k: t.get(k, "") for k in KOLOM})
    tulis(rows)


def pilih(rows, jumlah):
    angka = lambda r: re.sub(r"\D", "", r.get("jumlah_hasil") or "")
    siap = [r for r in rows if angka(r) and not r.get("status")]
    return sorted(siap, key=lambda r: int(angka(r)))[:jumlah]


def buat(ask, ai, jumlah=1, out="output/riset"):
    rows = baca()
    terpilih = pilih(rows, jumlah)
    if not terpilih:
        sys.exit("Isi dulu kolom jumlah_hasil di riset/tema.csv")
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    meta, prompts, hashes = [], [], []
    for nomor, row in enumerate(terpilih, 1):
        konsep = ask(KONSEP.format(tema=row["tema"], kebutuhan=row["kebutuhan_pembeli"]))["concepts"][:3]
        for i, k in enumerate(konsep, 1):
            nama = f"t{nomor}-{i}-" + re.sub(r"\W+", "-", row["tema"].lower())[:40] + ".jpg"
            prompts.append(f"{nama}\n{k['prompt']}\n")
            if ai:
                jpeg = ai.image(k["prompt"] + " Natural detail, no text, no watermark.", 1920, 1280)
                h = int(image_hash(jpeg), 16)
                if any(bin(h ^ x).count("1") <= 10 for x in hashes):
                    print(f"[buang] terlalu mirip: {nama}")
                    continue
                hashes.append(h)
                (folder / nama).write_bytes(to_bytes(upscale(open_rgb(jpeg), min_pixels=4_200_000), "JPEG"))
            meta.append([nama, k["title"][:200], ", ".join(k["keywords"][:45]), "", ""])
            # Disimpan tiap gambar agar tidak hilang bila kuota habis di tengah jalan.
            (folder / "prompts.txt").write_text("\n".join(prompts), encoding="utf-8")
            with (folder / "metadata.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
                w.writerows(meta)
        row["status"] = "dibuat"
        tulis(rows)


if __name__ == "__main__":
    if os.getenv("AKSI", "tema") == "tema":
        cari_tema(gemini)
    else:
        ai = CloudflareAI() if os.getenv("GAMBAR", "flux") == "flux" else None
        buat(gemini, ai, min(int(os.getenv("JUMLAH") or 1), 3))
