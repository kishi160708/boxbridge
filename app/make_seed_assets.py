"""Generate deterministic scanned-looking seed assets for demo mode.

Run: python make_seed_assets.py
Output: seed_assets/invoice_scan_demo.pdf (image-only PDF, no text layer).
"""
import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE, "seed_assets")
OUT_PDF = os.path.join(OUT_DIR, "invoice_scan_demo.pdf")

INVOICE_LINES = [
    "COMMERCIAL INVOICE",
    "Invoice No: INV-DEMO-COSM-002",
    "Invoice Date: 2026-01-15",
    "Seller: Guangzhou Beauty Lab Co., Ltd",
    "Consignee: PT Sinar Nusantara",
    "Description: Vitamin C Serum 30ml",
    "HS Code: 3304.99.00",
    "Total Quantity: 1800 PCS",
    "Unit Price: USD 4.50",
    "Total: USD 9000.00",
    "Gross Weight: 420 KG",
]


def build_scan_pdf(path=OUT_PDF):
    import pymupdf

    os.makedirs(os.path.dirname(path), exist_ok=True)
    src = pymupdf.open()
    page = src.new_page(width=440, height=330)
    page.insert_text((26, 36), INVOICE_LINES[0], fontsize=16, fontname="helv")
    y = 62
    for line in INVOICE_LINES[1:]:
        page.insert_text((26, y), line, fontsize=13, fontname="helv")
        y += 23
    # Render ke gambar grayscale (tanpa layer teks) agar mirip hasil scan.
    pix = page.get_pixmap(dpi=180, colorspace=pymupdf.csGRAY)
    png = pix.tobytes("png")
    src.close()

    out = pymupdf.open()
    pg = out.new_page(width=440, height=330)
    pg.insert_image(pg.rect, stream=png)
    out.set_metadata(
        {
            "title": "Commercial Invoice INV-DEMO-COSM-002 (scan)",
            "author": "Guangzhou Beauty Lab Co., Ltd",
            "creator": "Boxbridge seed asset generator",
            "producer": "Boxbridge seed asset generator",
            "creationDate": "D:20260115000000Z",
            "modDate": "D:20260115000000Z",
        }
    )
    data = out.tobytes(garbage=4, deflate=True, no_new_id=True)
    out.close()
    with open(path, "wb") as fh:
        fh.write(data)
    return path, len(data)


if __name__ == "__main__":
    path, size = build_scan_pdf()
    print(f"WROTE {path} ({size} bytes)")
