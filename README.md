# AI Design Automation

Daftar platform, biaya, dan cara unggahnya ada di [PLATFORMS.md](PLATFORMS.md).

Alur: topik (`topics/<platform>.txt`) → konsep listing (Gemma 4) → gambar (FLUX.2 klein 4B) →
pemeriksaan teks, gambar, visual AI → produk Printify → cek margin → terbit.

## Biaya
| Layanan | Biaya |
|---|---|
| Cloudflare Workers AI | Gratis 10.000 neuron/hari (reset 00.00 UTC); ±104 per megapiksel |
| GitHub Actions | Gratis dalam kuota akun |
| Printify + Pop-Up Store | Gratis dibuat; biaya produk dipotong saat ada pesanan; ada biaya pemrosesan pembayaran |
| Etsy (opsional) | Ada biaya listing dan transaksi |

Periksa halaman harga masing-masing karena kuota dapat berubah.

## Instalasi
1. **Repo:** ekstrak ZIP, lalu `gh auth login && ./setup_repo.sh`.
2. **Cloudflare:** daftar → Workers AI → *Use REST API* → buat token; salin Account ID.
3. **Printify:** daftar → buat toko Pop-Up Store (cek dulu apakah pembayaran ke negara Anda didukung)
   → pengaturan akun → Connections → buat Personal Access Token (izin shops, catalog,
   uploads, products). Token kedaluwarsa setelah 1 tahun.
4. **Lokal:**
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env      # isi nilainya
   set -a; source .env; set +a
   ```
5. **Pilih produk** (bawaan: stiker, karena gambar 1024 px cukup untuk ukuran kecil):
   ```bash
   python -m app.main shops                        # -> PRINTIFY_SHOP_ID
   python -m app.main blueprints --search sticker  # -> blueprint_id
   python -m app.main providers BLUEPRINT          # -> print_provider_id
   python -m app.main variants BLUEPRINT PROVIDER  # -> variant_ids
   ```
   Isi `config.json`. `price_cents` dalam sen USD. `variant_ids` kosong = varian pertama.
6. **GitHub:** Settings → Secrets and variables → Actions.
   - Secrets: `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `GUMROAD_TOKEN`, `PRINTIFY_TOKEN`, `PRINTIFY_SHOP_ID`
   - Variable: `MODE` (`dry-run`, `draft`, atau `publish`) untuk jadwal otomatis

## Pengujian (berurutan)
1. `python -m unittest -v` (tanpa internet/kunci API).
2. `python -m app.main doctor` — cek ketiga panggilan AI.
3. `MODE=dry-run python -m app.main run` — periksa `output/`.
4. `MODE=draft` — periksa mockup, posisi cetak, dan harga di Printify.
5. Set `max_per_day` ke 1, jalankan workflow dengan `publish`, cek etalase.
6. Set variable `MODE=publish`. Selesai, berjalan harian.

## Status di `data/state_<platform>.json` (per platform, di `targets`)
- `created` / `draft`: belum terbit. `held_price`: margin kurang.
- `published` (Gumroad) / `publish_requested` (Printify, cek etalase).
- `publishing`: terputus, periksa manual. Tidak diulang otomatis agar tidak ganda.
- `rejected` (tingkat topik): tidak lolos pemeriksaan.

## Keterbatasan dan kewajiban
- Pemeriksaan AI **bukan jaminan** bebas pelanggaran merek/hak cipta. Cek toko tiap minggu.
- Ikuti aturan pengungkapan AI di marketplace (deskripsi sudah mencantumkannya).
- Margin belum menghitung ongkir, pajak, atau biaya marketplace.
- Gambar diperbesar dari 1024 px dan penghapusan latar perlu dicek pada tiap desain.
- Jangan pernah commit `.env`.

## Gaya per platform
Model gambar: FLUX.2 klein 4B (±104 neuron per megapiksel). `candidates` = jumlah variasi per desain;
kurangi bila kuota harian habis.
Ubah `profiles.json` (gaya) dan `topics/` (ide). `max_per_day` berlaku per platform.
Gaya awal adalah titik mulai, bukan jaminan laku; sesuaikan dengan data penjualan Anda.
