"""The web page carries its own JavaScript port of the package; check that both give the same numbers."""
import csv
import json
import re
import shutil
import subprocess
import unittest
from datetime import date
from pathlib import Path

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, bootstrap
from fixed_income.dated_bond import DAY_COUNTS, DatedBond
from fixed_income.portfolio import SCENARIOS, holding_risk, portfolio_risk, read_portfolio, scenario_estimate, scenario_pnl
from fixed_income.risk import curve_risk, key_rate_durations, yield_risk, z_spread

ROOT = Path(__file__).parents[1]
HTML = (ROOT / "web" / "bond-calculator.html").read_text(encoding="utf-8")
PORTFOLIO = ROOT / "data" / "synthetic_portfolio.csv"
SETTLE = "2026-12-21"
with (ROOT / "data" / "synthetic_par_curve.csv").open(newline="") as f:
    PAR = [(float(r["years"]), float(r["par_yield_decimal"]), int(r["frequency"])) for r in csv.DictReader(f)]

# coupon, years, frequency, yield
BONDS = [(0.03, 5, 1, 0.04), (0.05, 8, 2, 0.031), (0, 10, 1, 0.02), (0.04, 0.5, 12, 0.09), (0.02, 7.25, 4, -0.01)]
# settlement, maturity, frequency, day count: ordinary dates, month ends, leap day, on a coupon date
DATED = [(s, m, f, dc)
         for s, m in ((SETTLE, "2031-03-15"), ("2027-01-31", "2030-08-31"), ("2028-02-29", "2029-08-30"), ("2026-03-15", "2031-03-15"))
         for f in (1, 2, 4, 12) for dc in DAY_COUNTS]

# settlement, maturity, call date, frequency, day count: same cash flows as a bond maturing on the call date
CALLS = [(SETTLE, "2033-06-17", "2029-06-17", 2, "ACT/365F"), (SETTLE, "2035-05-25", "2027-05-25", 1, "30/360")]

JS = """
const out = {}, put = (k, ...v) => { out[k] = v; };
const risk = r => [r.price, r.macaulay, r.duration, r.convexity, r.dv01];
for (const [c, n, f, y] of IN.bonds) {
  const b = FI.bond(100, c, n, f).flows, p = FI.price(b, f, y);
  put(`bond ${n}`, p, FI.solve(r => FI.price(b, f, r), p, f), ...risk(FI.yieldRisk(b, f, y)));
}
for (const [s, m, f, dc] of IN.dated) {
  const a = FI.datedBond(100, 0.03, FI.parseDate(m), f, dc).at(FI.parseDate(s));
  put(`dated ${s} ${m} ${f} ${dc}`, a.accrued, FI.price(a.flows, f, 0.04), FI.solve(y => FI.price(a.flows, f, y), 95 + a.accrued, f));
}
for (const [s, m, call, f, dc] of IN.calls) {
  const a = FI.redeemAt(FI.datedBond(100, 0.03, FI.parseDate(m), f, dc).at(FI.parseDate(s)), FI.parseDate(call), 100);
  put(`call ${call} ${f}`, a.accrued, FI.price(a.flows, f, 0.04));
}
for (const method of IN.methods) {
  const c = FI.bootstrap(IN.par.map(([t, y, f]) => [FI.bond(100, y, t, f).flows, 100]), method);
  put(`curve ${method}`, ...c.zeros, c.zero(0.25), c.df(4), c.forward(3.5, 6));
  for (const [cp, n, f, y] of IN.bonds) {
    const b = FI.bond(100, cp, n, f).flows, z = FI.zSpread(b, c, FI.price(b, f, y));
    put(`curve risk ${method} ${n}`, z, ...risk(FI.curveRisk(b, c, z)), ...FI.keyRates(b, c, z).map(k => k[1]));
  }
  const hs = FI.readPortfolio(IN.portfolio, FI.parseDate(IN.settle)).map(h => FI.holdingRisk(h, c)), t = FI.portfolioRisk(hs);
  put(`portfolio ${method}`, ...hs.map(h => h.spread), ...risk(t.risk), ...t.keyRates.map(k => k[1]));
  for (const s of FI.SCENARIOS)
    put(`scenario ${method} ${s[0]}`, ...hs.map(h => FI.scenarioPnl(h, c, s)), ...hs.map(h => FI.scenarioEstimate(h, s)));
}
console.log(JSON.stringify(out));
"""


