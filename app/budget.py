"""Budget Planner PDF (A4, 5 halaman) untuk Gumroad. Tanpa AI, tanpa kuota."""
import io, os, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .gumroad import Gumroad
from .main import load, save

PRICE_CENTS = 500  # $5.00
W, H, M = 1240, 1754, 90
INK, LINE, SOFT = (31, 61, 56), (168, 188, 183), (226, 240, 236)
TITLE = "Monthly Budget Planner - Printable A4 PDF"
DESC = ("Five printable A4 pages: monthly budget, expense log, bill and debt tracker, "
        "savings goals, and year summary. Digital download, no physical item.")
MONTHS = "January February March April May June July August September October November December".split()


def text(d, xy, s, size=24):
    d.text(xy, s, fill=INK, font=ImageFont.load_default(size=size))


def table(d, top, heading, cols, rows, labels=(), row_h=48):
    """cols = [(judul, lebar)]. Kembalikan posisi y di bawah tabel."""
    text(d, (M, top), heading, 32)
    top += 50
    right = M + sum(w for _, w in cols)
    bottom = top + row_h * (rows + 1)
    d.rectangle([M, top, right, top + row_h], fill=SOFT)
    for r in range(rows + 2):
        d.line([M, top + r * row_h, right, top + r * row_h], fill=LINE, width=2)
    x = M
    for name, width in cols:
        text(d, (x + 10, top + 12), name, 22)
        d.line([x, top, x, bottom], fill=LINE, width=2)
        x += width
    d.line([right, top, right, bottom], fill=LINE, width=2)
    for r, label in enumerate(labels):
        text(d, (M + 10, top + row_h * (r + 1) + 12), label, 22)
    return bottom + 45


def page(title):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    text(d, (M, M), title, 56)
    text(d, (M, M + 80), "Month / Year: ______________", 26)
    return img, d


def build():
    money = [("Item", 460), ("Planned", 200), ("Actual", 200), ("Difference", 200)]
    pages = []
    img, d = page("Monthly Budget")
    y = table(d, 230, "Income", money, 4)
    y = table(d, y, "Fixed expenses", money, 8, ["Rent / mortgage", "Utilities", "Internet / phone", "Insurance"])
    table(d, y, "Variable expenses", money, 9, ["Groceries", "Transport", "Health", "Entertainment"])
    pages.append(img)

    img, d = page("Expense Log")
    table(d, 230, "Daily spending", [("Date", 150), ("Description", 500), ("Category", 250), ("Amount", 160)], 27)
    pages.append(img)

    img, d = page("Bills and Debts")
    y = table(d, 230, "Bills", [("Bill", 500), ("Due date", 200), ("Amount", 240), ("Paid", 120)], 13)
    table(d, y, "Debts", [("Creditor", 400), ("Balance", 230), ("Payment", 230), ("Remaining", 200)], 9)
    pages.append(img)

    img, d = page("Savings Goals")
    y = 230
    for n in (1, 2, 3):
        y = table(d, y, f"Goal {n}: ____________   Target: ________",
                  [("Date", 220), ("Deposit", 280), ("Total saved", 280), ("Note", 280)], 6)
    pages.append(img)

    img, d = page("Year Summary")
    table(d, 230, "Twelve months at a glance",
          [("Month", 300), ("Income", 260), ("Expenses", 260), ("Saved", 240)], 12, MONTHS, row_h=80)
    pages.append(img)
    return pages


def run(mode, api, state_path="data/budget.json", out="output/budget"):
    pages = build()
    buf = io.BytesIO()
    pages[0].save(buf, "PDF", resolution=150, save_all=True, append_images=pages[1:])
    Path(out).mkdir(parents=True, exist_ok=True)
    Path(out, "budget-planner.pdf").write_bytes(buf.getvalue())
    for n, img in enumerate(pages, 1):  # pratinjau, bisa dipakai sebagai sampul
        img.resize((620, 877)).save(Path(out, f"preview-{n}.jpg"))
    state = load(state_path, {})
    if mode == "dry-run" or state:
        print("[berkas] dibuat" + (f"; sudah pernah diunggah: {state}" if state else ""))
        return
    pid = api.create(TITLE, PRICE_CENTS)
    state.update(id=pid, status="created")
    save(state_path, state)  # catat dulu agar tidak dibuat ganda
    url = api.upload("budget-planner.pdf", buf.getvalue())
    api.attach(pid, url, "budget-planner.pdf", DESC, ["budget", "planner", "printable"])
    state["status"] = "draft"
    if mode == "publish":
        save(state_path, state)
        api.enable(pid)
        state["status"] = "published"
    save(state_path, state)
    print(f"[ok] budget planner: {state['status']}")


if __name__ == "__main__":
    mode = os.getenv("MODE", "dry-run")
    if mode not in ("dry-run", "draft", "publish"):
        sys.exit("MODE tidak dikenal")
    run(mode, Gumroad() if mode != "dry-run" else None)
