import argparse, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

from . import checks
from .ai import CloudflareAI, parse_json
from .exports import digital_zip, export
from .gumroad import Gumroad
from .printify import Printify, print_file

LISTING_PROMPT = """Create one ORIGINAL design concept about: {topic}
Style required by the target marketplace: {style}
No brands, trademarks, characters, real people, artist names, slogans or any text in the art.
Reply with JSON only:
{{"title": "English product title, 10-120 chars", "description": "2-3 honest sentences",
"tags": ["5 to 10 short tags"], "image_prompt": "60-90 words written like an art director: subject and pose, composition, 3-5 named colors, lighting, texture, medium; follow the required style; no text"}}"""


def load(path, default):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else default


def save(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False))


JUDGE_PROMPT = """You are a demanding art director. Rate this artwork for buyer appeal:
composition, color harmony, clarity as a small thumbnail, finish. Be harsh.
Reply with JSON only: {"quality": integer 1-100}"""


def candidates(ai, prompt, cfg):
    """Buat beberapa variasi, urutkan dari yang dinilai paling menarik."""
    w, h = cfg.get("size", [1024, 1024])
    scored = []
    for n in range(cfg.get("candidates", 3)):
        jpeg = ai.image(prompt, w, h)
        try:
            score = int(parse_json(ai.chat(JUDGE_PROMPT, image_jpeg=jpeg))["quality"])
        except (ValueError, KeyError, TypeError):
            score = 0
        scored.append((score, n, jpeg))
    return [j for _, _, j in sorted(scored, key=lambda x: (-x[0], x[1]))]


def design(ai, topic, cfg, state):
    """Kembalikan (listing, jpeg) yang lolos semua pemeriksaan, atau None."""
    for attempt in range(1, cfg["attempts_per_topic"] + 1):
        try:
            listing = parse_json(ai.chat(LISTING_PROMPT.format(topic=topic, style=cfg.get("style", "die-cut sticker"))))
            errors = checks.check_text(listing, cfg["blocklist"])
            if not errors:
                hashes = [i["hash"] for i in state["items"] if i.get("hash")]
                for jpeg in candidates(ai, listing["image_prompt"], cfg):
                    errors = (checks.check_image(jpeg, hashes)
                              or checks.check_vision(ai, jpeg, listing["title"], cfg["min_quality"])
                              or checks.check_ip(ai, jpeg)
                              or checks.check_defects(ai, jpeg))
                    if not errors:
                        return listing, jpeg
                    print(f"[tolak] {topic} #{attempt}: {errors}")
        except (ValueError, KeyError) as e:  # JSON rusak/tidak lengkap dari AI
            errors = [str(e)]
        print(f"[tolak] {topic} #{attempt}: {errors}")
    return None


def to_printify(api, shop, cfg, listing, jpeg, item, key, persist, publish):
    variants = api.variants(cfg["blueprint_id"], cfg["print_provider_id"])
    if cfg["variant_ids"]:
        variants = [v for v in variants if v["id"] in cfg["variant_ids"]]
    else:
        variants = variants[:1]
    if not variants:
        raise RuntimeError("variant_ids tidak cocok dengan katalog")
    area = next(p for p in variants[0]["placeholders"] if p["position"] == "front")
    image_id = api.upload(f"{item['hash']}.png", print_file(jpeg, area["width"], area["height"], cfg.get("cutout", False)))
    ids = [v["id"] for v in variants]
    product = api.create(shop, {
        "title": listing["title"],
        "description": listing["description"] + " Artwork created with AI tools.",
        "tags": listing["tags"],
        "blueprint_id": cfg["blueprint_id"],
        "print_provider_id": cfg["print_provider_id"],
        "variants": [{"id": i, "price": cfg["price_cents"], "is_enabled": True} for i in ids],
        "print_areas": [{"variant_ids": ids, "placeholders": [{"position": "front", "images": [
            {"id": image_id, "x": 0.5, "y": 0.5, "scale": 1, "angle": 0}]}]}],
    })
    mark(item, key, "draft", persist, product["id"])
    costs = [v.get("cost") for v in product.get("variants", []) if v["id"] in ids]
    if not costs or None in costs or cfg["price_cents"] < max(costs) * cfg["min_markup"]:
        mark(item, key, "held_price", persist)
    elif publish:
        mark(item, key, "publishing", persist)
        api.publish(shop, product["id"])
        mark(item, key, "publish_requested", persist)


def to_gumroad(api, cfg, listing, jpeg, item, persist, publish):
    product = api.create(listing["title"], cfg["gumroad_price_cents"])
    mark(item, "gumroad", "created", persist, product)
    name = f"{item['hash']}.zip"
    url = api.upload(name, digital_zip(jpeg, listing))
    api.attach(product, url, name, listing["description"] + " Digital download (JPG). "
               "Artwork created with AI tools.", listing["tags"])
    mark(item, "gumroad", "draft", persist)
    if publish:
        mark(item, "gumroad", "publishing", persist)
        api.enable(product)
        mark(item, "gumroad", "published", persist)


def mark(item, key, status, persist, product_id=None):
    entry = item.setdefault("targets", {}).setdefault(key, {})
    entry["status"] = status
    if product_id:
        entry["id"] = product_id
    persist()