def risk_values(r):
    return [r.price, r.macaulay, r.duration, r.convexity, r.dv01]


def python_values():
    out = {}
    for c, n, f, y in BONDS:
        b = Bond(100, c, n, f)
        out[f"bond {n}"] = [b.price(y), b.yield_to_maturity(b.price(y)), *risk_values(yield_risk(b.cashflows(), y, f))]
    for s, m, f, dc in DATED:
        b, sd = DatedBond(100, 0.03, date.fromisoformat(m), f, dc), date.fromisoformat(s)
        out[f"dated {s} {m} {f} {dc}"] = [b.accrued_interest(sd), b.dirty_price(sd, 0.04), b.yield_from_clean(sd, 95)]
    for s, _, call, f, dc in CALLS:
        b, sd = DatedBond(100, 0.03, date.fromisoformat(call), f, dc), date.fromisoformat(s)
        out[f"call {call} {f}"] = [b.accrued_interest(sd), b.dirty_price(sd, 0.04)]
    for method in INTERPOLATIONS:
        c = bootstrap([(Bond(100, y, t, f).cashflows(), 100) for t, y, f in PAR], method)
        out[f"curve {method}"] = [*c.zeros, c.zero(0.25), c.df(4), c.forward(3.5, 6)]
        for cp, n, f, y in BONDS:
            b = Bond(100, cp, n, f)
            z = z_spread(b.cashflows(), c, b.price(y))
            out[f"curve risk {method} {n}"] = [z, *risk_values(curve_risk(b.cashflows(), c, z)),
                                               *(d for _, d in key_rate_durations(b.cashflows(), c, z))]
        hs = [holding_risk(h, c) for h in read_portfolio(PORTFOLIO, date.fromisoformat(SETTLE))]
        total, key_rates = portfolio_risk(hs)
        out[f"portfolio {method}"] = [*(h.spread for h in hs), *risk_values(total), *(d for _, d in key_rates)]
        for s in SCENARIOS:
            out[f"scenario {method} {s.name}"] = [*(scenario_pnl(h, c, s) for h in hs), *(scenario_estimate(h, s) for h in hs)]
    return out


class WebParityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_same_numbers(self):
        model = re.search(r'<script id="model">(.*?)</script>', HTML, re.S).group(1)
        inputs = {"bonds": BONDS, "dated": DATED, "calls": CALLS, "methods": INTERPOLATIONS, "par": PAR, "settle": SETTLE,
                  "portfolio": PORTFOLIO.read_text(encoding="utf-8")}
        run = subprocess.run(["node", "-"], input=f"{model}\nconst IN = {json.dumps(inputs)};\n{JS}",
                             capture_output=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stderr)
        js, py = json.loads(run.stdout), python_values()
        self.assertEqual(js.keys(), py.keys())
        for case, expected in py.items():
            with self.subTest(case):
                self.assertEqual(len(js[case]), len(expected))
                for i, (a, b) in enumerate(zip(js[case], expected)):
                    self.assertAlmostEqual(a, b, delta=1e-9 * max(1, abs(b)), msg=f"value {i}")

    def test_page_starts_from_the_sample_data(self):
        textarea = re.search(r'<textarea id="holdings"[^>]*>(.*?)</textarea>', HTML, re.S).group(1)
        self.assertEqual(textarea.split(), PORTFOLIO.read_text(encoding="utf-8").split())
        tenors, pars = re.search(r"const TENORS = \[(.*?)\], PAR = \[(.*?)\]", HTML).groups()
        self.assertEqual([float(t) for t in tenors.split(",")], [t for t, _, _ in PAR])
        for shown, (_, y, _) in zip(pars.split(","), PAR):
            self.assertAlmostEqual(float(shown) / 100, y, places=12)
