# Kontrak Backend ke Frontend (`services/`)

Frontend dan backend sama-sama mengacu ke dokumen ini. Mengubahnya hanya atas izin Ari.

## Aturan umum
- Kode toko (`platform`): `shopee_jabar`, `shopee_jogja`, `tiktok`
- Semua fungsi mengembalikan: `{"ok": bool, "data": <isi>, "error": str | None}`
- Aksi yang mengubah marketplace = 2 tahap: `usulkan_*` (aman, hanya simpan usulan) lalu `setujui_tindakan` (baru dikirim).
- Produk yang sama dikenali lewat `sku`. Tiap platform punya ID produk sendiri; backend yang memetakan SKU ke ID itu.

## Toko
| Fungsi | Hasil `data` |
|---|---|
| `daftar_toko()` | `[{platform, nama_toko, terhubung: bool}]` |
| `status_koneksi(platform)` | `{terhubung: bool, kedaluwarsa_pada: str\|None}` |

## Produk (memantau)
| Fungsi | Hasil `data` |
|---|---|
| `sinkron_produk(platform)` | `{jumlah_produk: int, jumlah_sku: int}` |
| `daftar_produk(platform, cari="", halaman=1)` | `{item: [{id, sku, nama, harga, stok, status}], total: int}` |
| `detail_produk(produk_id)` | `{id, sku, nama, deskripsi, harga, stok, status, platform}` |
| `pemetaan_sku(sku)` | `[{platform, produk_id, stok, harga}]` (semua platform yang punya SKU itu) |

## Edit dan buat (mengubah)
Semuanya hanya MEMBUAT USULAN. Tidak ada yang langsung terkirim ke marketplace.

| Fungsi | Hasil `data` |
|---|---|
| `usulkan_edit_produk(produk_id, perubahan: dict)` | `{tindakan_id}`; contoh `perubahan`: `{"nama": "...", "deskripsi": "..."}` |
| `usulkan_produk_baru(platform, data: dict)` | `{tindakan_id}` |
| `usulkan_ubah_stok(sku, stok_baru: int, platforms: list)` | `{usulan: [{platform, tindakan_id, stok_lama, stok_baru}], dilewati: [{platform, alasan}]}` |
| `usulkan_ubah_harga(sku, harga_baru: int, platforms: list)` | `{usulan: [{platform, tindakan_id, harga_lama, harga_baru}], dilewati: [{platform, alasan}]}` |

Catatan `usulkan_ubah_stok` dan `usulkan_ubah_harga`:
- `platforms` berisi satu atau lebih dari `shopee_jabar`, `shopee_jogja`, `tiktok`.
- Satu usulan dibuat per platform. Platform yang tidak punya SKU itu masuk ke `dilewati` dengan alasannya (bukan error).
- `stok_baru` harus bilangan bulat >= 0, `harga_baru` bilangan bulat > 0. Selain itu kembalikan `ok: False` dengan pesan jelas.

## Persetujuan
| Fungsi | Hasil `data` |
|---|---|
| `daftar_tindakan(status="menunggu")` | `[{tindakan_id, jenis, platform, ringkasan, dibuat_pada, status}]` |
| `setujui_tindakan(tindakan_id)` | `{status: "terkirim"\|"gagal", pesan}` |
| `setujui_banyak(tindakan_ids: list)` | `{hasil: [{tindakan_id, platform, status, pesan}]}` (tiap tindakan dilaporkan sendiri; satu gagal tidak membatalkan yang lain) |
| `tolak_tindakan(tindakan_id, alasan="")` | `{status: "ditolak"}` |

Status tindakan: `menunggu`, `terkirim`, `gagal`, `ditolak`.

## Ringkasan dan analisa
| Fungsi | Hasil `data` |
|---|---|
| `ringkasan_omzet(platform, periode)` | `{omzet, profit, jumlah_pesanan}`; `periode`: `hari_ini`, `7_hari`, `bulan_ini` |
| `jalankan_analisa(jenis, platform, periode)` | `{judul, ringkasan, saran: [str]}`; `jenis`: `diagnosis`, `harga`, `stok`, `saran_aksi` |

## Permintaan Perubahan
(Agen menulis permintaan di sini, Ari yang memutuskan.)
-
