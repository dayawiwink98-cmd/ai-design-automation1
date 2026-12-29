"""Buat beberapa desain sekaligus untuk Gumroad dan/atau Adobe Stock."""
import os, sys
from datetime import datetime, timezone
from . import main as m


def batch(cfg, ai, clients, platforms, jumlah, mode, data="data", out="output"):
    today = datetime.now(timezone.utc).date().isoformat()
    failures = 0
    for name in platforms:
        used = sum(m.succeeded(i, today) for i in m.load(f"{data}/state_{name}.json", {"items": []})["items"])
        one = {**cfg, "max_per_day": used + jumlah, "candidates": 2,
               "auto_targets": [name] if name == "gumroad" else [],
               "manual_exports": [name] if name != "gumroad" else []}
        failures += m.run_all(one, ai, clients, mode, data, out)
    return failures


if __name__ == "__main__":
    mode = os.getenv("MODE", "dry-run")
    pilih = os.getenv("PLATFORM", "keduanya")
    platforms = ["gumroad", "adobe_stock"] if pilih == "keduanya" else [pilih]
    jumlah = min(max(int(os.getenv("JUMLAH") or 1), 1), 5)  # dibatasi demi kuota gratis
    cfg = m.load("config.json", None)
    clients = {}
    if mode != "dry-run" and "gumroad" in platforms:
        clients["gumroad"] = ("gumroad", m.Gumroad(), None)
    if batch(cfg, m.CloudflareAI(), clients, platforms, jumlah, mode):
        sys.exit(1)
