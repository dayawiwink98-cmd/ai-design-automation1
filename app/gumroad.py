"""Gumroad API v2: draft, file unduhan, sampul, dan thumbnail."""
import base64, hashlib, io, os, textwrap, zipfile
import requests
from PIL import Image, ImageDraw, ImageFont

API = "https://api.gumroad.com/v2"


def source_art(filename, content):
    """Ambil gambar contoh dari file produk (ZIP, PDF, atau gambar)."""
    if filename.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            content = z.read(next(n for n in z.namelist() if n.lower().endswith((".jpg", ".png"))))
    elif filename.endswith(".pdf"):
        content = content[content.index(b"\xff\xd8\xff"):]  # halaman pertama (JPEG)
    return Image.open(io.BytesIO(content)).convert("RGB")


def compose(art, title, size):
    """Sampul/thumbnail: judul di atas, pratinjau produk di bawahnya."""
    w, h = size
    canvas = Image.new("RGB", size, "#eef3f1")
    d = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=w // 24)
    lines = textwrap.wrap(title, 36)[:3]
    for i, line in enumerate(lines):
        d.text((w / 2, h * .05 + i * w / 19), line, font=font, fill="#1f3d38", anchor="ma")
    top = int(h * .08 + len(lines) * w / 19)
    preview = art.copy()
    preview.thumbnail((int(w * .9), int(h - top - h * .04)), Image.LANCZOS)
    canvas.paste(preview, ((w - preview.width) // 2, top))
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=90, dpi=(72, 72))
    return out.getvalue()


class Gumroad:
    def __init__(self, token=None):
        self.headers = {"Authorization": f"Bearer {token or os.environ['GUMROAD_TOKEN']}"}
        self.title, self.art = "", None

    def _call(self, method, path, data=None, json=None):
        # Tidak diulang otomatis (cegah produk ganda).
        r = requests.request(method, API + path, headers=self.headers, data=data, json=json, timeout=120)
        body = r.json() if "json" in r.headers.get("content-type", "") else {}
        if not r.ok or body.get("success") is False:
            raise RuntimeError(f"Gumroad {r.status_code} {path}: {r.text[:300]}")
        return body

    def create(self, name, price_cents):
        self.title, self.art = name, None
        # draft=true WAJIB: tanpa ini Gumroad langsung menerbitkan produk.
        return self._call("POST", "/products", {
            "name": name, "price": price_cents, "native_type": "digital",
            "draft": "true"})["product"]["id"]

    def upload(self, filename, content):
        try:
            self.art = source_art(filename, content)
        except Exception as e:
            print(f"::warning::Sampul tidak bisa dibuat: {e}")
        pre = self._call("POST", "/files/presign", {"filename": filename, "file_size": len(content)})
        put = requests.put(pre["parts"][0]["presigned_url"], data=content, timeout=300)
        put.raise_for_status()
        done = self._call("POST", "/files/complete", {
            "upload_id": pre["upload_id"], "key": pre["key"],
            "parts[][part_number]": 1, "parts[][etag]": put.headers["ETag"]})
        return done.get("file_url") or pre["file_url"]

    def attach(self, product_id, url, filename, description, tags):
        self._call("PUT", f"/products/{product_id}", [
            ("files[][url]", url), ("files[][name]", filename),
            ("description", description), *[("tags[]", t) for t in tags]])
        if self.art is None:
            return
        for kind, endpoint, size in (("sampul", "covers", (1280, 720)), ("thumbnail", "thumbnail", (600, 600))):
            try:
                blob = self.image_blob(f"{kind}.jpg", compose(self.art, self.title, size))
                self._call("POST", f"/products/{product_id}/{endpoint}", json={"signed_blob_id": blob})
                print(f"[ok] {kind} terpasang")
            except Exception as e:  # produk tetap jadi draft walau gambar gagal
                print(f"::warning::{kind} gagal, tambahkan manual: {e}")

    def image_blob(self, filename, data):
        res = self._call("POST", "/direct_uploads", json={"purpose": "media", "blob": {
            "filename": filename, "byte_size": len(data), "content_type": "image/jpeg",
            "checksum": base64.b64encode(hashlib.md5(data).digest()).decode()}})
        target = res["direct_upload"]
        requests.put(target["url"], data=data, headers=target["headers"], timeout=120).raise_for_status()
        return res["signed_blob_id"]

    def enable(self, product_id):
        self._call("PUT", f"/products/{product_id}/enable")
