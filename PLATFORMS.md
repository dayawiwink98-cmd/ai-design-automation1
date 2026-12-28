# Daftar platform (diperiksa 28 Desember 2026, cek ulang sebelum dipakai)

| Platform | Cara unggah di repo ini | Biaya | Desain AI |
|---|---|---|---|
| Gumroad | Otomatis (`auto_targets`) | Gratis daftar; 10% + $0,50 per penjualan langsung + kartu 2,9% + $0,30; 30% lewat Discover | Cek aturan konten terbaru |
| Printify | Otomatis (`auto_targets`) | Gratis; biaya produk saat ada pesanan | Ikuti aturan etalase |
| Adobe Stock | Manual (paket + CSV) | Gratis; dapat royalti | Diterima, wajib centang "generative AI" |
| Redbubble | Manual; bot dilarang | Gratis buka; potongan 50% untuk akun Standard | Tidak ada larangan umum |
| TeePublic | Manual (paket) | Gratis | Tidak ada larangan umum |

Printify dapat meneruskan ke: Pop-Up Store, Etsy, Shopify, TikTok Shop, eBay, Amazon, Walmart,
WooCommerce, Wix, Squarespace, BigCommerce, PrestaShop. Ketersediaan tergantung negara, dan
sebagian berbayar. Satu shop = satu etalase; isi `PRINTIFY_SHOP_ID=111,222` untuk beberapa.

## Gumroad
Settings → Advanced → buat aplikasi → Generate access token → secret `GUMROAD_TOKEN`.
Hubungkan metode pembayaran dulu; tanpa itu produk tidak bisa diaktifkan.
Tambahkan gambar sampul secara manual di dashboard.

## Unggah manual
Unduh artifact `designs` dari GitHub Actions, buka `upload_manual/<platform>/`.
Adobe Stock: unggah JPG dan CSV di Contributor Portal, pilih kategori, centang generative AI,
kirim sedikit dan hanya yang benar-benar bersih (gambar hasil pembesaran bisa ditolak).

## Menonaktifkan platform
Hapus namanya dari `auto_targets` atau `manual_exports` di `config.json`.
