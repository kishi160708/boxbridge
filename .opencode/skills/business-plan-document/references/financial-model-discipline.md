# Financial model discipline

A single Python file, no dependencies beyond the standard library, writing one
`data/model.json`. Nothing downstream is allowed to hold a number of its own.

## Structure

```
FX, PRICE, FEE_PCT/FEE_FIX     constants at the top
COGS per unit                  relay/storage/signing, named and small
DRIVERS                        one row per fiscal year: installs, conv, attach,
                               churn, accounts, seats-per-account
revenue loop                   pro one-off + subscription + seats + sponsorship
TEAM                           role, what they own, gross monthly, hire month
BURDEN                         employer cost multiplier (1.30 covers CN social
                               insurance and housing fund)
payroll by year                first year staged by hire month, later years flat
                               plus half-year cost for hires landing mid-year
OPEX lines                     marketing, infrastructure, G&A, compliance — four
                               named lines, each with its own driver
ebitda = gross - opex
ASK + USE_OF_FUNDS             six lines, asserted to sum to the ask
monthly cash                   24–30 rows: revenue, opex, ebitda, burn, balance
CAC / LTV / payback / churn
sensitivity                    2-driver matrix, usually conversion x attach
scenarios                      worst / base / best via multipliers on drivers
```

## Rules that prevent the usual failures

**Payroll is the constraint, not revenue.** A five-year software model is almost
always wrong in this direction: the team you need to build the thing costs more than
the revenue the thing earns for the first three years. That is fine and expected —
what is not fine is a model where it is invisible because payroll sits in a single
"operating costs" line. Print payroll as its own row against revenue for every year
and let the gap be visible.

**Calibrate drivers, never the conclusion.** If break-even lands outside the horizon,
the fix is one of: lower the org chart, raise the price, raise conversion, raise
attach. Pick one, change it, re-run, read the stdout table. Do not add an "other
income" line. Do not stretch the horizon silently.

**Two different acquisition numbers, never conflated:**

- *Marketing spend per install* = marketing budget / installs. This is what the
  marketing section quotes, and what makes a download target affordable-looking.
- *Cost per paying customer* = marketing budget / paying customers. This is what the
  LTV/CAC ratio uses.

A model that divides marketing by paying customers and calls it "cost per install"
produces a CAC around CNY 11 and an LTV/CAC of 24x — a number no investor believes,
and correctly so. Define both, name them differently in the document, and derive the
second from the first times the conversion rate.

**A recurring line must exist.** A one-time-purchase business has no defensible
growth story and a one-time revenue cap. The unit economics section has to show a
subscription line with its own COGS per seat-month, its own churn, and an LTV derived
as gross margin per month divided by monthly churn. One-off licence gross profit plus
attach rate times subscription LTV gives the blended customer value.

**Use of funds sums exactly.** Assert it in code:

```python
assert abs(sum(u[1] for u in USE) - ASK) < 1.0
```

Then derive the percentage column from the amounts, not the other way around. A
rounding mismatch in a use-of-funds table is the first thing a reader multiplies.

**Rounded percentages break column sums.** Whole-percent shares of four cost lines
routinely sum to 99 or 101 and a reader notices immediately. Use largest-remainder
apportionment so every column sums to exactly 100:

```python
raw  = [r[k] / total * 100 for k in keys]
base = [int(x) for x in raw]
rem  = sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)
for i in rem[: 100 - sum(base)]:
    base[i] += 1
```

**Milestones are read from the model.** A funding-milestones table saying "5,000
sync seats at month 24" when the model produces 1,250 is the single most damaging
kind of error in the document, because it is checkable in ten seconds. Build the
milestone list as model output:

```python
milestones=[dict(m=12, title="Sync live, about 173 paying seats", cost=..., ...)]
```

and read the seat and licence counts out of the cumulative monthly series.

**Cash low point is the real number.** Compute the monthly balance and report both
when the seed runs out (month N, balance X) and the minimum across the whole series.
A plan whose raise ends at negative cash is not finished.

## Sensitivity and scenarios

Two-axis matrix on the two drivers that dominate revenue — usually install-to-licence
conversion and subscription attach — holding everything else at base. Show it as both
a table and a heatmap. State which of the two matters more at the margin; usually it
is attach, because attach compounds and conversion does not.

Scenarios are multipliers on drivers, not hand-written revenue curves: worst 0.55
installs x 0.72 conversion plus higher churn, best 1.45 x 1.22 with lower churn. Costs
stay fixed within a year, so a downside scenario shows the cost base the company
cannot flex.

## Sensitivity to check before publishing

- gross margin flat and plausible across all years (software: 90%+)
- no year where gross profit is negative
- break-even year inside the horizon, with the EBITDA margin at that year stated
- cash never negative inside the round
- the share of the serviceable market the final-year plan requires — usually well
  under 1%, and that ratio is the most persuasive single number in the document
- every driver's first-year value defended in words, not just in the table
