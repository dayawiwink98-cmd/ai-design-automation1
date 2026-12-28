"""Cloudflare Workers AI: teks, gambar, dan pemeriksaan visual."""
import base64, json, os, re, time
import requests

TEXT_MODEL = "@cf/google/gemma-4-26b-a4b-it"
IMAGE_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"


def parse_json(text):
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        raise ValueError(f"AI tidak mengembalikan JSON: {str(text)[:200]}")
    return json.loads(match.group(0))


class CloudflareAI:
    def __init__(self, account_id=None, token=None):
        account_id = account_id or os.environ["CF_ACCOUNT_ID"]
        token = token or os.environ["CF_API_TOKEN"]
        self.base = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/"
        self.headers = {"Authorization": f"Bearer {token}"}

    def _run(self, model, **body):
        for attempt in range(3):
            r = requests.post(self.base + model, headers=self.headers, timeout=180, **body)
            # 4006 = kuota gratis harian habis; mengulang tidak berguna.
            if r.status_code < 500 or attempt == 2:
                break
            time.sleep(5 * (attempt + 1))
        if not r.ok:
            raise RuntimeError(f"Workers AI {r.status_code}: {r.text[:300]}")
        return r.json()["result"]

    def chat(self, prompt, image_jpeg=None):
        content = prompt
        if image_jpeg:
            url = "data:image/jpeg;base64," + base64.b64encode(image_jpeg).decode()
            content = [{"type": "text", "text": prompt},
                       {"type": "image_url", "image_url": {"url": url}}]
        result = self._run(TEXT_MODEL, json={
            "messages": [{"role": "user", "content": content}],
            "chat_template_kwargs": {"enable_thinking": False},
            "max_tokens": 700,
        })
        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        return result["response"]

    def image(self, prompt, width=1024, height=1024):
        # FLUX.2 memakai multipart/form-data, bukan JSON.
        result = self._run(IMAGE_MODEL, files={
            "prompt": (None, prompt[:2000]),
            "width": (None, str(width)), "height": (None, str(height))})
        return base64.b64decode(result["image"])