def succeeded(item, today):
    """Hanya hasil yang benar-benar jadi yang memakai jatah harian."""
    if item["date"] != today or item.get("status") == "rejected":
        return False
    targets = item.get("targets", {}).values()
    return not targets or any(t["status"] != "created" for t in targets)


def run(cfg, ai, clients, topics, state_path="data/state.json", publish=False, out="output", record=False):
    """clients kosong = dry run. Kembalikan jumlah target yang gagal."""
    state = load(state_path, {"items": []})
    persist = lambda: save(state_path, state)
    today = datetime.now(timezone.utc).date().isoformat()
    left = cfg["max_per_day"] - sum(succeeded(i, today) for i in state["items"])
    done = {i["topic"] for i in state["items"]}
    failures = 0
    for topic in [t for t in topics if t not in done][:max(left, 0)]:
        item = {"topic": topic, "date": today}
        result = design(ai, topic, cfg, state)
        if not result:
            item["status"] = "rejected"
            state["items"].append(item)
            persist()
            continue
        listing, jpeg = result
        item.update(hash=checks.image_hash(jpeg), title=listing["title"], status="approved")
        Path(out).mkdir(exist_ok=True)
        Path(out, f"{item['hash']}.jpg").write_bytes(jpeg)
        save(Path(out, f"{item['hash']}.json"), listing)
        for platform in cfg["manual_exports"]:
            export(platform, jpeg, listing, item["hash"], out)
        if clients or record:
            state["items"].append(item)
            persist()
        for key, (kind, api, shop) in clients.items():
            try:
                if kind == "printify":
                    to_printify(api, shop, cfg, listing, jpeg, item, key, persist, publish)
                else:
                    to_gumroad(api, cfg, listing, jpeg, item, persist, publish)
            except Exception as e:  # satu platform gagal tidak menghentikan yang lain
                failures += 1
                print(f"[gagal] {key}: {e}")
        if clients and not item.get("targets"):
            # Tidak ada produk terbentuk di toko: topik boleh dicoba lagi nanti.
            state["items"].remove(item)
            persist()
            continue
        print(f"[ok] {topic}: {item.get('targets', 'hanya berkas')}")
    return failures


def run_all(cfg, ai, clients, mode, data="data", out="output"):
    """Tiap platform punya gaya, topik, status, dan jatah harian sendiri."""
    failures = 0
    enabled = cfg["auto_targets"] + cfg["manual_exports"]
    for name, profile in load("profiles.json", {}).items():
        if name not in enabled:
            continue
        pcfg = {**cfg, "style": profile["style"], "size": profile["size"], "cutout": profile["cutout"],
                "manual_exports": [name] if name in cfg["manual_exports"] else []}
        topics = [t.strip() for t in Path(f"topics/{name}.txt").read_text().splitlines() if t.strip()]
        own = {k: v for k, v in clients.items() if k.split(":")[0] == name}
        print(f"== {name}")
        failures += run(pcfg, ai, own, topics, f"{data}/state_{name}.json",
                        mode == "publish", out, record=mode != "dry-run")
    return failures


def build_clients(cfg, mode):
    clients = {}
    if mode == "dry-run":
        return clients
    if "gumroad" in cfg["auto_targets"]:
        clients["gumroad"] = ("gumroad", Gumroad(), None)
    if "printify" in cfg["auto_targets"]:
        if not cfg["blueprint_id"] or not cfg["print_provider_id"]:
            sys.exit("Isi blueprint_id dan print_provider_id di config.json")
        api = Printify()
        channels = {s["id"]: s.get("sales_channel") for s in api.shops()}
        for shop in [int(x) for x in os.environ["PRINTIFY_SHOP_ID"].split(",") if x.strip()]:
            if shop not in channels:
                sys.exit(f"Shop {shop} tidak ditemukan")
            if mode == "publish" and channels[shop] in ("disconnected", "custom_integration"):
                sys.exit(f"Shop {shop} belum terhubung ke etalase")
            clients[f"printify:{shop}"] = ("printify", api, shop)
    if not clients:
        sys.exit("auto_targets kosong")
    return clients


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["run", "doctor", "shops", "blueprints", "providers", "variants"])
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--search", default="")
    a = ap.parse_args()
    cfg = load("config.json", None)
    if a.command == "doctor":
        ai = CloudflareAI()
        print("teks :", ai.chat('Reply with JSON only: {"ok": true}'))
        jpeg = ai.image("a red apple, flat vector, white background")
        print("gambar:", len(jpeg), "byte")
        print("vision:", ai.chat("Name the object in one word.", image_jpeg=jpeg))
        return
    if a.command in ("shops", "blueprints", "providers", "variants"):
        api = Printify()
        rows = getattr(api, a.command)(*a.ids)
        for r in rows:
            if a.search.lower() in json.dumps(r).lower():
                print(r["id"], r.get("title"), r.get("sales_channel", ""))
        return
    mode = os.getenv("MODE", "dry-run")  # dry-run | draft | publish
    if mode not in ("dry-run", "draft", "publish"):
        sys.exit("MODE harus dry-run, draft, atau publish")
    clients = build_clients(cfg, mode)
    if run_all(cfg, CloudflareAI(), clients, mode):
        sys.exit(1)


if __name__ == "__main__":
    main()
