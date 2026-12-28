import base64, io, os
import requests
from PIL import Image
from .art import cutout, open_rgb

API = "https://api.printify.com/v1"


class Printify:
    def __init__(self, token=None):
        self.headers = {"Authorization": f"Bearer {token or os.environ['PRINTIFY_TOKEN']}",
                        "User-Agent": "ai-design-automation"}

    def _call(self, method, path, **kw):
        # Tanpa retry otomatis pada POST agar produk tidak terbuat ganda.
        r = requests.request(method, API + path, headers=self.headers, timeout=120, **kw)
        if not r.ok:
            raise RuntimeError(f"Printify {r.status_code} {path}: {r.text[:300]}")
        return r.json() if r.content else {}

    def shops(self):
        return self._call("GET", "/shops.json")

    def blueprints(self):
        return self._call("GET", "/catalog/blueprints.json")

    def providers(self, bp):
        return self._call("GET", f"/catalog/blueprints/{bp}/print_providers.json")

    def variants(self, bp, pp):
        return self._call("GET", f"/catalog/blueprints/{bp}/print_providers/{pp}/variants.json")["variants"]

    def upload(self, name, png):
        return self._call("POST", "/uploads/images.json", json={
            "file_name": name, "contents": base64.b64encode(png).decode()})["id"]

    def create(self, shop, payload):
        return self._call("POST", f"/shops/{shop}/products.json", json=payload)

    def publish(self, shop, product_id):
        self._call("POST", f"/shops/{shop}/products/{product_id}/publish.json", json={
            "title": True, "description": True, "images": True, "variants": True, "tags": True})


def print_file(jpeg, width, height, transparent=False):
    """Perbesar desain ke ukuran area cetak (latar transparan bila rasio berbeda)."""
    art = open_rgb(jpeg)
    art = cutout(art) if transparent else art.convert("RGBA")
    scale = min(width / art.width, height / art.height)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(art, ((width - art.width) // 2, (height - art.height) // 2))
    out = io.BytesIO()
    canvas.save(out, "PNG", optimize=True)
    return out.getvalue()
