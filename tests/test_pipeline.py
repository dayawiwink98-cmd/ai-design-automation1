import io, json, random, tempfile, unittest
from unittest import mock
from pathlib import Path
from PIL import Image
from app import art, checks, gumroad, main

# Nilai uji dikunci agar perubahan config.json Anda tidak menggagalkan tes.
CFG = {**json.loads(Path("config.json").read_text()),
       "blueprint_id": 1, "print_provider_id": 1, "variant_ids": [], "price_cents": 499,
       "min_markup": 1.4, "max_per_day": 2, "attempts_per_topic": 2, "min_quality": 7,
       "gumroad_price_cents": 300, "manual_exports": ["adobe_stock", "redbubble", "teepublic"]}
LISTING = {"title": "Sleepy Capybara Sticker", "description": "A calm capybara holding a tiny cup of tea, drawn flat.",
           "tags": ["capybara", "tea", "cute"], "image_prompt": "capybara"}
GOOD = {**{k: False for k in checks.MUST_BE_FALSE}, "matches_title": True, "quality": 9,
        "resembles": [], "risk": "none", "defects": []}


def noise(seed=1):
    r = random.Random(seed)
    img = Image.frombytes("L", (32, 32), bytes(r.randrange(256) for _ in range(1024)))
    out = io.BytesIO()
    img.resize((1024, 1024)).convert("RGB").save(out, "JPEG")
    return out.getvalue()


class FakeAI:
    def __init__(self, verdict=GOOD): self.verdict = verdict
    def chat(self, prompt, image_jpeg=None): return json.dumps(self.verdict if image_jpeg else LISTING)
    def image(self, prompt, width=1024, height=1024): return noise()


class FakeShop:
    def __init__(self, cost=200): self.cost, self.published = cost, []
    def variants(self, *_): return [{"id": 1, "placeholders": [{"position": "front", "width": 900, "height": 900}]}]
    def upload(self, *_): return "img"
    def create(self, shop, payload): return {"id": "p1", "variants": [{"id": 1, "cost": self.cost}]}
    def publish(self, shop, pid): self.published.append(pid)


class FakeGumroad:
    def __init__(self, fail=False): self.fail, self.enabled = fail, []
    def create(self, *_): return "g1"
    def upload(self, *_):
        if self.fail: raise RuntimeError("presign gagal")
        return "https://example/file.zip"
    def attach(self, *_): pass
    def images(self, *_): pass
    def enable(self, pid): self.enabled.append(pid)


