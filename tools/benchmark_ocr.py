#!/usr/bin/env python3
"""Reproducible local OCR benchmark for Boxbridge's document extractor.

Generates synthetic printed documents with PyMuPDF, rasterizes them into
image-only ("scanned") PDFs or PNGs inside a temporary directory, and measures
app/server.py: _extract_text() + _parse_doc() against known ground truth.

Run from the repository root:

    python tools/benchmark_ocr.py
    python tools/benchmark_ocr.py --timing-rerun
    python tools/benchmark_ocr.py --timing-rerun --json

The benchmark does not write into the repository: generated samples live in a
temporary directory that is removed afterwards (use --keep-temp to inspect it).

These are clean, synthetic, single-column printed documents. Results are NOT a
real-world accuracy claim for customer scans (no blur, skew, stamps, tables,
handwriting, or noisy backgrounds are exercised).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"

# A4 page in PDF points (72 dpi).
PAGE_W, PAGE_H = 595, 842
HEADER_SIZE = 18
BODY_SIZE = 12
LEFT_MARGIN = 50
FIRST_BASELINE = 70
HEADER_STEP = 30
LINE_STEP = 24

# Ground-truth field kinds. Only fields present on a document are evaluated.
LIST_FIELDS = ("hs_codes",)
NUMBER_FIELDS = ("total", "qty", "gross_weight_kg")
NUMBER_TOLERANCE = 1e-9


@dataclass(frozen=True)
class Sample:
    id: str
    description: str
    doc_key: str  # value passed to server._parse_doc
    fmt: str  # "pdf" (scanned, image-only) or "png"
    dpi: int
    lang: str  # "en" or "zh"
    lines: tuple[str, ...]
    truth: dict[str, Any]

    @property
    def file_type(self) -> str:
        return "Scanned PDF" if self.fmt == "pdf" else "PNG"


# ---------------------------------------------------------------------------
# Sample definitions
# ---------------------------------------------------------------------------

EN_INVOICE_150 = Sample(
    id="en_invoice_150dpi_scanned_pdf",
    description="EN commercial invoice, 2 HS codes, 150 dpi scanned PDF",
    doc_key="invoice",
    fmt="pdf",
    dpi=150,
    lang="en",
    lines=(
        "COMMERCIAL INVOICE",
        "Invoice No: INV-ENG-2026-0142",
        "Invoice Date: 2026-12-20",
        "Seller: Shenzhen Bright Trade Co., Ltd",
        "Consignee: PT Nusantara Jaya Import",
        "Description: Vitamin C Serum 30ml",
        "HS Code: 3304.99.00",
        "HS Code: 3401.30.00",
        "Total Quantity: 1200 PCS",
        "Total: USD 18,450.75",
        "Gross Weight: 860.5 KG",
    ),
    truth={
        "invoice_no": "INV-ENG-2026-0142",
        "hs_codes": ["3304.99.00", "3401.30.00"],
        "total": 18450.75,
        "qty": 1200.0,
        "consignee": "PT Nusantara Jaya Import",
        "gross_weight_kg": 860.5,
    },
)

EN_INVOICE_110 = Sample(
    id="en_invoice_110dpi_png",
    description="EN commercial invoice, 1 HS code, 110 dpi PNG",
    doc_key="invoice",
    fmt="png",
    dpi=110,
    lang="en",
    lines=(
        "COMMERCIAL INVOICE",
        "Invoice No: INV-ENG-2026-0151",
        "Invoice Date: 2026-12-21",
        "Seller: Ningbo Hi-Tech Trading Co., Ltd",
        "Consignee: PT Sumber Makmur Abadi",
        "Description: Facial Wash 100ml",
        "HS Code: 3401.30.00",
        "Total Quantity: 900 PCS",
        "Total: USD 4,725.50",
        "Gross Weight: 412.25 KG",
    ),
    truth={
        "invoice_no": "INV-ENG-2026-0151",
        "hs_codes": ["3401.30.00"],
        "total": 4725.5,
        "qty": 900.0,
        "consignee": "PT Sumber Makmur Abadi",
        "gross_weight_kg": 412.25,
    },
)

ZH_INVOICE_150 = Sample(
    id="zh_invoice_150dpi_scanned_pdf",
    description="Mandarin commercial invoice, 2 HS codes, 150 dpi scanned PDF",
    doc_key="invoice",
    fmt="pdf",
    dpi=150,
    lang="zh",
    lines=(
        "商业发票",
        "发票号码：FP-2026-0088",
        "发票日期：2026-12-20",
        "卖方：广州美妆实验室有限公司",
        "收货人：宁波海曙进出口有限公司",
        "货物名称：维生素C精华液 30ml",
        "海关编码：3304.99.00",
        "海关编码：3401.30.00",
        "数量：2400 件",
        "价税合计：CNY 88,800.00",
        "毛重：1250 KG",
    ),
    truth={
        "invoice_no": "FP-2026-0088",
        "hs_codes": ["3304.99.00", "3401.30.00"],
        "total": 88800.0,
        "qty": 2400.0,
        "consignee": "宁波海曙进出口有限公司",
        "gross_weight_kg": 1250.0,
    },
)

ZH_INVOICE_110 = Sample(
    id="zh_invoice_110dpi_png",
    description="Mandarin commercial invoice, 2 HS codes, 110 dpi PNG",
    doc_key="invoice",
    fmt="png",
    dpi=110,
    lang="zh",
    lines=(
        "商业发票",
        "发票号码：FP-2026-0091",
        "发票日期：2026-12-21",
        "卖方：广州美妆实验室有限公司",
        "收货人：宁波海曙进出口有限公司",
        "货物名称：维生素C精华液 30ml",
        "海关编码：3304.99.00",
        "海关编码：3401.30.00",
        "数量：2400 件",
        "价税合计：CNY 88,800.00",
        "毛重：1250 KG",
    ),
    truth={
        "invoice_no": "FP-2026-0091",
        "hs_codes": ["3304.99.00", "3401.30.00"],
        "total": 88800.0,
        "qty": 2400.0,
        "consignee": "宁波海曙进出口有限公司",
        "gross_weight_kg": 1250.0,
    },
)

PACKING_LIST_LINES = (
    "PACKING LIST",
    "Invoice No: INV-ENG-2026-0142",
    "Consignee: PT Nusantara Jaya Import",
    "Description: Vitamin C Serum 30ml",
    "HS Code: 3304.99.00",
    "Total Quantity: 1200 PCS",
    "Total Packages: 120 CTNS",
    "Net Weight: 780 KG",
    "Gross Weight: 860.5 KG",
)

PACKING_LIST_TRUTH = {
    "invoice_no": "INV-ENG-2026-0142",
    "hs_codes": ["3304.99.00"],
    "qty": 1200.0,
    "consignee": "PT Nusantara Jaya Import",
    "gross_weight_kg": 860.5,
}

PACKING_LIST_150 = Sample(
    id="packing_list_150dpi_scanned_pdf",
    description="EN packing list, 150 dpi scanned PDF",
    doc_key="packing_list",
    fmt="pdf",
    dpi=150,
    lang="en",
    lines=PACKING_LIST_LINES,
    truth=dict(PACKING_LIST_TRUTH),
)

PACKING_LIST_110 = Sample(
    id="packing_list_110dpi_png",
    description="EN packing list, 110 dpi PNG",
    doc_key="packing_list",
    fmt="png",
    dpi=110,
    lang="en",
    lines=PACKING_LIST_LINES,
    truth=dict(PACKING_LIST_TRUTH),
)

SAMPLES: tuple[Sample, ...] = (
    EN_INVOICE_150,
    EN_INVOICE_110,
    ZH_INVOICE_150,
    ZH_INVOICE_110,
    PACKING_LIST_150,
    PACKING_LIST_110,
)


# ---------------------------------------------------------------------------
# Synthetic document generation
# ---------------------------------------------------------------------------


def _pick_cjk_font() -> tuple[str, str | None]:
    """Prefer Microsoft YaHei when installed; else use PyMuPDF built-in china-s."""
    for candidate in (
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/msyh.ttf"),
    ):
        if candidate.is_file():
            return "msyh", str(candidate)
    return "china-s", None


def _render_source_page(sample: Sample, cjk_font: tuple[str, str | None]):
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    if sample.lang == "zh":
        fontname, fontfile = cjk_font
    else:
        fontname, fontfile = "helv", None
    y = FIRST_BASELINE
    for i, line in enumerate(sample.lines):
        kwargs: dict[str, Any] = {
            "fontsize": HEADER_SIZE if i == 0 else BODY_SIZE,
            "fontname": fontname,
        }
        if fontfile:
            kwargs["fontfile"] = fontfile
        page.insert_text((LEFT_MARGIN, y), line, **kwargs)
        y += HEADER_STEP if i == 0 else LINE_STEP
    return doc


def _build_sample_file(sample: Sample, workdir: Path, cjk_font: tuple[str, str | None]) -> Path:
    """Render the sample page, rasterize it, and write an image-only PDF or PNG."""
    import pymupdf

    src = _render_source_page(sample, cjk_font)
    try:
        page = src[0]
        pix = page.get_pixmap(dpi=sample.dpi, colorspace=pymupdf.csGRAY)
        png = pix.tobytes("png")
    finally:
        src.close()

    out_path = workdir / f"{sample.id}.{sample.fmt}"
    if sample.fmt == "png":
        out_path.write_bytes(png)
        return out_path
    if sample.fmt == "pdf":
        scan = pymupdf.open()
        try:
            pg = scan.new_page(width=PAGE_W, height=PAGE_H)
            pg.insert_image(pg.rect, stream=png)
            scan.save(str(out_path), garbage=4, deflate=True)
        finally:
            scan.close()
        return out_path
    raise ValueError(f"unsupported sample format: {sample.fmt}")


# ---------------------------------------------------------------------------
# Extractor loading, scoring, and machine info
# ---------------------------------------------------------------------------


def _load_server():
    app_dir = str(APP_DIR)
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)
    import server  # noqa: E402  (path set up above)

    server_path = Path(server.__file__).resolve()
    expected = (APP_DIR / "server.py").resolve()
    if server_path != expected:
        raise RuntimeError(f"imported wrong server module: {server_path} != {expected}")
    return server


def _package_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not installed"


def _cpu_name() -> str:
    if os.name == "nt":
        try:
            import winreg

            key_path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                name = str(value).strip()
                if name:
                    return name
        except (OSError, ImportError):
            pass
    return platform.processor() or platform.machine() or "unknown"


def collect_machine(server) -> dict[str, Any]:
    return {
        "date": date.today().isoformat(),
        "os": platform.platform(),
        "os_detail": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu": _cpu_name(),
        "logical_cpus": os.cpu_count(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "packages": {
            "rapidocr-onnxruntime": _package_version("rapidocr-onnxruntime"),
            "onnxruntime": _package_version("onnxruntime"),
            "pymupdf": _package_version("pymupdf"),
            "pypdf": _package_version("pypdf"),
        },
        "extractor": {
            "module": "app/server.py",
            "functions": ["_extract_text", "_parse_doc"],
            "ocr_dpi": getattr(server, "OCR_DPI", None),
            "ocr_max_pages": getattr(server, "OCR_MAX_PAGES", None),
            "ocr_min_text": getattr(server, "OCR_MIN_TEXT", None),
            "extract_max_chars": getattr(server, "EXTRACT_MAX_CHARS", None),
        },
    }


def _field_matches(key: str, expected: Any, detected: Any) -> bool:
    """Exact match for strings/codes; numeric equality for numbers."""
    if key in LIST_FIELDS:
        return isinstance(detected, list) and list(detected) == list(expected)
    if key in NUMBER_FIELDS:
        if detected is None or isinstance(detected, bool):
            return False
        try:
            value = float(detected)
        except (TypeError, ValueError):
            return False
        return abs(value - float(expected)) <= NUMBER_TOLERANCE
    return isinstance(detected, str) and detected == expected


def _evaluate(truth: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for key, expected in truth.items():
        detected = fields.get(key)
        rows.append(
            {
                "field": key,
                "kind": (
                    "code list"
                    if key in LIST_FIELDS
                    else "number"
                    if key in NUMBER_FIELDS
                    else "exact string"
                ),
                "expected": expected,
                "detected": detected,
                "match": _field_matches(key, expected, detected),
            }
        )
    correct = sum(1 for row in rows if row["match"])
    total = len(rows)
    return {
        "fields": rows,
        "fields_correct": correct,
        "fields_total": total,
        "field_accuracy": correct / total if total else 0.0,
        "full_match": correct == total,
    }


def _extract_sample(server, sample: Sample, doc_path: Path) -> dict[str, Any]:
    t0 = time.perf_counter()
    text, status = server._extract_text(str(doc_path))
    elapsed = time.perf_counter() - t0
    fields = server._parse_doc(text, sample.doc_key) if server._doc_parsed(status) else {}
    return {
        "text": text,
        "status": status,
        "seconds": elapsed,
        "fields": fields,
    }


def run_benchmark(timing_rerun: bool, keep_temp: bool) -> dict[str, Any]:
    server = _load_server()
    import pymupdf  # noqa: F401  (fail early with a clear ImportError)

    _ = pymupdf
    cjk_font = _pick_cjk_font()
    workdir = Path(tempfile.mkdtemp(prefix="boxbridge_ocr_bench_"))
    machine = collect_machine(server)
    machine["cjk_font"] = "msyh.ttc" if cjk_font[1] else "china-s (PyMuPDF built-in)"
    machine["temp_dir"] = str(workdir)
    results: list[dict[str, Any]] = []
    try:
        for sample in SAMPLES:
            doc_path = _build_sample_file(sample, workdir, cjk_font)
            size_bytes = doc_path.stat().st_size
            primary = _extract_sample(server, sample, doc_path)
            score = _evaluate(sample.truth, primary["fields"])

            rerun = None
            if timing_rerun:
                second = _extract_sample(server, sample, doc_path)
                rerun = {
                    "seconds": second["seconds"],
                    "status": second["status"],
                    "text_identical": second["text"] == primary["text"],
                    "fields_identical": second["fields"] == primary["fields"],
                }

            results.append(
                {
                    "id": sample.id,
                    "description": sample.description,
                    "doc_key": sample.doc_key,
                    "format": sample.fmt,
                    "file_type": sample.file_type,
                    "dpi": sample.dpi,
                    "lang": sample.lang,
                    "filename": doc_path.name,
                    "file_bytes": size_bytes,
                    "status": primary["status"],
                    "text_chars": len(primary["text"]),
                    "extract_seconds": primary["seconds"],
                    "detected": {key: primary["fields"].get(key) for key in sample.truth},
                    "parsed_fields": primary["fields"],
                    **score,
                    "rerun": rerun,
                }
            )
    finally:
        if keep_temp:
            print(f"kept temporary samples in: {workdir}", file=sys.stderr)
        else:
            shutil.rmtree(workdir, ignore_errors=True)
            machine["temp_dir"] = "(removed after run)"

    fields_total = sum(item["fields_total"] for item in results)
    fields_correct = sum(item["fields_correct"] for item in results)
    primary_seconds = [item["extract_seconds"] for item in results]
    rerun_seconds = [
        item["rerun"]["seconds"] for item in results if item["rerun"] is not None
    ]
    mismatches = [
        {
            "sample": item["id"],
            "field": row["field"],
            "expected": row["expected"],
            "detected": row["detected"],
        }
        for item in results
        for row in item["fields"]
        if not row["match"]
    ]
    summary: dict[str, Any] = {
        "samples_total": len(results),
        "samples_full_match": sum(1 for item in results if item["full_match"]),
        "fields_total": fields_total,
        "fields_correct": fields_correct,
        "field_accuracy": fields_correct / fields_total if fields_total else 0.0,
        "primary_seconds_total": sum(primary_seconds),
        "primary_seconds_mean": sum(primary_seconds) / len(primary_seconds)
        if primary_seconds
        else 0.0,
        "primary_seconds_min": min(primary_seconds) if primary_seconds else 0.0,
        "primary_seconds_max": max(primary_seconds) if primary_seconds else 0.0,
        "rerun_seconds_total": sum(rerun_seconds),
        "rerun_seconds_mean": sum(rerun_seconds) / len(rerun_seconds)
        if rerun_seconds
        else None,
        "mismatches": mismatches,
    }
    return {
        "machine": machine,
        "method": {
            "timing": "time.perf_counter around server._extract_text(path) only; parsing excluded",
            "primary_pass": "one extraction per sample, in listed order, same process (first sample includes one-time RapidOCR model load)",
            "timing_rerun": "optional second extraction per sample after primary pass (warm engine); fields/text compared for determinism",
            "match_rules": "exact string equality for invoice_no/consignee; exact list equality for hs_codes; numeric equality within 1e-9 for total/qty/gross_weight_kg",
            "hosted": "temporary directory; cleaned unless --keep-temp",
        },
        "samples": [
            {
                "id": sample.id,
                "description": sample.description,
                "doc_key": sample.doc_key,
                "format": sample.fmt,
                "dpi": sample.dpi,
                "ground_truth": sample.truth,
            }
            for sample in SAMPLES
        ],
        "results": results,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Output rendering
# ---------------------------------------------------------------------------


def _md_cell(value: Any) -> str:
    if value is None:
        return "(missing)"
    if isinstance(value, (list, dict)):
        text = json.dumps(value, ensure_ascii=False)
    else:
        text = str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    machine = report["machine"]
    packages = machine["packages"]
    extractor = machine["extractor"]
    summary = report["summary"]
    has_rerun = any(item["rerun"] is not None for item in report["results"])

    lines: list[str] = []
    lines.append(f"# OCR Benchmark — {machine['date']}")
    lines.append("")
    lines.append("## Machine and versions")
    lines.append("")
    lines.append("| Item | Value |")
    lines.append("|---|---|")
    lines.append(f"| Date | {_md_cell(machine['date'])} |")
    lines.append(f"| OS | {_md_cell(machine['os'])} |")
    lines.append(f"| CPU | {_md_cell(machine['cpu'])} |")
    lines.append(
        f"| Logical CPUs | {_md_cell(machine['logical_cpus'])} |"
    )
    lines.append(f"| Architecture | {_md_cell(machine['architecture'])} |")
    lines.append(f"| Python | {_md_cell(machine['python'])} |")
    for name, version in packages.items():
        lines.append(f"| {name} | {_md_cell(version)} |")
    lines.append(
        f"| CJK font used | {_md_cell(machine.get('cjk_font', 'unknown'))} |"
    )
    lines.append(
        f"| Extractor | {extractor['module']} — `_extract_text`, `_parse_doc` "
        f"(OCR_DPI={extractor['ocr_dpi']}, OCR_MAX_PAGES={extractor['ocr_max_pages']}, "
        f"OCR_MIN_TEXT={extractor['ocr_min_text']}) |"
    )
    lines.append("")
    lines.append("## Samples")
    lines.append("")
    lines.append("| Sample | Doc | File type | DPI | Description | Ground-truth fields |")
    lines.append("|---|---|---|---:|---|---|")
    for sample in report["samples"]:
        lines.append(
            f"| {sample['id']} | {sample['doc_key']} | "
            f"{'Scanned PDF' if sample['format'] == 'pdf' else 'PNG'} | {sample['dpi']} | "
            f"{_md_cell(sample['description'])} | "
            f"{_md_cell(', '.join(sample['ground_truth'].keys()))} |"
        )
    lines.append("")
    lines.append("## Results (primary run, one extraction per sample)")
    lines.append("")
    header = "| Sample | Doc | File type | DPI | Status | OCR s"
    sep = "|---|---|---|---:|---|---:|"
    if has_rerun:
        header += " | Rerun s"
        sep += "|---:|"
    header += " | Fields correct | Field accuracy | Full-field match |"
    sep += "|---:|---:|---|"
    lines.append(header)
    lines.append(sep)
    for item in report["results"]:
        row = (
            f"| {item['id']} | {item['doc_key']} | {item['file_type']} | {item['dpi']} | "
            f"{item['status']} | {item['extract_seconds']:.2f} "
        )
        if has_rerun:
            rerun = item["rerun"]
            row += f"| {rerun['seconds']:.2f} " if rerun else "| — "
        row += (
            f"| {item['fields_correct']}/{item['fields_total']} | "
            f"{item['field_accuracy'] * 100:.1f}% | "
            f"{'YES' if item['full_match'] else 'NO'} |"
        )
        lines.append(row)
    total_row = (
        f"| **Total** | — | — | — | — | **{summary['primary_seconds_total']:.2f}** "
    )
    if has_rerun:
        if summary["rerun_seconds_total"] is not None:
            total_row += f"| **{summary['rerun_seconds_total']:.2f}** "
        else:
            total_row += "| — "
    total_row += (
        f"| **{summary['fields_correct']}/{summary['fields_total']}** | "
        f"**{summary['field_accuracy'] * 100:.1f}%** | "
        f"**{summary['samples_full_match']}/{summary['samples_total']}** |"
    )
    lines.append(total_row)
    lines.append("")
    lines.append(
        f"Primary OCR time: mean {summary['primary_seconds_mean']:.2f} s, "
        f"min {summary['primary_seconds_min']:.2f} s, max {summary['primary_seconds_max']:.2f} s."
    )
    if summary.get("rerun_seconds_mean") is not None:
        lines.append(
            f"Timing rerun (warm engine): mean {summary['rerun_seconds_mean']:.2f} s, "
            f"total {summary['rerun_seconds_total']:.2f} s."
        )
    rerun_checks = [item["rerun"] for item in report["results"] if item["rerun"]]
    if rerun_checks:
        text_same = sum(1 for r in rerun_checks if r["text_identical"])
        fields_same = sum(1 for r in rerun_checks if r["fields_identical"])
        lines.append(
            f"Rerun determinism: text identical on {text_same}/{len(rerun_checks)} samples; "
            f"parsed fields identical on {fields_same}/{len(rerun_checks)} samples."
        )
    lines.append("")
    lines.append("## Detected values vs ground truth")
    lines.append("")
    lines.append("| Sample | Field | Kind | Expected | Detected | Match |")
    lines.append("|---|---|---|---|---|---|")
    for item in report["results"]:
        for row in item["fields"]:
            lines.append(
                f"| {item['id']} | {row['field']} | {row['kind']} | "
                f"{_md_cell(row['expected'])} | {_md_cell(row['detected'])} | "
                f"{'YES' if row['match'] else 'NO'} |"
            )
    lines.append("")
    lines.append("## Mismatches")
    lines.append("")
    if summary["mismatches"]:
        lines.append("| Sample | Field | Expected | Detected |")
        lines.append("|---|---|---|---|")
        for mismatch in summary["mismatches"]:
            lines.append(
                f"| {mismatch['sample']} | {mismatch['field']} | "
                f"{_md_cell(mismatch['expected'])} | {_md_cell(mismatch['detected'])} |"
            )
    else:
        lines.append("None: all ground-truth fields matched exactly.")
    lines.append("")
    lines.append("## Match rules")
    lines.append("")
    for key, rule in report["method"].items():
        lines.append(f"- **{key}**: {rule}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Local OCR benchmark for Boxbridge (synthetic printed documents)."
    )
    parser.add_argument(
        "--timing-rerun",
        action="store_true",
        help="extract every sample a second time (warm engine) for timing and determinism checks",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full structured report as JSON instead of Markdown",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="keep generated sample files in the temporary directory",
    )
    args = parser.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError, OSError):
        pass

    report = run_benchmark(timing_rerun=args.timing_rerun, keep_temp=args.keep_temp)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
