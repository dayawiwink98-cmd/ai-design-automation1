"""Paket stiker, poster, desain kaos, dan pola ORISINAL: buat, unggah, pasang sampul."""
import io, os, random, sys, zipfile
from pathlib import Path
from PIL import Image, ImageOps
from .ai import CloudflareAI
from .art import cutout
from .gumroad import Gumroad, compose
from .images import semua_produk
from .main import load
from .more import sell

STATE = "data/designs.json"
UMUM = "original artwork, no text, no logo, no watermark, no brands, no known characters"
JENIS = {
    "stiker": ("Cute Sticker Designs", (1024, 1024), "die-cut sticker, {s}, thick white border, flat colors, plain white background",
               ["a sleepy capybara with tea", "a happy avocado", "a frog with a tiny umbrella", "a round red panda",
                "a cat in a ramen bowl", "a smiling cloud", "a bee carrying a flower", "an otter with a shell"]),
    "poster": ("Wall Art Posters", (1024, 1536), "minimalist wall art poster, {s}, limited palette, soft texture",
               ["mountain lake at dawn", "olive branch in a clay vase", "ocean waves and a low sun", "desert arches",
                "pine forest in mist", "lemons on a blue table", "wildflower meadow", "a quiet lighthouse"]),
    "kaos": ("T-Shirt Illustrations", (1024, 1024), "vintage t-shirt illustration, {s}, centered, bold outlines, pure white background",
             ["a mountain camping scene", "a surfing turtle", "a howling wolf head", "a retro motorbike",
              "a coffee cup with plants", "a koi fish", "an astronaut skateboarding", "a tiger head"]),
    "pola": ("Mirrored Patterns", (1024, 1024), "flat decorative pattern tile, {s}, evenly spread, harmonious colors",
             ["tropical leaves", "tiny daisies", "citrus slices", "geometric shells", "mushrooms and ferns",
              "stars and moons", "koi and ripples", "terracotta tiles"]),
}


def judul(key):
    jenis, n = key.split("-")
    return f"4 Original {JENIS[jenis][0]} Vol. {n}"


def olah(jenis, img):
    """Kembalikan (gambar, ekstensi)."""
    if jenis == "kaos":
        return cutout(img), "png"  # latar transparan
    if jenis == "pola":  # dicerminkan 2x2 agar tepinya menyambung
        kanvas = Image.new("RGB", (img.width * 2, img.height * 2))
        for x, bagian in ((0, img), (img.width, ImageOps.mirror(img))):
            kanvas.paste(bagian, (x, 0))
            kanvas.paste(ImageOps.flip(bagian), (x, img.height))
        return kanvas, "jpg"
    return img, "jpg"


def paket(jenis, mode, ai, api, state):
    _, size, prompt, subjek = JENIS[jenis]
    key = f"{jenis}-{sum(k.startswith(jenis + '-') for k in state) + 1}"
    folder = Path("output", "designs", key)
    folder.mkdir(parents=True, exist_ok=True)
    buf, contoh = io.BytesIO(), None
    with zipfile.ZipFile(buf, "w") as z:
        for i, s in enumerate(random.sample(subjek, 4), 1):
            data = ai.image(f"{prompt.format(s=s)}, {UMUM}", *size)
            asli = Image.open(io.BytesIO(data)).convert("RGB")
            hasil, ext = olah(jenis, asli)
            path = folder / f"{jenis}-{i}.{ext}"
            hasil.save(path, **({"quality": 94} if ext == "jpg" else {}))
            z.write(path, path.name)
            contoh = contoh or asli
            print(f"[ok] {key}: gambar {i}/4")
    if mode == "dry-run":
        return
    Path("gambar").mkdir(exist_ok=True)
    for kind, ukuran in (("sampul", (1280, 720)), ("thumbnail", (600, 600))):
        Path("gambar", f"{key}-{kind}.jpg").write_bytes(compose(contoh, judul(key), ukuran))
    desc = ("4 original designs. Artwork created with AI tools. "
            "4 desain orisinal, dibuat dengan AI.")
    sell(api, state, STATE, key, judul(key), desc, f"{key}.zip", buf.getvalue(), mode)


def pasang():
    base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ['SHA']}/gambar"
    api = Gumroad()
    nama = {judul(k): k for k in load(STATE, {})}
    for p in semua_produk(api):
        key = nama.get(p["name"])
        if not key:
            continue
        for kind, endpoint, ada in (("sampul", "covers", p.get("covers")),
                                    ("thumbnail", "thumbnail", p.get("thumbnail_url"))):
            if ada or not Path("gambar", f"{key}-{kind}.jpg").exists():
                continue
            api._call("POST", f"/products/{p['id']}/{endpoint}", json={"url": f"{base}/{key}-{kind}.jpg"})
            print(f"[ok] {key}: {kind} terpasang")


def main():
    mode, pilih = os.getenv("MODE", "dry-run"), os.getenv("JENIS", "semua")
    if mode not in ("dry-run", "draft", "publish"):
        sys.exit("MODE tidak dikenal")
    ai, state = CloudflareAI(), load(STATE, {})
    api = Gumroad() if mode != "dry-run" else None
    gagal = 0
    for jenis in (JENIS if pilih == "semua" else [pilih]):
        try:
            paket(jenis, mode, ai, api, state)
        except Exception as e:
            gagal += 1
            print(f"[gagal] {jenis}: {e}")
    if gagal:
        sys.exit(1)


if __name__ == "__main__":
    pasang() if sys.argv[1:] == ["pasang"] else main()