class Tests(unittest.TestCase):
    extra = {}

    def test_gumroad_terbit_dan_paket_manual(self):
        g = FakeGumroad()
        self.extra = {"gumroad": ("gumroad", g, None)}
        items = self.run_once(FakeAI(), FakeShop())
        self.assertEqual(items[0]["targets"]["gumroad"]["status"], "published")
        self.assertEqual(g.enabled, ["g1"])
        for p in CFG["manual_exports"]:
            self.assertTrue((self.out / "upload_manual" / p / "metadata.csv").exists())

    def test_listing_tanpa_image_prompt_ditolak(self):
        class Kurang(FakeAI):
            def chat(self, prompt, image_jpeg=None):
                return json.dumps({k: v for k, v in LISTING.items() if k != "image_prompt"})
        self.assertEqual(self.run_once(Kurang(), FakeShop())[0]["status"], "rejected")

    def test_mirip_merek_atau_cacat_ditolak(self):
        for bad in ({"resembles": ["Pikachu"]}, {"risk": "low"}, {"defects": ["extra leg"]}):
            shop = FakeShop()
            self.assertEqual(self.run_once(FakeAI({**GOOD, **bad}), shop)[0]["status"], "rejected")
            self.assertEqual(shop.published, [])

    def test_tiap_platform_punya_desain_sendiri(self):
        prompts = []
        class Rekam(FakeAI):
            def chat(self, prompt, image_jpeg=None):
                prompts.append(prompt)
                return super().chat(prompt, image_jpeg)
        d = Path(tempfile.mkdtemp())
        main.run_all(CFG | {"auto_targets": ["gumroad"]}, Rekam(), {}, "dry-run", d, d / "out")
        styles = [p for p in prompts if "Style required" in p]
        self.assertEqual(len({p.split("marketplace: ")[1].split("\n")[0] for p in styles}), 4)  # 4 platform, 4 gaya

    def test_latar_transparan_dan_rasio(self):
        img = Image.new("RGB", (100, 200), "white")
        img.paste((200, 30, 30), (20, 40, 80, 160))
        img.paste((255, 255, 255), (40, 80, 60, 120))  # putih di dalam objek
        cut = art.cutout(img)
        self.assertEqual(cut.getpixel((0, 0))[3], 0)
        self.assertEqual(cut.getpixel((50, 100))[3], 255)
        big = art.upscale(img, min_pixels=4_200_000)
        self.assertGreaterEqual(big.width * big.height, 4_200_000)
        self.assertAlmostEqual(big.height / big.width, 2, places=2)

    def test_gambar_gumroad_terkirim(self):
        calls = []
        class Balasan:
            ok, headers = True, {"content-type": "application/json"}
            def __init__(self, body): self.body = body
            def json(self): return self.body
            def raise_for_status(self): pass
        def request(method, url, **kw):
            calls.append(url.split("/v2")[1])
            return Balasan({"success": True, "signed_blob_id": "s",
                            "direct_upload": {"url": "https://s3", "headers": {}}})
        with mock.patch.object(gumroad.requests, "request", request), \
             mock.patch.object(gumroad.requests, "put", lambda *a, **k: Balasan({})):
            gumroad.Gumroad("x").images("p1", noise())
        self.assertEqual(calls, ["/direct_uploads", "/products/p1/covers",
                                 "/direct_uploads", "/products/p1/thumbnail"])

    def test_satu_platform_gagal(self):
        self.extra = {"gumroad": ("gumroad", FakeGumroad(fail=True), None)}
        shop = FakeShop()
        self.run_once(FakeAI(), shop)
        self.assertEqual(shop.published, ["p1"])

    def run_once(self, ai, shop, publish=True):
        d = Path(tempfile.mkdtemp())
        for _ in range(2):  # dua kali: tidak boleh ganda
            main.run(CFG, ai, {"printify:1": ("printify", shop, 1), **self.extra}, ["capybara"], d / "s.json", publish, d / "out")
        self.out = d / "out"
        return json.loads((d / "s.json").read_text())["items"]

    def test_publish_sekali(self):
        shop = FakeShop()
        self.assertEqual(self.run_once(FakeAI(), shop)[0]["targets"]["printify:1"]["status"], "publish_requested")
        self.assertEqual(shop.published, ["p1"])

    def test_vision_fail_closed(self):
        for bad in ({**GOOD, "has_text": True}, {**GOOD, "quality": 3}, {}):
            shop = FakeShop()
            self.assertEqual(self.run_once(FakeAI(bad), shop)[0]["status"], "rejected")
            self.assertEqual(shop.published, [])

    def test_margin_rendah_ditahan(self):
        shop = FakeShop(cost=480)
        self.assertEqual(self.run_once(FakeAI(), shop)[0]["targets"]["printify:1"]["status"], "held_price")
        self.assertEqual(shop.published, [])

    def test_mode_draft(self):
        shop = FakeShop()
        self.assertEqual(self.run_once(FakeAI(), shop, False)[0]["targets"]["printify:1"]["status"], "draft")
        self.assertEqual(shop.published, [])

    def test_blocklist_dan_duplikat(self):
        self.assertTrue(checks.check_text({**LISTING, "title": "Disney style capybara"}, CFG["blocklist"]))
        self.assertTrue(checks.check_image(noise(), [checks.image_hash(noise())]))


if __name__ == "__main__":
    unittest.main()
