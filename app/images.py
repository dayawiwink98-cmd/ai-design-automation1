"""Pasang sampul dan thumbnail ke draft buatan more.py, budget.py, dan extra.py lewat URL publik."""
import os, sys
from pathlib import Path
from PIL import Image
from .budget import TITLE as BUDGET_TITLE, build as budget_pages
from .extra import planner as planner_pages
from .gumroad import Gumroad, compose
from .more import PDFS, pattern

PACK_TITLE = "6 Seamless Geometric Patterns (JPG, 2400px)"
PLANNER_TITLE = "Planner Usaha Kecil - Printable A4 (Bahasa Indonesia)"
# Paket dari folder: sampul hanya dibuat jika folder di repo ada isinya.
FOLDER_PACKS = {"10 Kids Coloring Pages - Printable A4 PDF": ("paket-mewarnai", "mewarnai"),
                "10 Aesthetic Phone Wallpapers": ("paket-wallpaper", "wallpapers")}
SIZES = {"sampul": (1280, 720), "thumbnail": (600, 600)}
FOLDER = Path("gambar")
KEYS = {**{title: key for key, (_, title, _) in PDFS.items()}, PACK_TITLE: "pattern-pack",
        BUDGET_TITLE: "budget-planner",
        PLANNER_TITLE: "planner-usaha",
        **{title: key for title, (key, _) in FOLDER_PACKS.items()}}


def buat():
    FOLDER.mkdir(exist_ok=True)
    arts = {title: make()[0] for make, title, _ in PDFS.values()}
    arts[PACK_TITLE] = pattern("arches", 0)
    arts[BUDGET_TITLE] = budget_pages()[0]
    arts[PLANNER_TITLE] = planner_pages()[0]
    for title, (_, source) in FOLDER_PACKS.items():
        files = sorted(f for f in Path(source).glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
        if files:
            arts[title] = Image.open(files[0])
    for title, art in arts.items():
        for kind, size in SIZES.items():
            (FOLDER / f"{KEYS[title]}-{kind}.jpg").write_bytes(compose(art.convert("RGB"), title, size))
    print("[ok] gambar dibuat")


def semua_produk(api):
    path = "/products"
    while path:
        body = api._call("GET", path)
        yield from body.get("products", [])
        key = body.get("next_page_key")
        path = f"/products?page_key={key}" if key else None


def pasang():
    api = Gumroad()
    base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ['SHA']}/{FOLDER}"
    found = failures = 0
    for p in semua_produk(api):
        key = KEYS.get(p["name"])
        if not key:
            continue
        if not (FOLDER / f"{key}-sampul.jpg").exists():
            print(f"[lewati] {key}: gambar sumber tidak ada, pasang manual")
            continue
        found += 1
        for kind, endpoint, filled in (("sampul", "covers", p.get("covers")),
                                       ("thumbnail", "thumbnail", p.get("thumbnail_url"))):
            if filled:
                print(f"[lewati] {key}: {kind} sudah ada")
                continue
            try:
                api._call("POST", f"/products/{p['id']}/{endpoint}", json={"url": f"{base}/{key}-{kind}.jpg"})
                print(f"[ok] {key}: {kind} terpasang")
            except Exception as e:
                failures += 1
                print(f"[gagal] {key} {kind}: {e}")
    print(f"Produk yang cocok: {found}")
    if failures or not found:
        sys.exit(1)


if __name__ == "__main__":
    {"buat": buat, "pasang": pasang}[sys.argv[1]]()
