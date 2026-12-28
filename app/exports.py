"""Paket unggah MANUAL untuk platform yang melarang/tidak menyediakan upload otomatis."""
import csv, io, zipfile
from pathlib import Path
from .art import cutout, open_rgb, upscale


def to_bytes(img, fmt):
    out = io.BytesIO()
    img.save(out, fmt, **({"quality": 95} if fmt == "JPEG" else {}))
    return out.getvalue()


def digital_zip(jpeg, listing):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("artwork.jpg", to_bytes(upscale(open_rgb(jpeg), 3840), "JPEG"))
        z.writestr("README.txt", f"{listing['title']}\nArtwork created with AI tools.\n")
    return out.getvalue()


def export(platform, jpeg, listing, name, root):
    folder = Path(root, "upload_manual", platform)
    folder.mkdir(parents=True, exist_ok=True)
    if platform == "adobe_stock":  # minimal 4 MP
        ext, data = "jpg", to_bytes(upscale(open_rgb(jpeg), min_pixels=4_200_000), "JPEG")
    else:  # PNG latar transparan untuk stiker/kaus
        ext, data = "png", to_bytes(cutout(upscale(open_rgb(jpeg), 3000)), "PNG")
    Path(folder, f"{name}.{ext}").write_bytes(data)
    sheet = folder / "metadata.csv"
    new = not sheet.exists()
    with sheet.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"]
                       if platform == "adobe_stock" else ["Filename", "Title", "Tags", "Description"])
        tags = ", ".join(listing["tags"])
        w.writerow([f"{name}.{ext}", listing["title"], tags, "", ""] if platform == "adobe_stock"
                   else [f"{name}.{ext}", listing["title"], tags,
                         listing["description"] + " Artwork created with AI tools."])
