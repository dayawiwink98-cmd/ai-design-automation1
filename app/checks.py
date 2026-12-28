"""Gerbang kualitas. Prinsipnya fail-closed: ragu berarti ditolak."""
import io, re
from PIL import Image, ImageStat
from .ai import parse_json

VISION_PROMPT = """You are a strict reviewer for a print-on-demand shop.
Intended listing title: {title}
Look at the image and reply with JSON only:
{{"has_text": bool, "has_logo_or_brand": bool, "has_known_character_or_real_person": bool,
"imitates_known_artist_or_artwork": bool, "unsafe": bool, "has_defects": bool,
"matches_title": bool, "quality": integer 1-10, "reason": "short"}}"""

MUST_BE_FALSE = ["has_text", "has_logo_or_brand", "has_known_character_or_real_person",
                 "imitates_known_artist_or_artwork", "unsafe", "has_defects"]


def check_text(listing, blocklist):
    errors = []
    title, desc, tags = listing.get("title"), listing.get("description"), listing.get("tags")
    if not isinstance(title, str) or not 10 <= len(title) <= 120:
        errors.append("panjang judul harus 10-120")
    if not isinstance(desc, str) or len(desc) < 40:
        errors.append("deskripsi terlalu pendek")
    if not isinstance(tags, list) or not 3 <= len(tags) <= 13:
        errors.append("tag harus 3-13 buah")
    text = " ".join([str(title), str(desc), str(tags), str(listing.get("image_prompt"))]).lower()
    for word in blocklist:
        if re.search(rf"\b{re.escape(word.lower())}\b", text):
            errors.append(f"kata terlarang: {word}")
    return errors


def image_hash(data):
    px = list(Image.open(io.BytesIO(data)).convert("L").resize((9, 8)).getdata())
    bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0"
                   for r in range(8) for c in range(8))
    return f"{int(bits, 2):016x}"


def check_image(data, seen_hashes, min_side=1000):
    errors = []
    img = Image.open(io.BytesIO(data))
    if min(img.size) < min_side:
        errors.append(f"resolusi terlalu kecil: {img.size}")
    if ImageStat.Stat(img.convert("L")).stddev[0] < 12:
        errors.append("gambar nyaris polos")
    h = int(image_hash(data), 16)
    if any(bin(h ^ int(s, 16)).count("1") <= 5 for s in seen_hashes):
        errors.append("mirip desain sebelumnya")
    return errors


def check_vision(ai, data, title, min_quality):
    v = parse_json(ai.chat(VISION_PROMPT.format(title=title), image_jpeg=data))
    errors = [f"vision: {k}" for k in MUST_BE_FALSE if v.get(k) is not False]
    if v.get("matches_title") is not True:
        errors.append("vision: tidak sesuai judul")
    q = v.get("quality")
    if not isinstance(q, int) or q < min_quality:
        errors.append(f"vision: kualitas {q}")
    return errors


IP_PROMPT = """You are an intellectual property screener. Be suspicious.
Does this artwork resemble any existing character, mascot, brand, logo, franchise,
famous artwork or living artist's signature style? Reply with JSON only:
{"resembles": [names, empty if none], "risk": "none" | "low" | "high"}"""

DEFECT_PROMPT = """Inspect this {view} of an illustration for generation errors:
extra, missing or fused limbs, eyes or fingers; distorted faces; broken or floating
objects; garbled lettering; watermarks; smudges. {note}
Reply with JSON only: {{"defects": [short descriptions, empty if none]}}"""


def views(data):
    """Gambar utuh + 4 potongan diperbesar agar cacat kecil terlihat."""
    yield "full image", data
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.width // 2, img.height // 2
    for y in (0, h):
        for x in (0, w):
            out = io.BytesIO()
            img.crop((x, y, x + w, y + h)).resize((w * 2, h * 2)).save(out, "JPEG", quality=92)
            yield "zoomed crop", out.getvalue()


def check_ip(ai, data):
    v = parse_json(ai.chat(IP_PROMPT, image_jpeg=data))
    if v.get("resembles") != [] or v.get("risk") != "none":
        return [f"hak cipta: mirip {v.get('resembles')} (risiko {v.get('risk')})"]
    return []


def check_defects(ai, data):
    for view, part in views(data):
        note = "Objects cut off by the crop edge are NOT defects." if view == "zoomed crop" else ""
        v = parse_json(ai.chat(DEFECT_PROMPT.format(view=view, note=note), image_jpeg=part))
        if v.get("defects") != []:
            return [f"cacat ({view}): {v.get('defects')}"]
    return []
