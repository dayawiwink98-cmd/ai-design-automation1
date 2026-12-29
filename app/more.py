"""Produk tambahan tanpa AI: PDF + paket pola (Gumroad) dan pola seamless (Adobe Stock)."""
import csv, io, os, random, sys, zipfile
from pathlib import Path
from PIL import Image, ImageDraw
from .budget import page, table
from .gumroad import Gumroad
from .main import load, save

SIZE = 2400  # 5,76 MP (Adobe minimal 4 MP)
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def bookkeeping():
    a, d = page("Daily Sales Record")
    table(d, 230, "Sales", [("Date", 150), ("Product", 450), ("Qty", 100), ("Price", 180), ("Total", 180)], 27)
    b, d = page("Stock and Cash Flow")
    y = table(d, 230, "Inventory", [("Item", 460), ("In", 150), ("Out", 150), ("Left", 150), ("Note", 150)], 13)
    table(d, y, "Cash flow", [("Date", 160), ("Description", 420), ("Money in", 160), ("Money out", 160), ("Balance", 160)], 11)
    return [a, b]


def meals():
    a, d = page("Weekly Meal Planner")
    table(d, 230, "Meals", [("Day", 180), ("Breakfast", 290), ("Lunch", 290), ("Dinner", 300)], 7, DAYS, 170)
    b, d = page("Grocery List")
    table(d, 230, "Shopping", [("Item", 620), ("Qty", 160), ("Estimate", 180), ("Done", 100)], 27)
    return [a, b]


def study():
    a, d = page("Study Planner")
    y = table(d, 230, "This week", [("Day", 220), ("Subject", 360), ("Task", 480)], 7, DAYS, 70)
    table(d, y, "Exams and deadlines", [("Date", 220), ("Subject", 360), ("Details", 480)], 10)
    return [a]


PDFS = {
    "bookkeeping": (bookkeeping, "Small Business Bookkeeping Printable (PDF)", "Sales record, inventory and cash flow pages, A4."),
    "meal-planner": (meals, "Weekly Meal Planner and Grocery List (PDF)", "Plan a week of meals and write the shopping list, A4."),
    "study-planner": (study, "Printable Study Planner for Students (PDF)", "Weekly study tasks plus exams and deadlines, A4."),
}

PALETTES = [["#f4efe6", "#c8553d", "#f28f3b", "#588b8b"], ["#12343b", "#e1b382", "#c89666", "#2d545e"],
            ["#fdf6ec", "#84a98c", "#52796f", "#e07a5f"]]


def pattern(kind, seed):
    """Pola seamless: tiap bentuk juga digambar di sisi seberang."""
    r = random.Random(seed)
    bg, *colors = PALETTES[seed % len(PALETTES)]
    cell = SIZE // 8
    img = Image.new("RGB", (SIZE * 2, SIZE * 2), bg)
    d = ImageDraw.Draw(img)
    for gx in range(8):
        for gy in range(8):
            cx, cy = gx * cell + cell // 2, gy * cell + cell // 2
            if kind == "terrazzo":
                cx, cy = cx + r.randint(-90, 90), cy + r.randint(-90, 90)
            c1, c2 = r.sample(colors, 2)
            s, turn = int(cell * r.uniform(.32, .46)), r.randrange(4) * 90
            for dx in (-SIZE, 0, SIZE):
                for dy in (-SIZE, 0, SIZE):
                    x, y = (cx + dx) * 2, (cy + dy) * 2
                    k = s * 2
                    box = [x - k, y - k, x + k, y + k]
                    if kind == "arches":
                        d.pieslice(box, 180, 360, fill=c1)
                        d.pieslice([x - k // 2, y - k // 2, x + k // 2, y + k // 2], 180, 360, fill=c2)
                    elif kind == "petals":
                        d.pieslice(box, turn, turn + 90, fill=c1)
                        d.pieslice(box, turn + 180, turn + 270, fill=c2)
                    else:
                        d.regular_polygon((x, y, k * .7), 3 + (gx * 3 + gy) % 4, rotation=turn + s, fill=c1)
                        d.ellipse([x + k * .5, y + k * .5, x + k * .8, y + k * .8], fill=c2)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def patterns(out):
    folder = Path(out, "upload_manual", "adobe_stock")
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    with (folder / "patterns.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
        for n, (kind, seed) in enumerate([(k, s) for k in ("arches", "petals", "terrazzo") for s in (0, 1)], 1):
            path = folder / f"pattern-{n}-{kind}.jpg"
            pattern(kind, seed).save(path, "JPEG", quality=95)
            files.append(path)
            tone = ["warm cream", "dark teal", "sage"][seed % 3]
            w.writerow([path.name, f"Seamless geometric {kind} pattern, {tone} background",
                        f"seamless, pattern, geometric, {kind}, abstract, background, wallpaper, textile, retro, {tone}", "", ""])
    return files


def sell(api, state, path, key, title, desc, filename, data, mode):
    if mode == "dry-run" or key in state:
        print(f"[berkas] {key}" + (f" (sudah diunggah: {state[key]})" if key in state else ""))
        return
    pid = api.create(title, 300)  # $3.00
    state[key] = "created"
    save(path, state)  # catat dulu agar tidak dibuat ganda
    url = api.upload(filename, data)
    api.attach(pid, url, filename, desc + " Digital download.", ["printable", "digital download", "design"])
    state[key] = "draft"
    if mode == "publish":
        save(path, state)
        api.enable(pid)
        state[key] = "published"
    save(path, state)
    print(f"[ok] {key}: {state[key]}")


def run(paket, mode, api, state_path="data/more.json", out="output"):
    state = load(state_path, {})
    files = patterns(out)  # selalu dibuat: dipakai Adobe dan paket Gumroad
    if paket == "adobe":
        print(f"[berkas] {len(files)} pola Adobe")
        return
    folder = Path(out, "more")
    folder.mkdir(parents=True, exist_ok=True)
    for key, (make, title, desc) in PDFS.items():
        pages = make()
        buf = io.BytesIO()
        pages[0].save(buf, "PDF", resolution=150, save_all=True, append_images=pages[1:])
        Path(folder, f"{key}.pdf").write_bytes(buf.getvalue())
        pages[0].resize((620, 877)).save(folder / f"{key}-cover.jpg")
        sell(api, state, state_path, key, title, desc, f"{key}.pdf", buf.getvalue(), mode)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in files:
            z.write(f, f.name)
    Path(folder, "pattern-pack.zip").write_bytes(buf.getvalue())
    sell(api, state, state_path, "pattern-pack", "6 Seamless Geometric Patterns (JPG, 2400px)",
         "Six repeatable geometric patterns, 2400 x 2400 px JPG.", "pattern-pack.zip", buf.getvalue(), mode)


if __name__ == "__main__":
    mode, paket = os.getenv("MODE", "dry-run"), os.getenv("PAKET", "semua")
    if mode not in ("dry-run", "draft", "publish"):
        sys.exit("MODE tidak dikenal")
    api = Gumroad() if mode != "dry-run" and paket != "adobe" else None
    run(paket, mode, api)
