"""Week 5 main analysis (research questions СА1–СА4).

Reads only immutable inputs and rebuilds reports/week5/ on every run:
  data/snapshots/sheets_clean_2026-11-25.csv  researcher-verified Google Sheets snapshot (sha256 checked)
  data/clean/source_check.csv                 automated file evidence + researcher status per cell

Method (teacher's week-5 formula, months/12 — not the dashboard's ACT/365 engine):
  interest = amount * rate / 100 * months / 12;  tax = 10% of interest;  net = interest - tax
  final = amount + net;  yearly = (final / amount) ** (12 / months) - 1
  real = ((1 + yearly) / (1 + inflation / 100) - 1) * 100

Run from the project root:
  python src/week5_analysis.py              CSV tables + PNG figures (headless Edge/Chrome)
  python src/week5_analysis.py --no-figures CSV tables only
  python src/week5_analysis.py --check      run into two temp folders and compare every file byte by byte

Standard library only. Money uses Decimal (exact); display rounding is half-up to whole MNT.
Figures are drawn with the vendored Chart.js (vendor/chartjs-4.4.1) in a headless local browser.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "data" / "snapshots" / "sheets_clean_2026-11-25.csv"
SNAPSHOT_SHA256 = "d6e57fdc238349bbe8fdb4e3266acf9753a9f21344bd4d57f346d3607f1b8e1b"
SOURCE_CHECK = ROOT / "data" / "clean" / "source_check.csv"
CHARTJS = ROOT / "vendor" / "chartjs-4.4.1" / "chart.umd.js"
OUT = ROOT / "reports" / "week5"

AMOUNT = Decimal("10000000")
TERMS = (3, 6, 12, 24)
TAX = Decimal("0.10")
# Official inflation: national CPI, annual change, 2026-10 = 13.4% (NSO, published on
# https://www.mongolbank.mn/mn/inflation; checked 2026-11-28; 2026-09 = 12.9%).
OFFICIAL_INFLATION = Decimal("13.4")
OFFICIAL_LABEL = "Албан ёсны 13.4% (ҮСХ, 2026-10)"
SCENARIOS = [(Decimal("5"), "Сценари 5%"), (Decimal("10"), "Сценари 10%"),
             (Decimal("15"), "Сценари 15%"), (OFFICIAL_INFLATION, OFFICIAL_LABEL)]

# Comparable simple-interest products only. Reasons follow the approved decisions D9, D15, D18.
EXCLUDED_BANKS = {
    "xac": "Нийлмэл хүүтэй бүтээгдэхүүн — энгийн хүүтэй хольж харьцуулахгүй (D15-5)",
    "chinggis": "Тусгай бүлэгт зориулсан бүтээгдэхүүн — ерөнхий харьцуулалтаас хассан (D9)",
}
EXCLUDED_CELLS = {
    ("bogd", 12): "Дүнгийн шатлалтай хүү (2 сая хүртэл 13%, түүнээс дээш 13.5%); 10 саяд хамаарах хүү тодорхойгүй (D18)",
    ("transbank", 12): "Хүүг улирал бүр олгоно — одоогийн аргачлал улирлын олголтыг дэмжихгүй (D18)",
    ("transbank", 24): "Хүүг улирал бүр олгоно — одоогийн аргачлал улирлын олголтыг дэмжихгүй (D18)",
}
EMPTY_REASON = "Хүү зарлаагүй (Sheets-д хоосон) — 0% гэж тооцоогүй"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def money(x: Decimal) -> str:
    return str(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pct(x: float, nd: int = 4) -> str:
    v = round(x, nd)
    return f"{0.0 if v == 0 else v:.{nd}f}"


def fmt_mnt(x: Decimal) -> str:
    return f"{int(x.quantize(Decimal('1'), rounding=ROUND_HALF_UP)):,}".replace(",", " ")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def calc(rate: Decimal, months: int) -> dict:
    interest = AMOUNT * rate / Decimal(100) * Decimal(months) / Decimal(12)
    tax = interest * TAX
    net = interest - tax
    final = AMOUNT + net
    yearly = (float(final) / float(AMOUNT)) ** (12 / months) - 1
    return {"interest": interest, "tax": tax, "net": net, "final": final, "yearly": yearly}


def real(yearly: float, inflation: Decimal) -> float:
    return ((1 + yearly) / (1 + float(inflation) / 100) - 1) * 100


def sign_class(v: float) -> str:
    r = round(v, 2)  # «тэг» = 0.00% when rounded to two decimals
    return "positive" if r > 0 else "negative" if r < 0 else "zero"


def competition_rank(values: list[Decimal]) -> list[int]:
    return [1 + sum(1 for o in values if o > v) for v in values]


def analyse() -> dict:
    if sha256(SNAPSHOT) != SNAPSHOT_SHA256:
        raise SystemExit(f"Snapshot sha256 mismatch: {SNAPSHOT} — the verified snapshot was changed.")
    banks = read_csv(SNAPSHOT)
    evidence = {(r["bank_id"], int(r["term"][1:])): r for r in read_csv(SOURCE_CHECK)}

    cells = []
    for b in banks:
        for m in TERMS:
            raw = (b[f"m{m}"] or "").strip()
            ev = evidence.get((b["bank_id"], m), {})
            cell = {"bank_id": b["bank_id"], "bank": b["bank"], "channel": b["channel"], "months": m,
                    "rate": Decimal(raw) if raw else None, "checked": b["checked"],
                    "researcher_status": ev.get("researcher_status", ""),
                    "auto_evidence": ev.get("result", "")}
            if not raw:
                cell["reason"] = EMPTY_REASON
            elif b["bank_id"] in EXCLUDED_BANKS:
                cell["reason"] = EXCLUDED_BANKS[b["bank_id"]]
            elif (b["bank_id"], m) in EXCLUDED_CELLS:
                cell["reason"] = EXCLUDED_CELLS[(b["bank_id"], m)]
            else:
                cell["reason"] = ""
                cell.update(calc(cell["rate"], m))
            cells.append(cell)

    by_term = {}
    for m in TERMS:
        inc = [c for c in cells if c["months"] == m and not c["reason"]]
        ranks = competition_rank([c["net"] for c in inc])
        for c, r in zip(inc, ranks):
            c["rank"] = r
        inc.sort(key=lambda c: (c["rank"], c["bank"]))
        by_term[m] = inc
    return {"banks": banks, "cells": cells, "by_term": by_term}


def names_at(cells: list[dict], value: Decimal) -> str:
    return "; ".join(c["bank"] for c in cells if c["net"] == value)


def write_tables(res: dict, out: Path) -> dict:
    cells, by_term = res["cells"], res["by_term"]
    official = OFFICIAL_INFLATION

    # 1. research_results.csv — every bank x term (48 cells), included or with the exclusion reason
    rows = []
    for c in sorted(cells, key=lambda c: (c["months"], c.get("rank", 99), c["bank"])):
        inc = not c["reason"]
        rows.append([c["months"], c["bank_id"], c["bank"], c["channel"],
                     "" if c["rate"] is None else str(c["rate"]),
                     money(c["interest"]) if inc else "", money(c["tax"]) if inc else "",
                     money(c["net"]) if inc else "", money(c["final"]) if inc else "",
                     c.get("rank", ""), pct(c["yearly"] * 100) if inc else "",
                     pct(real(c["yearly"], official)) if inc else "",
                     "тийм" if inc else "үгүй", c["reason"], c["checked"],
                     c["researcher_status"], c["auto_evidence"]])
    write_csv(out / "research_results.csv",
              ["Хугацаа (сар)", "bank_id", "Банк", "Суваг", "Жилийн хүү (%)", "Нийт хүүгийн орлого (₮)",
               "Татвар 10% (₮)", "Цэвэр орлого (₮)", "Эцсийн дүн (₮)", "Эрэмбэ",
               "Татварын дараах жилчилсэн өгөөж (%)", "Жилчилсэн бодит өгөөж, инфляц 13.4% (%)",
               "Шинжилгээнд орсон", "Хассан шалтгаан", "Судлаач нягталсан огноо",
               "Судлаачийн баталгаажуулалт", "Автомат файл-нотолгоо"], rows)

    # 2. term_comparison.csv — summary per term, then each bank's net income across terms
    summary = {}
    rows = []
    for m in TERMS:
        inc = by_term[m]
        nets = [c["net"] for c in inc]
        mx, mn = max(nets), min(nets)
        mean = sum(nets) / len(nets)
        summary[m] = {"n": len(inc), "max": mx, "min": mn, "mean": mean,
                      "max_banks": names_at(inc, mx), "min_banks": names_at(inc, mn),
                      "members": [c["bank_id"] for c in inc]}
        rows.append(["Нэгтгэл", m, len(inc), money(mx), summary[m]["max_banks"], money(mn),
                     summary[m]["min_banks"], money(mean), "; ".join(c["bank"] for c in inc), "", ""])
    for b in res["banks"]:
        for m in TERMS:
            c = next(x for x in cells if x["bank_id"] == b["bank_id"] and x["months"] == m)
            inc = not c["reason"]
            rows.append(["Банк", m, "", "", "", "", "", "", b["bank"],
                         money(c["net"]) if inc else "", c["reason"]])
    write_csv(out / "term_comparison.csv",
              ["Төрөл", "Хугацаа (сар)", "Хамрагдсан банкны тоо", "Хамгийн өндөр цэвэр орлого (₮)",
               "Хамгийн өндөр банк", "Хамгийн бага цэвэр орлого (₮)", "Хамгийн бага банк",
               "Дундаж цэвэр орлого (₮)", "Банк(ууд)", "Банкны цэвэр орлого (₮)", "Хассан шалтгаан"], rows)

    # 3. min_max_comparison.csv
    rows = []
    for m in TERMS:
        s = summary[m]
        diff = s["max"] - s["min"]
        diff_pct = "тодорхойгүй (MIN = 0)" if s["min"] == 0 else pct(float(diff / s["min"] * 100), 2)
        s["diff"], s["diff_pct"] = diff, diff_pct
        rows.append([f"{m} сар", s["n"], s["max_banks"], money(s["max"]), s["min_banks"], money(s["min"]),
                     money(diff), diff_pct])
    write_csv(out / "min_max_comparison.csv",
              ["Хугацаа", "Хамрагдсан банкны тоо", "Хамгийн өндөр орлоготой банк", "Цэвэр орлого (₮)",
               "Хамгийн бага орлоготой банк", "Цэвэр орлого (₮)", "Зөрүү (₮)", "Зөрүү (%)"], rows)

    # 4. inflation_analysis.csv — scenario analysis (assumed inflation rates) + the official value
    rows = []
    infl = {}
    for value, label in SCENARIOS:
        for m in TERMS:
            inc = by_term[m]
            reals = [(real(c["yearly"], value), c["bank"]) for c in inc]
            counts = {k: sum(1 for v, _ in reals if sign_class(v) == k) for k in ("positive", "zero", "negative")}
            hi = max(v for v, _ in reals)
            lo = min(v for v, _ in reals)
            hi_b = "; ".join(b for v, b in reals if v == hi)
            lo_b = "; ".join(b for v, b in reals if v == lo)
            excluded = len(res["banks"]) - len(inc)
            infl[(label, m)] = {**counts, "hi": hi, "lo": lo, "hi_b": hi_b, "lo_b": lo_b, "n": len(inc), "excluded": excluded}
            rows.append([label, str(value), "албан утга" if value == OFFICIAL_INFLATION else "таамагласан сценари",
                         m, len(inc), counts["positive"], counts["zero"], counts["negative"], excluded,
                         pct(hi), hi_b, pct(lo), lo_b])
    write_csv(out / "inflation_analysis.csv",
              ["Хувилбар", "Инфляц (%)", "Төрөл", "Хугацаа (сар)", "Хамрагдсан банкны тоо",
               "Эерэг бодит өгөөжтэй", "Тэг бодит өгөөжтэй (±0.005 п.п.)", "Сөрөг бодит өгөөжтэй",
               "Тооцоонд хамрагдаагүй", "Хамгийн өндөр бодит өгөөж (%)", "Банк",
               "Хамгийн бага бодит өгөөж (%)", "Банк"], rows)
    return {"summary": summary, "infl": infl}


# ---------------------------------------------------------------- figures (vendored Chart.js)

PAGE = """<!doctype html><html lang="mn"><head><meta charset="utf-8"><style>
html,body{margin:0;background:#fff;font-family:"Segoe UI",Arial,sans-serif}
#wrap{width:__W__px;height:__H__px;padding:18px 24px 12px;box-sizing:border-box;display:flex;flex-direction:column}
h1{font-size:19px;margin:0 0 2px;color:#0f172a}p.sub{margin:0 0 8px;font-size:13px;color:#475569}
#box{flex:1;position:relative}p.src{margin:6px 0 0;font-size:11.5px;color:#64748b}
</style><script>__CHARTJS__</script></head><body><div id="wrap"><h1>__TITLE__</h1><p class="sub">__SUB__</p>
<div id="box"><canvas id="c"></canvas></div><p class="src">__SRC__</p></div><script>
Chart.defaults.animation=false;Chart.defaults.font.family='"Segoe UI",Arial,sans-serif';Chart.defaults.font.size=13;
Chart.defaults.color='#334155';Chart.defaults.maintainAspectRatio=false;
const SPEC=__SPEC__;
const fmtMNT=v=>Math.round(v).toLocaleString('en-US').replace(/,/g,' ')+' ₮';
const compact=v=>v===0?'0':Math.abs(v)>=1e6?(+(v/1e6).toFixed(2))+' сая':(+(v/1e3).toFixed(1))+' мян';
const labels={id:'labels',afterDatasetsDraw(ch){if(!SPEC.valueLabels)return;const ctx=ch.ctx;ctx.save();ctx.font='600 12.5px "Segoe UI",Arial';
ctx.textBaseline='middle';ch.getDatasetMeta(0).data.forEach((b,i)=>{const v=ch.data.datasets[0].data[i];const t=SPEC.kind==='pct'?(v>0?'+':'')+v.toFixed(2)+'%':fmtMNT(v);
const neg=v<0;ctx.fillStyle='#0f172a';ctx.textAlign=neg?'right':'left';ctx.fillText(t,b.x+(neg?-6:6),b.y);});ctx.restore();}};
const ax=SPEC.type==='line'?SPEC.options.scales.y:SPEC.options.scales.x;
if(SPEC.kind==='mnt'){ax.ticks.callback=v=>compact(v);}
else{ax.ticks.callback=v=>(v>0?'+':'')+v+'%';ax.grid={color:c=>c.tick.value===0?'#0f172a':'#e2e8f0',lineWidth:c=>c.tick.value===0?2.5:1};}
new Chart(document.getElementById('c'),{type:SPEC.type,data:SPEC.data,plugins:[labels],options:SPEC.options});
SPEC.post&&SPEC.post();
</script></body></html>"""


def find_browser() -> str | None:
    for p in [os.environ.get("WEEK5_BROWSER"),
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              shutil.which("msedge"), shutil.which("chromium"), shutil.which("google-chrome")]:
        if p and Path(p).exists():
            return p
    return None


def render(browser: str, html: str, png: Path, w: int, h: int) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "fig.html"
        page.write_text(html, encoding="utf-8")
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        "--no-default-browser-check", f"--user-data-dir={Path(tmp) / 'profile'}",
                        "--force-device-scale-factor=2", f"--window-size={w},{h}",
                        "--virtual-time-budget=3000", f"--screenshot={png}", page.as_uri()],
                       check=True, capture_output=True, timeout=120)
    if not png.exists():
        raise RuntimeError(f"browser did not write {png}")


def figure(browser: str, png: Path, title: str, sub: str, spec: dict, w=1100, h=620) -> None:
    src = ("Эх сурвалж: Google Sheets clean snapshot 2026-11-25 (судлаач 2026-11-24…25-нд нягталсан); "
           "тооцоо: src/week5_analysis.py, багшийн months/12 томьёо, 10 000 000 ₮, 10% татвар.")
    html = (PAGE.replace("__W__", str(w)).replace("__H__", str(h)).replace("__TITLE__", title)
            .replace("__SUB__", sub).replace("__SRC__", src).replace("__SPEC__", json.dumps(spec, ensure_ascii=False))
            .replace("__CHARTJS__", CHARTJS.read_text(encoding="utf-8")))
    render(browser, html, png, w, h)


def nice_step(x: float) -> float:
    p = 10 ** __import__("math").floor(__import__("math").log10(x))
    f = x / p
    return (1 if f <= 1 else 2 if f <= 2 else 2.5 if f <= 2.5 else 5 if f <= 5 else 10) * p


def axis(lo: float, hi: float, ticks: int = 6, room: float = 1.2) -> tuple[float, float, float]:
    """Round axis limits from the data: 0 is always included; `room` leaves space for value labels."""
    import math
    lo, hi = min(0.0, lo * room), max(0.0, hi * room)
    step = nice_step((hi - lo) / ticks)
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def write_figures(res: dict, stats: dict, out: Path, browser: str) -> None:
    figs = out / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    inc12 = res["by_term"][12]
    lo1, hi1, st1 = axis(0, max(float(c["net"]) for c in inc12), ticks=8)

    # Зураг 1 — СА1
    spec = {"type": "bar", "kind": "mnt", "valueLabels": True,
            "data": {"labels": [c["bank"] for c in inc12],
                     "datasets": [{"data": [float(c["net"]) for c in inc12], "backgroundColor": "#0d9488", "barThickness": 26}]},
            "options": {"indexAxis": "y", "plugins": {"legend": {"display": False}},
                        "scales": {"x": {"beginAtZero": True, "min": 0, "max": hi1, "ticks": {"stepSize": st1},
                                         "title": {"display": True, "text": "Цэвэр орлого (₮)", "font": {"weight": "600"}}},
                                   "y": {"grid": {"display": False}}}}}
    figure(browser, figs / "SA1_net_income.png",
           "Зураг 1. 12 сарын хадгаламжийн татварын дараах цэвэр орлого, банкаар",
           f"10 000 000 ₮, 12 сар, 10% татвар · шаардлага хангасан {len(inc12)} банк, цэвэр орлогоор буурах дараалал",
           spec)

    # Зураг 2 — СА2
    s = stats["summary"]
    _, hi2, st2 = axis(0, max(float(s[m]["max"]) for m in TERMS), ticks=6, room=1.05)
    lab =[f"{m} сар (n={s[m]['n']})" for m in TERMS]
    spec = {"type": "line", "kind": "mnt", "valueLabels": False,
            "data": {"labels": lab, "datasets": [
                {"label": "Хамгийн өндөр", "data": [float(s[m]["max"]) for m in TERMS], "borderColor": "#059669", "backgroundColor": "#059669", "borderWidth": 3, "pointRadius": 5},
                {"label": "Дундаж", "data": [float(s[m]["mean"]) for m in TERMS], "borderColor": "#2563eb", "backgroundColor": "#2563eb", "borderWidth": 3, "pointRadius": 5},
                {"label": "Хамгийн бага", "data": [float(s[m]["min"]) for m in TERMS], "borderColor": "#dc2626", "backgroundColor": "#dc2626", "borderWidth": 3, "pointRadius": 5}]},
            "options": {"plugins": {"legend": {"position": "top"}},
                        "scales": {"y": {"beginAtZero": True, "min": 0, "max": hi2, "ticks": {"stepSize": st2},
                                         "title": {"display": True, "text": "Цэвэр орлого (₮)", "font": {"weight": "600"}}},
                                   "x": {"title": {"display": True, "text": "Хадгаламжийн хугацаа (n = хамрагдсан банкны тоо)", "font": {"weight": "600"}}}}}}
    figure(browser, figs / "SA2_term_comparison.png",
           "Зураг 2. Хадгаламжийн хугацаа ба цэвэр орлого (хамгийн өндөр, дундаж, хамгийн бага)",
           "10 000 000 ₮, 10% татвар · хугацаа бүрд хамрагдсан банкны бүрэлдэхүүн өөр (n)", spec)

    # Зураг 3 — СА4
    reals = [real(c["yearly"], OFFICIAL_INFLATION) for c in inc12]
    order = sorted(range(len(inc12)), key=lambda i: -reals[i])
    lo3, hi3, st3 = axis(min(reals), max(reals), ticks=6, room=1.35)
    spec = {"type": "bar", "kind": "pct", "valueLabels": True,
            "data": {"labels": [inc12[i]["bank"] for i in order],
                     "datasets": [{"data": [round(reals[i], 4) for i in order],
                                   "backgroundColor": ["#16a34a" if reals[i] > 0 else "#dc2626" for i in order], "barThickness": 26}]},
            "options": {"indexAxis": "y", "plugins": {"legend": {"display": False}},
                        "scales": {"x": {"min": lo3, "max": max(hi3, st3), "ticks": {"stepSize": st3},
                                         "title": {"display": True, "text": "Жилчилсэн бодит өгөөж (%)", "font": {"weight": "600"}},
                                         "grid": {"lineWidth": 1}},
                                   "y": {"grid": {"display": False}}}}}
    figure(browser, figs / "SA4_real_return.png",
           "Зураг 3. 12 сарын хадгаламжийн жилчилсэн бодит өгөөж (инфляц 13.4%)",
           "Фишерийн томьёо, ҮСХ-ны 2026-10 сарын жилийн инфляц 13.4% · ногоон = эерэг, улаан = сөрөг, хар шугам = 0",
           spec)


def build(out: Path, figures: bool = True) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    res = analyse()
    stats = write_tables(res, out)
    browser = find_browser() if figures else None
    if figures:
        if not browser:
            print("WARNING: no Edge/Chrome found — figures not drawn (set WEEK5_BROWSER).")
        else:
            write_figures(res, stats, out, browser)
    return {"res": res, "stats": stats, "browser": browser}


def digest(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): sha256(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def main(argv: list[str]) -> int:
    if "--check" in argv:
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            build(Path(a), figures="--no-figures" not in argv)
            build(Path(b), figures="--no-figures" not in argv)
            da, db = digest(Path(a)), digest(Path(b))
            ok = da == db
            for name in sorted(set(da) | set(db)):
                print(f"{'SAME' if da.get(name) == db.get(name) else 'DIFF'}  {name}  {da.get(name, '-')[:16]}")
            print("CHECK", "OK — two runs byte-identical" if ok else "DIFFERENT")
            return 0 if ok else 1
    r = build(OUT, figures="--no-figures" not in argv)
    s = r["stats"]["summary"]
    print(f"snapshot {SNAPSHOT.name} sha256 {SNAPSHOT_SHA256[:16]}… OK; browser: {r['browser']}")
    for m in TERMS:
        x = s[m]
        print(f"{m:>2} сар n={x['n']:>2} max {fmt_mnt(x['max'])} ({x['max_banks']}) min {fmt_mnt(x['min'])} "
              f"({x['min_banks']}) mean {fmt_mnt(x['mean'])} diff {fmt_mnt(x['diff'])} ({x['diff_pct']}%)")
    for (label, m), v in r["stats"]["infl"].items():
        print(f"{label:<32} {m:>2} сар +{v['positive']} 0:{v['zero']} -{v['negative']} excl {v['excluded']} "
              f"hi {v['hi']:.4f} ({v['hi_b']}) lo {v['lo']:.4f} ({v['lo_b']})")
    for name, h in digest(OUT).items():
        print(f"{h[:16]}  {name}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
