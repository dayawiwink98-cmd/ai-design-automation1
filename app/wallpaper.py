"""Paket 10 wallpaper anime/hero ORISINAL: buat, unggah ke Gumroad, pasang sampul."""
import io, os, random, sys, zipfile
from pathlib import Path
from PIL import Image
from .ai import CloudflareAI
from .gumroad import Gumroad, compose
from .main import load
from .more import sell

STATE = "data/wallpaper.json"
TOKOH = ["an adult swordswoman with silver hair", "an adult wandering swordsman in a dark blue kimono",
         "an adult mage with a glowing staff", "a masked city guardian in a teal and black suit",
         "a lightning hero in white and gold armor", "a knight with a glowing blue visor",
         "an adult space pilot in an orange flight jacket", "a friendly giant robot",
         "a fire spirit fox", "an adult ocean guardian with a trident",
         "an adult archer with a green hooded cloak", "a mechanical dragon"]
LATAR = ["on a cliff at sunset", "under falling cherry blossoms", "among floating lanterns at night",
         "on a rooftop above a neon skyline", "under storm clouds", "in a misty forest",
         "before a giant ringed planet", "in a flower field", "over snowy mountains", "in deep sea light rays"]
STYLE = ("original character design, anime illustration style, vertical phone wallpaper, "
         "subject in the lower two thirds, calm space on top, cinematic lighting, clean line art, "
         "rich colors, no text, no logo, no watermark, no emblem")


def judul(n):
    return f"10 Original Anime and Hero Phone Wallpapers Vol. {n}"


def buat(mode):
    ai = CloudflareAI()
    state = load(STATE, {})
    n = len(state) + 1
    folder = Path("output", "wallpaper")
    folder.mkdir(parents=True, exist_ok=True)
    buf, pertama = io.BytesIO(), None
    with zipfile.ZipFile(buf, "w") as z:
        for i, (tokoh, latar) in enumerate(zip(random.sample(TOKOH, 10), random.sample(LATAR, 10)), 1):
            data = ai.image(f"{tokoh} {latar}, {STYLE}", 768, 1344)
            img = Image.open(io.BytesIO(data)).convert("RGB")
            img = img.resize((1080, round(img.height * 1080 / img.width)), Image.LANCZOS)
            path = folder / f"wallpaper-{i:02d}.jpg"
            img.save(path, quality=94)
            z.write(path, path.name)
            pertama = pertama or img
            print(f"[ok] gambar {i}/10")
    if mode == "dry-run":
        print("[berkas] cek hasilnya di artifact")
        return
    Path("gambar").mkdir(exist_ok=True)
    for kind, size in (("sampul", (1280, 720)), ("thumbnail", (600, 600))):
        Path("gambar", f"wallpaper-{n}-{kind}.jpg").write_bytes(compose(pertama, judul(n), size))
    desc = ("10 original anime and hero phone wallpapers, 1080 px wide JPG. Artwork created with AI tools. "
            "10 wallpaper HP anime dan hero orisinal, JPG. Dibuat dengan AI.")
    sell(Gumroad(), state, STATE, f"vol-{n}", judul(n), desc, f"anime-wallpapers-vol-{n}.zip", buf.getvalue(), mode)


def pasang():
    from .images import semua_produk
    api = Gumroad()
    base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ['SHA']}/gambar"
    nomor = {judul(int(k.split("-")[1])): k.split("-")[1] for k in load(STATE, {})}
    for p in semua_produk(api):
        n = nomor.get(p["name"])
        if not n:
            continue
        for kind, endpoint, filled in (("sampul", "covers", p.get("covers")),
                                       ("thumbnail", "thumbnail", p.get("thumbnail_url"))):
            if filled or not Path("gambar", f"wallpaper-{n}-{kind}.jpg").exists():
                continue
            api._call("POST", f"/products/{p['id']}/{endpoint}", json={"url": f"{base}/wallpaper-{n}-{kind}.jpg"})
            print(f"[ok] vol {n}: {kind} terpasang")


if __name__ == "__main__":
    if sys.argv[1:] == ["pasang"]:
        pasang()
    else:
        mode = os.getenv("MODE", "dry-run")
        if mode not in ("dry-run", "draft", "publish"):
            sys.exit("MODE tidak dikenal")
        buat(mode)
