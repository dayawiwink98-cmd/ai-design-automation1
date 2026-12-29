"""Planner usaha (Indonesia), halaman mewarnai, dan paket wallpaper/mewarnai."""
import io, os, random, sys, zipfile
from pathlib import Path
from PIL import Image
from .ai import CloudflareAI
from .budget import page, table
from .gumroad import Gumroad
from .main import load
from .more import sell

SUBJEK = ["a smiling cat in a garden", "a little boat on calm water", "a friendly elephant with balloons",
          "a rocket among stars", "a turtle and fish in a coral reef", "a house with a big tree",
          "a butterfly on flowers", "a rabbit reading a book", "a train passing hills", "an owl on a branch",
          "a whale under the clouds", "a puppy with a ball"]


def planner():
    hasil = []
    for judul, kepala, baris in [
        ("Catatan Penjualan", [("Tanggal", 150), ("Barang", 450), ("Jml", 100), ("Harga", 180), ("Total", 180)], 27),
        ("Stok Barang", [("Barang", 460), ("Masuk", 150), ("Keluar", 150), ("Sisa", 150), ("Ket.", 150)], 27),
        ("Utang (kita berutang)", [("Nama", 360), ("Tanggal", 180), ("Jumlah", 200), ("Jatuh tempo", 200), ("Lunas", 120)], 27),
        ("Piutang (pelanggan berutang)", [("Nama", 360), ("Tanggal", 180), ("Jumlah", 200), ("Jatuh tempo", 200), ("Lunas", 120)], 27),
    ]:
        img, d = page(judul)  # baris "Month / Year" bawaan ditimpa versi Indonesia
        d.rectangle([80, 165, 700, 210], fill="white")
        d.text((90, 170), "Bulan / Tahun: ______________", fill=(31, 61, 56), font_size=26)
        table(d, 230, "", kepala, baris)
        hasil.append(img)
    return hasil


def pdf(pages):
    buf = io.BytesIO()
    pages[0].save(buf, "PDF", resolution=150, save_all=True, append_images=pages[1:])
    return buf.getvalue()


def mewarnai(ai, out, jumlah=5):
    folder = Path(out, "mewarnai")
    folder.mkdir(parents=True, exist_ok=True)
    for subjek in random.sample(SUBJEK, jumlah):
        data = ai.image(f"children's coloring book page, {subjek}, thick clean black outlines, "
                        "pure white background, large simple shapes, no shading, no gray, no text", 1088, 1536)
        img = Image.open(io.BytesIO(data)).convert("L").point(lambda p: 255 if p > 170 else 0)
        img.save(folder / f"{subjek.replace(' ', '-')}.png")
        print(f"[ok] {subjek}")


def gambar(folder):
    files = sorted(p for p in Path(folder).glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if len(files) < 10:
        sys.exit(f"Folder {folder}/ berisi {len(files)} gambar; butuh minimal 10")
    return files[:10]


def halaman_a4(path):
    canvas = Image.new("L", (1240, 1754), 255)
    art = Image.open(path).convert("L")
    art.thumbnail((1100, 1600), Image.LANCZOS)
    canvas.paste(art, ((1240 - art.width) // 2, (1754 - art.height) // 2))
    return canvas


def run(aksi, mode, api, ai=None, state_path="data/extra.json", out="output"):
    if aksi == "mewarnai":
        return mewarnai(ai, out)
    if aksi == "planner":
        judul, nama, data = ("Planner Usaha Kecil - Printable A4 (Bahasa Indonesia)", "planner-usaha.pdf", pdf(planner()))
        desc = "Catatan penjualan, stok, utang, dan piutang. PDF 4 halaman."
    elif aksi == "paket-mewarnai":
        judul, nama, data = ("10 Kids Coloring Pages - Printable A4 PDF", "coloring-pages.pdf",
                             pdf([halaman_a4(p) for p in gambar("mewarnai")]))
        desc = "Ten coloring pages for children. Artwork created with AI tools."
    else:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for p in gambar("wallpapers"):
                z.write(p, p.name)
        judul, nama, data = "10 Aesthetic Phone Wallpapers", "wallpaper-pack.zip", buf.getvalue()
        desc = "Ten vertical phone wallpapers. Artwork created with AI tools."
    Path(out, "extra").mkdir(parents=True, exist_ok=True)
    Path(out, "extra", nama).write_bytes(data)
    sell(api, load(state_path, {}), state_path, aksi, judul, desc, nama, data, mode)


if __name__ == "__main__":
    mode, aksi = os.getenv("MODE", "dry-run"), os.getenv("AKSI", "planner")
    if mode not in ("dry-run", "draft", "publish"):
        sys.exit("MODE tidak dikenal")
    api = Gumroad() if mode != "dry-run" and aksi != "mewarnai" else None
    run(aksi, mode, api, CloudflareAI() if aksi == "mewarnai" else None)
