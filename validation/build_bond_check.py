"""Build validation/bond_check.xlsx: live Excel formulas checked against this package.

openpyxl is not a project dependency. Run:  uv run --with openpyxl python validation/build_bond_check.py [output.xlsx]
Excel fills in the results when it opens the file.
"""
import csv
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

from fixed_income.bond import Bond
from fixed_income.curve import bootstrap
from fixed_income.dated_bond import DAY_COUNTS, DatedBond
from fixed_income.portfolio import SCENARIOS, Scenario, holding_risk, portfolio_risk, read_portfolio, scenario_pnl
from fixed_income.risk import yield_risk

ROOT = Path(__file__).parents[1]
SETTLE = date(2026, 12, 21)
MAX_PERIODS = 60  # cash flow rows on the single-bond sheets
MAX_PAYMENTS = 40  # cash flow rows per portfolio bond

# ---------- Python results for the sample inputs ----------
bond, ytm = Bond(100_000_000, 0.03, 5, 1), 0.04
y_risk = yield_risk(bond.cashflows(), ytm, bond.frequency)
dated = DatedBond(100_000_000, 0.03, date(2031, 3, 15), 2)
with (ROOT / "data" / "synthetic_par_curve.csv").open(newline="") as f:
    par = [(float(r["years"]), float(r["par_yield_decimal"]), int(r["frequency"])) for r in csv.DictReader(f)]
assert all(m == 2 for _, _, m in par), "The Zero curve sheet assumes semiannual par yields."
curve = bootstrap([(Bond(100, y, t, m).cashflows(), 100) for t, y, m in par])
portfolio_csv = ROOT / "data" / "synthetic_portfolio.csv"
with portfolio_csv.open(newline="", encoding="utf-8") as f:
    holdings = list(csv.DictReader(f))
risks = [holding_risk(h, curve) for h in read_portfolio(portfolio_csv, SETTLE)]
total, _ = portfolio_risk(risks)
scenarios = (Scenario("Your scenario", 0.005, 0.01, 0.0025), *SCENARIOS)

# ---------- styles ----------
BLUE, BLACK, GREEN = "0000FF", "000000", "008000"
INPUT_FILL, HEAD_FILL = PatternFill("solid", fgColor="FFFF00"), PatternFill("solid", fgColor="E7E6E6")
RULE = Side(style="thin", color="A6A6A6")
MONEY, PCT, RATE, NUM, DATE, INT = "#,##0.00", "0.00%", "0.000000%", "0.000000", "yyyy-mm-dd", "0"

wb = Workbook()
summary = wb.active
summary.title = "Summary"


def put(ws, ref, value, fmt=None, kind=None, bold=False):
    """kind: 'input' (blue on yellow), 'python' (blue, pasted from Python); otherwise formula or label."""
    c = ws[ref]
    c.value = value
    color = BLUE if kind else GREEN if isinstance(value, str) and value.startswith("=") and "!" in value else BLACK
    c.font = Font(name="Arial", size=10, color=color, bold=bold)
    if kind == "input":
        c.fill = INPUT_FILL
    if fmt:
        c.number_format = fmt
    return c


def sheet(title, heading, note, widths):
    ws = summary if title == "Summary" else wb.create_sheet(title)
    ws["A1"].value, ws["A1"].font = heading, Font(name="Arial", size=14, bold=True)
    ws["A2"].value, ws["A2"].font = note, Font(name="Arial", size=10, italic=True, color="595959")
    ws.sheet_view.showGridLines = False
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[col(i)].width = w
    return ws


def header(ws, row, labels, start=1):
    for i, text in enumerate(labels, start):
        c = ws.cell(row, i, text)
        c.font, c.fill = Font(name="Arial", size=10, bold=True), HEAD_FILL
        c.border = Border(bottom=RULE)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i == start else "right")


def section(ws, ref, text):
    ws[ref].value, ws[ref].font = text, Font(name="Arial", size=11, bold=True)


