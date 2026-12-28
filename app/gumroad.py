"""Gumroad API v2: jual desain sebagai file unduhan digital."""
import base64, hashlib, io, os
import requests
from PIL import Image, ImageFilter, ImageOps

from .art import open_rgb

API = "https://api.gumroad.com/v2"


def _jpeg(img):
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90, dpi=(72, 72))
    return out.getvalue()


def preview_images(jpeg):
    """Cover mendatar 1280x720 dan thumbnail kotak 800x800."""
    art = open_rgb(jpeg)
    cover = ImageOps.fit(art, (1280, 720), Image.LANCZOS).filter(ImageFilter.GaussianBlur(30))
    front = ImageOps.contain(art, (1280, 720), Image.LANCZOS)
    cover.paste(front, ((1280 - front.width) // 2, (720 - front.height) // 2))
    # centering agak ke bawah: fokus wallpaper ada di dua pertiga bawah
    thumb = ImageOps.fit(art, (800, 800), Image.LANCZOS, centering=(0.5, 0.7))
    return _jpeg(cover), _jpeg(thumb)


class Gumroad:
    def __init__(self, token=None):
        self.headers = {"Authorization": f"Bearer {token or os.environ['GUMROAD_TOKEN']}"}

    def _call(self, method, path, data=None):
        # Harus form-encoded, bukan JSON. Tidak diulang otomatis (cegah ganda).
        r = requests.request(method, API + path, headers=self.headers, data=data, timeout=120)
        body = r.json() if "json" in r.headers.get("content-type", "") else {}
        if not r.ok or body.get("success") is False:
            raise RuntimeError(f"Gumroad {r.status_code} {path}: {r.text[:300]}")
        return body

    def create(self, name, price_cents):
        return self._call("POST", "/products", {
            "name": name, "price": price_cents, "native_type": "digital"})["product"]["id"]

    def upload(self, filename, content):
        pre = self._call("POST", "/files/presign", {"filename": filename, "file_size": len(content)})
        put = requests.put(pre["parts"][0]["presigned_url"], data=content, timeout=300)
        put.raise_for_status()  # berkas kita kecil: cukup satu bagian
        done = self._call("POST", "/files/complete", {
            "upload_id": pre["upload_id"], "key": pre["key"],
            "parts[][part_number]": 1, "parts[][etag]": put.headers["ETag"]})
        return done.get("file_url") or pre["file_url"]

    def attach(self, product_id, url, filename, description, tags):
        self._call("PUT", f"/products/{product_id}", [
            ("files[][url]", url), ("files[][name]", filename),
            ("description", description), *[("tags[]", t) for t in tags]])

    def _blob(self, filename, content):
        """Unggah gambar (direct upload), kembalikan signed id-nya."""
        res = self._call("POST", "/direct_uploads", {
            "blob[filename]": filename, "blob[byte_size]": len(content),
            "blob[checksum]": base64.b64encode(hashlib.md5(content).digest()).decode(),
            "blob[content_type]": "image/jpeg"})
        signed = res.get("signed_blob_id") or res.get("signed_id")
        if not signed or "direct_upload" not in res:
            raise RuntimeError(f"Gumroad direct_uploads: balasan tak dikenal, kunci {list(res)}")
        target = res["direct_upload"]
        requests.put(target["url"], data=content, headers=target["headers"],
                     timeout=300).raise_for_status()
        return signed

    def images(self, product_id, jpeg):
        cover, thumb = preview_images(jpeg)
        for kind, filename, content in (("covers", "cover.jpg", cover),
                                        ("thumbnail", "thumbnail.jpg", thumb)):
            self._call("POST", f"/products/{product_id}/{kind}",
                       {"signed_blob_id": self._blob(filename, content)})

    def enable(self, product_id):
        self._call("PUT", f"/products/{product_id}/enable")
