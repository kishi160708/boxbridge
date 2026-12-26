"""Boxbridge 3-year scenario model (stdlib only).

All figures here are planning assumptions, not historical results or commitments.
Run: python docs/plan/model.py   -> prints table and writes docs/plan/model.json
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "model.json")

COST_PER_SHIPMENT_INFRA = 8.0  # hosting, OCR/AI, storage, payment fees [ASSUMPTION]
PARTNER_SHARE = 0.15  # referral / channel share of revenue [ASSUMPTION]
YEARS = [1, 2, 3]

SCENARIOS = {
    "conservative": {
        "fee": 150.0,
        "partners": [1, 4, 10],
        "shipments_per_partner_month": [4, 6, 8],
        "payroll": [12000.0, 24000.0, 48000.0],
        "gtm": [2000.0, 5000.0, 10000.0],
        "tools": [1000.0, 2000.0, 3000.0],
        "ga": [1000.0, 2000.0, 3000.0],
    },
    "base": {
        "fee": 200.0,
        "partners": [3, 12, 30],
        "shipments_per_partner_month": [8, 12, 18],
        "payroll": [30000.0, 96000.0, 240000.0],
        "tools": [3000.0, 6000.0, 15000.0],
        "gtm": [6000.0, 25000.0, 70000.0],
        "ga": [5000.0, 12000.0, 30000.0],
    },
    "stretch": {
        "fee": 250.0,
        "partners": [5, 25, 60],
        "shipments_per_partner_month": [10, 18, 24],
        "payroll": [40000.0, 180000.0, 420000.0],
        "tools": [4000.0, 12000.0, 25000.0],
        "gtm": [12000.0, 60000.0, 160000.0],
        "ga": [6000.0, 20000.0, 45000.0],
    },
}

FUNDING = {
    "ask_usd": 50000,
    "status": "indicative post-competition pre-seed; not raised, not a commitment",
    "use_of_funds": {
        "product_security_ocr": 17500,
        "pilot_operations_and_data": 10000,
        "go_to_market": 10000,
        "compliance_legal_advisory": 7500,
        "reserve": 5000,
    },
}
assert sum(FUNDING["use_of_funds"].values()) == FUNDING["ask_usd"]


def one(name, a):
    rows = []
    for i, year in enumerate(YEARS):
        shipments = a["partners"][i] * a["shipments_per_partner_month"][i] * 12
        revenue = shipments * a["fee"]
        cogs = revenue * PARTNER_SHARE + shipments * COST_PER_SHIPMENT_INFRA
        opex = a["payroll"][i] + a["gtm"][i] + a["tools"][i] + a["ga"][i]
        ebitda = revenue - cogs - opex
        rows.append(
            {
                "year": year,
                "partners": a["partners"][i],
                "shipments_per_partner_month": a["shipments_per_partner_month"][i],
                "shipments": shipments,
                "fee_usd": a["fee"],
                "revenue_usd": round(revenue, 2),
                "cogs_usd": round(cogs, 2),
                "gross_margin_pct": round((revenue - cogs) / revenue * 100, 1)
                if revenue
                else 0.0,
                "payroll_usd": a["payroll"][i],
                "gtm_usd": a["gtm"][i],
                "tools_usd": a["tools"][i],
                "ga_usd": a["ga"][i],
                "opex_usd": round(opex, 2),
                "ebitda_usd": round(ebitda, 2),
            }
        )
    return rows


def build():
    out = {
        "currency": "USD",
        "note": "Planning assumptions only; not historical results, forecasts or commitments.",
        "assumptions": {
            "partner_revenue_share": PARTNER_SHARE,
            "variable_infra_cost_per_shipment_usd": COST_PER_SHIPMENT_INFRA,
            "countries": "China -> Indonesia corridor first",
        },
        "scenarios": {name: one(name, a) for name, a in SCENARIOS.items()},
        "funding": FUNDING,
    }
    for rows in out["scenarios"].values():
        assert len(rows) == 3 and all(r["revenue_usd"] >= 0 for r in rows)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


def check_doc(out):
    """Fail if any headline model figure is missing from the business plan draft."""
    path = os.path.join(HERE, "business-plan.md")
    if not os.path.exists(path):
        print(f"SKIP check: {path} not found")
        return
    doc = open(path, encoding="utf-8").read()
    missing = []
    for sc, rows in out["scenarios"].items():
        for r in rows:
            keys = (
                ("revenue_usd", "opex_usd", "ebitda_usd")
                if sc == "base"
                else ("revenue_usd", "ebitda_usd")
            )
            for key in keys:
                s = f"{r[key]:,.0f}"
                if s not in doc:
                    missing.append(f"{sc} Y{r['year']} {key}={s}")
    if f"{out['funding']['ask_usd']:,}" not in doc:
        missing.append("funding ask")
    if missing:
        raise SystemExit("PLAN FIGURES MISSING: " + "; ".join(missing))
    print(f"PLAN FIGURES OK ({path})")


def main():
    out = build()
    print(
        f"{'scenario':<13}{'year':<5}{'partners':>9}{'shpt/mo':>8}{'shpts':>8}"
        f"{'revenue':>12}{'GM%':>7}{'opex':>11}{'EBITDA':>11}"
    )
    for name, rows in out["scenarios"].items():
        for r in rows:
            print(
                f"{name:<13}{r['year']:<5}{r['partners']:>9}"
                f"{r['shipments_per_partner_month']:>8}{r['shipments']:>8}"
                f"{r['revenue_usd']:>12,.0f}{r['gross_margin_pct']:>7}"
                f"{r['opex_usd']:>11,.0f}{r['ebitda_usd']:>11,.0f}"
            )
    print(
        f"\nFunding ask: ${out['funding']['ask_usd']:,} "
        f"(sum of use-of-funds = ${sum(out['funding']['use_of_funds'].values()):,})"
    )
    print(f"Wrote {OUT}")
    if "--check" in __import__("sys").argv:
        check_doc(out)


if __name__ == "__main__":
    main()