def choices(ws, ref, values):
    dv = DataValidation(type="list", formula1='"' + ",".join(map(str, values)) + '"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(ref)


def accrued(face, coupon, freq, dc, prev, nxt, settle):
    """Excel formula body for accrued interest under the four day counts."""
    days30 = (f"(360*(YEAR({settle})-YEAR({prev}))+30*(MONTH({settle})-MONTH({prev}))"
              f"+IF(AND(DAY({settle})=31,DAY({prev})>=30),30,DAY({settle}))-MIN(DAY({prev}),30))")
    return (f'{face}*{coupon}*IF({dc}="ACT/ACT-ICMA",({settle}-{prev})/({nxt}-{prev})/{freq},'
            f'IF({dc}="ACT/365F",({settle}-{prev})/365,IF({dc}="ACT/360",({settle}-{prev})/360,{days30}/360)))')


def back_from(maturity, months):
    """Coupon date `months` before maturity; month-end maturities stay on month ends."""
    return f"IF(DAY({maturity}+1)=1,EOMONTH({maturity},-{months}),EDATE({maturity},-{months}))"


# ---------- Price & YTM ----------
ws = sheet("Price & YTM", "Price and yield to maturity (P04.01)",
           "Bond priced on a coupon date. Change the yellow cells.", (34, 20, 20, 18, 20))
for r, (label, v, fmt) in enumerate((("Face value (THB)", bond.face_value, MONEY), ("Coupon rate a year", bond.coupon_rate, PCT),
                                     ("Years to maturity", bond.years, "0.00"), ("Coupons a year", bond.frequency, INT),
                                     ("Yield to maturity (nominal)", ytm, PCT)), 4):
    put(ws, f"A{r}", label)
    put(ws, f"B{r}", v, fmt, "input")
choices(ws, "B7", (1, 2, 4, 12))
put(ws, "A9", "Coupon periods")
put(ws, "B9", f'=IF(AND(ABS(B6*B7-ROUND(B6*B7,0))<0.000000001,B6*B7>=1,B6*B7<={MAX_PERIODS}),ROUND(B6*B7,0),NA())', INT)
put(ws, "C9", f"Whole periods only, at most {MAX_PERIODS}; otherwise #N/A")
put(ws, "A10", "Coupon each period (THB)")
put(ws, "B10", "=B4*B5/B7", MONEY)
first, last = 18, 17 + MAX_PERIODS
for r, (label, f, fmt) in enumerate((("Price (THB)", f"=SUM(E{first}:E{last})", MONEY), ("Price per 100", "=100*B11/B4", NUM),
                                     ("Excel PV function (THB)", "=PV(B8/B7,B9,-B10,-B4)", MONEY),
                                     ("Yield solved by Excel RATE", "=RATE(B9,B10,-B11,B4,0,B8/B7)*B7", RATE)), 11):
    put(ws, f"A{r}", label, bold=r == 11)
    put(ws, f"B{r}", f, fmt, bold=r == 11)
put(ws, "C13", "Closed-form check of the price above")
put(ws, "C14", "Should return the yield in B8")
section(ws, "A16", "Cash flows")
header(ws, 17, ("Period", "Time (years)", "Cash flow", "Discount factor", "Present value"))
for r in range(first, last + 1):
    k = r - first + 1
    put(ws, f"A{r}", f'=IF({k}<=$B$9,{k},"")', INT)
    put(ws, f"B{r}", f'=IF(A{r}="","",A{r}/$B$7)', "0.0000")
    put(ws, f"C{r}", f'=IF(A{r}="","",$B$10+IF(A{r}=$B$9,$B$4,0))', MONEY)
    put(ws, f"D{r}", f'=IF(A{r}="","",(1+$B$8/$B$7)^-A{r})', "0.00000000")
    put(ws, f"E{r}", f'=IF(A{r}="","",C{r}*D{r})', MONEY)
ws.freeze_panes = "A4"

# ---------- Settlement ----------
ws = sheet("Settlement", "Accrued interest, clean and dirty price (P04.02)",
           "Bond priced on any settlement date. Change the yellow cells.", (34, 20, 20, 18, 20, 4, 16))
for r, (label, v, fmt) in enumerate((("Face value (THB)", dated.face_value, MONEY), ("Coupon rate a year", dated.coupon_rate, PCT),
                                     ("Coupons a year", dated.frequency, INT), ("Settlement date", SETTLE, DATE),
                                     ("Maturity date", dated.maturity, DATE), ("Accrued interest day count", dated.day_count, None),
                                     ("Yield to maturity (nominal)", ytm, PCT)), 4):
    put(ws, f"A{r}", label)
    put(ws, f"B{r}", v, fmt, "input").alignment = Alignment(horizontal="right")
choices(ws, "B6", (1, 2, 4, 12))
choices(ws, "B9", DAY_COUNTS)
first, last = 30, 29 + MAX_PERIODS
rows = (("Coupons still to come", f'=IF(COUNTIF(G{first}:G{last + 1},">"&B7)<={MAX_PERIODS},COUNTIF(G{first}:G{last + 1},">"&B7),NA())', INT),
        ("Last coupon date", "=" + back_from("B8", "B11*12/B6"), DATE), ("Next coupon date", "=" + back_from("B8", "(B11-1)*12/B6"), DATE),
        ("Days accrued", "=B7-B12", INT), ("Days in coupon period", "=B13-B12", INT),
        ("Dirty price (THB)", f"=SUM(E{first}:E{last})", MONEY),
        ("Accrued interest (THB)", "=" + accrued("B4", "B5", "B6", "B9", "B12", "B13", "B7"), MONEY),
        ("Clean price (THB)", "=B16-B17", MONEY), ("Clean price per 100", "=100*B18/B4", NUM))
for r, (label, f, fmt) in enumerate(rows, 11):
    put(ws, f"A{r}", label, bold=r in (16, 17, 18))
    put(ws, f"B{r}", f, fmt, bold=r in (16, 17, 18))
section(ws, "A21", "Excel bond functions (basis 1 = actual/actual)")
rows = (("Last coupon date, COUPPCD", '=IFERROR(COUPPCD(B7,B8,B6,1),"n/a")', DATE),
        ("Dirty price per 100, PRICE + accrued", '=IFERROR(PRICE(B7,B8,B5,B10,100,B6,1)+100*B5/B6*COUPDAYBS(B7,B8,B6,1)/COUPDAYS(B7,B8,B6,1),"n/a")', NUM),
        ("Yield, YIELD", '=IFERROR(YIELD(B7,B8,B5,100*B16/B4-100*B5/B6*COUPDAYBS(B7,B8,B6,1)/COUPDAYS(B7,B8,B6,1),100,B6,1),"n/a")', RATE))
for r, (label, f, fmt) in enumerate(rows, 22):
    put(ws, f"A{r}", label)
    put(ws, f"B{r}", f, fmt).alignment = Alignment(horizontal="right")
put(ws, "C22", "Excel has no monthly bond functions: n/a when coupons are monthly")
put(ws, "C23", "In the final coupon period Excel uses simple interest, so PRICE and YIELD differ slightly there")
section(ws, "A28", "Payments after settlement")
header(ws, 29, ("Payment", "Date", "Cash flow", "Discount factor", "Present value"))
header(ws, 29, ("Dates back from maturity",), 7)
for r in range(first, last + 1):
    k = r - first + 1
    put(ws, f"A{r}", f'=IF({k}<=$B$11,{k},"")', INT)
    put(ws, f"B{r}", f'=IF(A{r}="","",{back_from("$B$8", f"($B$11-A{r})*12/$B$6")})', DATE)
    put(ws, f"C{r}", f'=IF(A{r}="","",$B$4*$B$5/$B$6+IF(A{r}=$B$11,$B$4,0))', MONEY)
    put(ws, f"D{r}", f'=IF(A{r}="","",(1+$B$10/$B$6)^-(A{r}-1+($B$13-$B$7)/$B$15))', "0.00000000")
    put(ws, f"E{r}", f'=IF(A{r}="","",C{r}*D{r})', MONEY)
for r in range(first, last + 2):
    put(ws, f"G{r}", "=" + back_from("$B$8", f"{r - first}*12/$B$6"), DATE)
ws.freeze_panes = "A4"

# ---------- Zero curve ----------
ws = sheet("Zero curve", "Zero curve from par yields (P04.03)",
           "Linear interpolation of continuously compounded zero rates. Zero rates were solved in Python; the last two columns prove them.",
           (16, 16, 20, 18, 18, 18, 20, 14))
header(ws, 4, ("Years", "Par yield (semiannual)", "Zero rate (continuous)", "Zero rate (annual)", "Discount factor",
               "Forward from previous node", "Par bond price on curve", "Prices at 100?"))
n0, n1 = 5, 4 + len(par)
g0, g1 = n1 + 11, n1 + 30
for r, ((t, y, _), z) in enumerate(zip(par, curve.zeros), n0):
    put(ws, f"A{r}", t, "0.0", "python")
    put(ws, f"B{r}", y, PCT, "input")
    put(ws, f"C{r}", z, RATE, "python")
    put(ws, f"D{r}", f"=EXP(C{r})-1", RATE)
    put(ws, f"E{r}", f"=EXP(-C{r}*A{r})", "0.00000000")
    put(ws, f"F{r}", f"=C{r}" if r == n0 else f"=(C{r}*A{r}-C{r - 1}*A{r - 1})/(A{r}-A{r - 1})", RATE)
    put(ws, f"G{r}", f"=100*B{r}/2*SUMPRODUCT(($A${g0}:$A${g1}<=A{r})*$C${g0}:$C${g1})+100*E{r}", "0.00000000")
    put(ws, f"H{r}", f'=IF(ABS(G{r}-100)<0.000001,"Yes","Re-solve")').alignment = Alignment(horizontal="right")
wb.defined_names["CurveT"] = DefinedName("CurveT", attr_text=f"'Zero curve'!$A${n0}:$A${n1}")
wb.defined_names["CurveZ"] = DefinedName("CurveZ", attr_text=f"'Zero curve'!$C${n0}:$C${n1}")
N = len(par)
for i, text in enumerate(("If you change a par yield, the zero rate at that node and every later one must be solved again.",
                          "From the shortest changed node to the longest: Data > What-If Analysis > Goal Seek,",
                          "set the cell in column G to 100 by changing the zero rate in column C of the same row.",
                          "Goal Seek stops early by default: File > Options > Formulas, set Maximum Change to 0.0000001.",
                          "The Z-spreads on the Portfolio sheet then need solving again too."), n1 + 2):
    put(ws, f"A{i}", text)
section(ws, f"A{g0 - 2}", "Discount factors at semiannual coupon dates")
header(ws, g0 - 1, ("Years", "Zero rate", "Discount factor"))


def zero_at(t):
    i = f"MATCH({t},CurveT,1)"
    return (f"IF({t}<=INDEX(CurveT,1),INDEX(CurveZ,1),IF({t}>INDEX(CurveT,{N}),NA(),IF({t}=INDEX(CurveT,{N}),INDEX(CurveZ,{N}),"
            f"INDEX(CurveZ,{i})+({t}-INDEX(CurveT,{i}))*(INDEX(CurveZ,{i}+1)-INDEX(CurveZ,{i}))/(INDEX(CurveT,{i}+1)-INDEX(CurveT,{i})))))")


for r in range(g0, g1 + 1):
    put(ws, f"A{r}", (r - g0 + 1) / 2, "0.0")
    put(ws, f"B{r}", "=" + zero_at(f"A{r}"), RATE)
    put(ws, f"C{r}", f"=EXP(-B{r}*A{r})", "0.00000000")
ws.freeze_panes = "A5"

# ---------- Risk ----------
P = "'Price & YTM'!"
ws = sheet("Risk", "Duration, DV01 and convexity (P04.04)",
           "Uses the bond and yield on the Price & YTM sheet. Change them there.", (34, 20, 20, 20, 20))
first, last = 28, 27 + MAX_PERIODS
rows = (("Price (THB)", f"={P}B11", MONEY), ("Macaulay duration (years)", f"=SUM(D{first}:D{last})/B4", NUM),
        ("Modified duration", f"=B5/(1+{P}B8/{P}B7)", NUM), ("DV01 (THB)", "=B6*B4*0.0001", MONEY),
        ("Convexity", f"=SUM(E{first}:E{last})/B4/(1+{P}B8/{P}B7)^2", NUM))
for r, (label, f, fmt) in enumerate(rows, 4):
    put(ws, f"A{r}", label, bold=True)
    put(ws, f"B{r}", f, fmt, bold=True)


def reprice(shift):
    return f"PV(({P}$B$8+{shift})/{P}$B$7,{P}$B$9,-{P}$B$10,-{P}$B$4)"


section(ws, "A10", "Independent Excel checks")
maturity = f"EDATE(DATE(2001,1,1),ROUND({P}B6*12,0))"
rows = (("Macaulay duration, DURATION", f'=IFERROR(DURATION(DATE(2001,1,1),{maturity},{P}B5,{P}B8,{P}B7,0),"n/a")', NUM),
        ("Modified duration, MDURATION", f'=IFERROR(MDURATION(DATE(2001,1,1),{maturity},{P}B5,{P}B8,{P}B7,0),"n/a")', NUM),
        ("Convexity by repricing +/- 10 bp", f"=({reprice('0.001')}+{reprice('-0.001')}-2*{reprice('0')})/(0.001^2*{reprice('0')})", NUM))
for r, (label, f, fmt) in enumerate(rows, 11):
    put(ws, f"A{r}", label)
    put(ws, f"B{r}", f, fmt).alignment = Alignment(horizontal="right")
put(ws, "C11", "Dummy dates on the 1st of a month, 30/360; n/a for monthly coupons")
section(ws, "A16", "Change in price when yield moves (THB)")
header(ws, 17, ("Yield change (bp)", "Full reprice", "Duration only", "With convexity", "Error with convexity"))
SHIFTS = (-200, -100, -50, 50, 100, 200)
for r, bp in enumerate(SHIFTS, 18):
    put(ws, f"A{r}", bp, "+0;-0;0", "input").alignment = Alignment(horizontal="left")
    put(ws, f"B{r}", f"={reprice(f'A{r}/10000')}-$B$4", MONEY)
    put(ws, f"C{r}", f"=-$B$6*$B$4*A{r}/10000", MONEY)
    put(ws, f"D{r}", f"=C{r}+0.5*$B$8*$B$4*(A{r}/10000)^2", MONEY)
    put(ws, f"E{r}", f"=D{r}-B{r}", MONEY)
section(ws, "A26", "Weighted cash flows")
header(ws, 27, ("Period", "Time t (years)", "Present value", "t x PV", "t x (t + 1/m) x PV"))
for r in range(first, last + 1):
    src = 18 + r - first
    put(ws, f"A{r}", f"={P}A{src}", INT)
    put(ws, f"B{r}", f"={P}B{src}", "0.0000")
    put(ws, f"C{r}", f"={P}E{src}", MONEY)
    put(ws, f"D{r}", f'=IF(A{r}="","",B{r}*C{r})', MONEY)
    put(ws, f"E{r}", f'=IF(A{r}="","",B{r}*(B{r}+1/{P}$B$7)*C{r})', MONEY)
ws.freeze_panes = "A4"

# ---------- Portfolio ----------
ws = sheet("Portfolio", "Portfolio value, risk and scenarios (P04.05)",
           "Durations are to the zero curve. Z-spreads were solved in Python; Model value proves them against Market value.",
           (28, 16, 16, 14, 16, 16, 16, 16, 16, 16, 18, 16, 18, 18, 12, 12, 12, 14, 10))
put(ws, "A4", "Settlement date")
put(ws, "B4", SETTLE, DATE, "input")
header(ws, 6, ("Bond", "Face value (THB)", "Coupon rate", "Maturity", "Coupons a year (1, 2, 4)", "Day count", "Clean price per 100",
               "Z-spread", "Last coupon", "Next coupon", "Payments left", "Accrued interest", "Market value", "Model value",
               "Values agree?", "Effective duration", "Convexity", "DV01 (THB)", "Weight"))
ws.row_dimensions[6].height = 42
h0, h1 = 7, 6 + len(holdings)
tot = h1 + 1
F = "'Portfolio flows'!"
f0, f1 = 5, 4 + len(holdings) * MAX_PAYMENTS
for i, (r, row, h) in enumerate(zip(range(h0, h1 + 1), holdings, risks), 1):
    values = (row["bond_id"], float(row["face_value_thb"]), float(row["coupon_rate_decimal"]), date.fromisoformat(row["maturity"]),
              int(row["frequency"]), row["day_count"], float(row["clean_price_per_100"]))
    for c, (v, fmt) in enumerate(zip(values, (None, "#,##0", PCT, DATE, INT, None, "0.0000")), 1):
        put(ws, f"{col(c)}{r}", v, fmt, "input").alignment = Alignment(horizontal="left" if c == 1 else "right")
    put(ws, f"H{r}", h.spread, RATE, "python")
    put(ws, f"I{r}", f"=COUPPCD($B$4,D{r},E{r},1)", DATE)
    put(ws, f"J{r}", f"=COUPNCD($B$4,D{r},E{r},1)", DATE)
    put(ws, f"K{r}", f"=IF(COUPNUM($B$4,D{r},E{r},1)<={MAX_PAYMENTS},COUPNUM($B$4,D{r},E{r},1),NA())", INT)
    put(ws, f"L{r}", "=" + accrued(f"B{r}", f"C{r}", f"E{r}", f"F{r}", f"I{r}", f"J{r}", "$B$4"), MONEY)
    put(ws, f"M{r}", f"=B{r}*G{r}/100+L{r}", MONEY)

    def flows_sum(c):
        return f"SUMIF({F}$A${f0}:$A${f1},{i},{F}{c}${f0}:{c}${f1})"

    put(ws, f"N{r}", "=" + flows_sum("G"), MONEY)
    put(ws, f"O{r}", f'=IF(ABS(N{r}/M{r}-1)<0.00000001,"Yes","Re-solve")').alignment = Alignment(horizontal="right")
    put(ws, f"P{r}", f"={flows_sum('H')}/N{r}", NUM)
    put(ws, f"Q{r}", f"={flows_sum('I')}/N{r}", NUM)
    put(ws, f"R{r}", f"=P{r}*N{r}*0.0001", MONEY)
    put(ws, f"S{r}", f"=M{r}/$M${tot}", "0.0%")
    choices(ws, f"E{r}", (1, 2, 4))
    choices(ws, f"F{r}", DAY_COUNTS)
put(ws, f"A{tot}", "Total", bold=True)
for c, f, fmt in (("B", f"=SUM(B{h0}:B{h1})", "#,##0"), ("L", f"=SUM(L{h0}:L{h1})", MONEY), ("M", f"=SUM(M{h0}:M{h1})", MONEY),
                  ("N", f"=SUM(N{h0}:N{h1})", MONEY), ("P", f"=SUMPRODUCT(P{h0}:P{h1},N{h0}:N{h1})/N{tot}", NUM),
                  ("Q", f"=SUMPRODUCT(Q{h0}:Q{h1},N{h0}:N{h1})/N{tot}", NUM), ("R", f"=SUM(R{h0}:R{h1})", MONEY),
                  ("S", f"=SUM(S{h0}:S{h1})", "0.0%")):
    put(ws, f"{c}{tot}", f, fmt, bold=True)
for c in range(1, 20):
    ws.cell(tot, c).border = Border(top=RULE)
put(ws, f"A{tot + 1}", "If you change a bond, its price, the date or the curve: Goal Seek the Z-spread in column H until Model value (N) equals Market value (M).")
sh = tot + 4
section(ws, f"A{sh - 1}", "Scenarios: gain or loss from full repricing (THB)")
header(ws, sh, ("Scenario", "Zero rates at first node (bp)", "Zero rates at last node (bp)", "Z-spreads (bp)", "Total", "% of value",
                *(None for _ in holdings)))
ws.row_dimensions[sh].height = 42
for i in range(len(holdings)):
    ws.cell(sh, 7 + i).value = f"=A{h0 + i}"
s0 = sh + 1
for j, s in enumerate(scenarios):
    r = s0 + j
    put(ws, f"A{r}", s.name)
    for c, v in zip("BCD", (s.short, s.long, s.spread)):
        put(ws, f"{c}{r}", round(v * 1e4, 6), "+0;-0;0", "input")
    end = col(6 + len(holdings))
    put(ws, f"E{r}", f"=SUM(G{r}:{end}{r})", MONEY, bold=True)
    put(ws, f"F{r}", f"=E{r}/$N${tot}", PCT)
    for i in range(len(holdings)):
        c = col(10 + j)
        put(ws, f"{col(7 + i)}{r}", f"=SUMIF({F}$A${f0}:$A${f1},{i + 1},{F}{c}${f0}:{c}${f1})-$N${h0 + i}", MONEY)
ws.freeze_panes = "B4"

# ---------- Portfolio flows ----------
ws = sheet("Portfolio flows", "Portfolio cash flows (working sheet)",
           "One block per bond. Columns J onwards value each payment under one scenario. Nothing to edit here.",
           (8, 10, 13, 17, 12, 14, 17, 17, 17, *(17 for _ in scenarios)))
header(ws, 4, ("Bond", "Payment", "Date", "Cash flow", "Time (years)", "Zero rate", "Present value", "t x PV", "t x t x PV", *(None for _ in scenarios)))
ws.row_dimensions[4].height = 30
Q = "Portfolio!"
for j in range(len(scenarios)):
    ws.cell(4, 10 + j).value = f"={Q}A{s0 + j}"
for i in range(len(holdings)):
    b = h0 + i
    for k in range(1, MAX_PAYMENTS + 1):
        r = f0 + i * MAX_PAYMENTS + k - 1
        put(ws, f"A{r}", i + 1, INT)
        put(ws, f"B{r}", f'=IF({k}<={Q}$K${b},{k},"")', INT)
        months = f"({Q}$K${b}-B{r})*12/{Q}$E${b}"
        put(ws, f"C{r}", f'=IF(B{r}="","",{back_from(f"{Q}$D${b}", months)})', DATE)
        put(ws, f"D{r}", f'=IF(B{r}="","",{Q}$B${b}*({Q}$C${b}/{Q}$E${b}+IF(B{r}={Q}$K${b},1,0)))', MONEY)
        put(ws, f"E{r}", f'=IF(B{r}="","",(C{r}-{Q}$B$4)/365)', NUM)
        put(ws, f"F{r}", f'=IF(B{r}="","",{zero_at(f"E{r}")})', RATE)
        put(ws, f"G{r}", f'=IF(B{r}="","",D{r}*EXP(-(F{r}+{Q}$H${b})*E{r}))', MONEY)
        put(ws, f"H{r}", f'=IF(B{r}="","",E{r}*G{r})', MONEY)
        put(ws, f"I{r}", f'=IF(B{r}="","",E{r}*H{r})', MONEY)
        for j in range(len(scenarios)):
            s = s0 + j
            # Node shifts are linear in time, so the interpolated shift is too; flat before the first node.
            shift = (f"({Q}$B${s}+({Q}$C${s}-{Q}$B${s})*MAX(0,$E{r}-INDEX(CurveT,1))/(INDEX(CurveT,{N})-INDEX(CurveT,1))"
                     f"+{Q}$D${s})/10000")
            put(ws, f"{col(10 + j)}{r}", f'=IF($B{r}="","",$G{r}*EXP(-{shift}*$E{r}))', MONEY)
ws.freeze_panes = "D5"

# ---------- Summary ----------
ws = sheet("Summary", "Bond check: Excel against Python",
           "Independent recalculation of the fixed_income package on its synthetic sample data.", (46, 22, 22, 16, 14, 12))
S, Z, R = "Settlement!", "'Zero curve'!", "Risk!"
r = 11
section(ws, f"A{r}", "Excel formulas against Python")
header(ws, r + 1, ("Result", "Excel", "Python", "Difference", "Tolerance", "Status"))
checks = [("Price (THB)", f"{P}B11", bond.price(ytm), MONEY, 1e-4), ("Yield from price", f"{P}B14", ytm, RATE, 1e-9),
          ("Accrued interest (THB)", f"{S}B17", dated.accrued_interest(SETTLE), MONEY, 1e-4),
          ("Dirty price (THB)", f"{S}B16", dated.dirty_price(SETTLE, ytm), MONEY, 1e-4),
          ("Clean price (THB)", f"{S}B18", dated.clean_price(SETTLE, ytm), MONEY, 1e-4),
          ("Forward rate, 5y to 7y", f"{Z}F{n0 + 5}", curve.forward(5, 7), RATE, 1e-9),
          ("Discount factor, 8.5y", f"{Z}C{g0 + 16}", curve.df(8.5), "0.00000000", 1e-9),
          ("Modified duration", f"{R}B6", y_risk.duration, NUM, 1e-8), ("DV01 (THB)", f"{R}B7", y_risk.dv01, MONEY, 1e-4),
          ("Convexity", f"{R}B8", y_risk.convexity, NUM, 1e-7),
          ("Price change, yield +200 bp (THB)", f"{R}B23", bond.price(ytm + 0.02) - y_risk.price, MONEY, 1e-3),
          ("Portfolio market value (THB)", f"{Q}M{tot}", sum(h.holding.price for h in risks), MONEY, 1e-3),
          ("Portfolio effective duration", f"{Q}P{tot}", total.duration, NUM, 1e-7),
          ("Portfolio convexity", f"{Q}Q{tot}", total.convexity, NUM, 1e-6),
          ("Portfolio DV01 (THB)", f"{Q}R{tot}", total.dv01, MONEY, 1e-2)]
checks += [(f"Scenario: {s.name} (THB)", f"{Q}E{s0 + j}", sum(scenario_pnl(h, curve, s) for h in risks), MONEY, 0.05)
           for j, s in enumerate(scenarios)]


def status_row(r, label, excel, other, fmt, tolerance, kind):
    put(ws, f"A{r}", label)
    put(ws, f"B{r}", f"={excel}", fmt)
    put(ws, f"C{r}", other, fmt, kind).alignment = Alignment(horizontal="right")
    put(ws, f"D{r}", f'=IF(ISNUMBER(C{r}),B{r}-C{r},"n/a")', "0.0E+00").alignment = Alignment(horizontal="right")
    put(ws, f"E{r}", tolerance, "0.0E+00")
    put(ws, f"F{r}", f'=IF(ISERROR(D{r}),"Error",IF(D{r}="n/a","n/a",IF(ABS(D{r})<=E{r},"Match","Differs")))').alignment = Alignment(horizontal="right")


a0 = r + 2
for i, (label, ref, value, fmt, tol) in enumerate(checks):
    status_row(a0 + i, label, ref, value, fmt, tol, "python")
a1 = a0 + len(checks) - 1
b0 = a1 + 4
section(ws, f"A{b0 - 2}", "Sheet formulas against Excel's own bond functions")
header(ws, b0 - 1, ("Result", "Sheet formula", "Excel function", "Difference", "Tolerance", "Status"))
own = [("Price, PV", f"{P}B11", f"={P}B13", MONEY, 1e-4), ("Dirty price per 100, PRICE", f"100*{S}B16/{S}B4", f"={S}B23", NUM, 1e-8),
       ("Yield, YIELD", f"{S}B10", f"={S}B24", RATE, 1e-8), ("Macaulay duration, DURATION", f"{R}B5", f"={R}B11", NUM, 1e-8),
       ("Modified duration, MDURATION", f"{R}B6", f"={R}B12", NUM, 1e-8), ("Convexity, repricing with PV", f"{R}B8", f"={R}B13", NUM, 1e-3),
       ("Par bonds priced at 100 (count)", f'COUNTIF({Z}H{n0}:H{n1},"Yes")', f"=ROWS({Z}H{n0}:H{n1})", INT, 0),
       ("Portfolio bonds matching market value (count)", f'COUNTIF({Q}O{h0}:O{h1},"Yes")', f"=ROWS({Q}O{h0}:O{h1})", INT, 0)]
for i, (label, ref, f, fmt, tol) in enumerate(own):
    status_row(b0 + i, label, ref, f, fmt, tol, None)
b1 = b0 + len(own) - 1
put(ws, "A4", "Checks that match", bold=True)
put(ws, "B4", f'=COUNTIF(F{a0}:F{b1},"Match")&" of "&COUNTIF(F{a0}:F{b1},"Match")+COUNTIF(F{a0}:F{b1},"Differs")+COUNTIF(F{a0}:F{b1},"Error")',
    bold=True).alignment = Alignment(horizontal="right")
put(ws, "A5", "Input", kind="input")
put(ws, "B5", "Yellow cells on the other sheets are yours to change")
put(ws, "A6", "Python result", kind="python")
put(ws, "B6", "Blue without fill: fixed value from Python or the sample data")
put(ws, "A7", "Formula")
put(ws, "B7", "Black: calculated here. Green: uses another sheet")
put(ws, "A8", "After you change an input, the first table shows Differs. That is expected: its Python column stays at the sample values.")
put(ws, "A9", "Restore the sample: uv run --with openpyxl python validation/build_bond_check.py")
for text, color in (("Match", "C6EFCE"), ("Differs", "FFEB9C"), ("Error", "FFC7CE")):
    ws.conditional_formatting.add(f"F{a0}:F{b1}", CellIsRule(operator="equal", formula=[f'"{text}"'], fill=PatternFill("solid", bgColor=color)))
ws.freeze_panes = "A4"

for ws in wb:
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
wb.calculation.fullCalcOnLoad = True
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("bond_check.xlsx")
wb.save(out)
print(f"Wrote {out}")
