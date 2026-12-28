"""Pengolahan gambar: pembesaran tajam dan latar transparan untuk stiker."""
import io, math
from PIL import Image, ImageDraw, ImageFilter


def open_rgb(data):
    return Image.open(io.BytesIO(data)).convert("RGB")


def upscale(img, long_side=0, min_pixels=0):
    """Perbesar tanpa mengubah rasio."""
    f = max(1, long_side / max(img.size), math.sqrt(min_pixels / (img.width * img.height)))
    big = img.resize((math.ceil(img.width * f), math.ceil(img.height * f)), Image.LANCZOS)
    return big.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))


def cutout(img, thresh=28):
    """Hapus latar putih yang tersambung ke tepi; putih di dalam objek tetap ada."""
    work = img.convert("RGB").copy()
    w, h = work.size
    key = (255, 0, 254)
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1),
               (0, h // 2), (w - 1, h // 2)]:
        px = work.getpixel(xy)
        if px != key and min(px) >= 225:
            ImageDraw.floodfill(work, xy, key, thresh=thresh)
    rgba = img.convert("RGBA")
    alpha = Image.new("L", img.size)
    alpha.putdata([0 if p == key else 255 for p in work.getdata()])
    rgba.putalpha(alpha.filter(ImageFilter.MinFilter(3)))
    return rgba
