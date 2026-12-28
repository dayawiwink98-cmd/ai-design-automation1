"""Gumroad API v2: jual desain sebagai file unduhan digital."""
import os
import requests

API = "https://api.gumroad.com/v2"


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

    def enable(self, product_id):
        self._call("PUT", f"/products/{product_id}/enable")
