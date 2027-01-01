# Dependency vulnerability exceptions (bounded)

| ID | Package | Versi | Alasan | Expiry | Kompensasi |
|---|---|---|---|---|---|
| CVE-2026-137940 | pillow | 13.0.0 (latest) | Belum ada versi fix yang dirilis; celah pada operator ImageMath (`INT32_MIN / -1`). Aplikasi hanya memakai Pillow secara tidak langsung via rapidocr-onnxruntime untuk decode/resize gambar, tidak memanggil ImageMath dari input pengguna. | 2027-04-01 | Re-audit sebelum expiry; naikkan pillow begitupatch tersedia; upload dibatasi signature + ukuran + decode. |

Catatan: pillow 12.3.0 punya 43 advisory lain dan sudah dinaikkan ke 13.0.0.

## Base image (bounded, expiry 2027-04-01)

`security/trivyignore` mendaftar 30 CVE (HIGH/CRITICAL) dari paket Debian 13.8 pada `python:3.12-slim` yang belum punya versi fix di tag tersebut. Mitigasi: container jalan sebagai uid 10001 non-root, tanpa shell/SSH terbuka, port hanya 8791. Rebase/upgrade base image dan tinjau ulang daftar ini sebelum 2027-04-01; CI Trivy tetap gagal untuk CVE HIGH/CRITICAL baru di luar daftar.
