"""Bilingual daily plan as PDF. The page is printed from HTML by Edge or Chrome, so Urdu letters join correctly."""
import os, shutil, subprocess, tempfile, pathlib, html, datetime as dt, numpy as np, planner as P

ROOT = pathlib.Path(__file__).resolve().parent.parent; HRS = ["08:00–11:00", "11:00–14:00", "14:00–17:00", "17:00–20:00"]
UM = "جنوری فروری مارچ اپریل مئی جون جولائی اگست ستمبر اکتوبر نومبر دسمبر".split(); esc = html.escape
n_ = lambda v: f"{int(v):,}"; ltr = lambda s: f'<bdi dir="ltr">{s}</bdi>'


def browser():
    c = [os.environ.get("PDF_BROWSER"), *(shutil.which(x) for x in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"))]
    for b in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        for t in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"): c.append(os.path.join(os.environ.get(b, ""), t))
    c.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    return next((x for x in c if x and os.path.isfile(x)), None)


def _map(geo, X, k0):
    cx = np.cos(np.radians(31)); pt = lambda p: (p[0] * cx, -p[1]); R = {f["id"]: [pt(p) for p in f["geometry"]["coordinates"][0]] for f in geo["features"]}; A = np.array([p for r in R.values() for p in r]); lo, s = A.min(0), 420 / np.ptp(A, 0)[0]; h = np.ptp(A, 0)[1] * s; o = ""; lab = ""
    for i, n in enumerate(P.SHOW):
        r = [((x - lo[0]) * s, (y - lo[1]) * s) for x, y in R[n]]; v = min(1, max(0, (np.log10(max(k0[i].mean(), 1)) - .9) / 2.7)); c = [round(a + (b - a) * v) for a, b in zip((234, 240, 238), (52, 78, 82))]
        o += f'<path d="M{"L".join(f"{x:.1f},{y:.1f}" for x, y in r)}Z" fill="rgb({c[0]},{c[1]},{c[2]})" stroke="#fff"/>'; a = np.array(r); q = np.roll(a, -1, 0); z = a[:, 0] * q[:, 1] - q[:, 0] * a[:, 1]; m = ((a + q) * z[:, None]).sum(0) / (3 * z.sum()); t = int(X[i].sum())
        if t: w = 13 + 6.4 * len(n_(t)); lab += f'<rect x="{m[0]-w/2:.1f}" y="{m[1]-9:.1f}" width="{w:.1f}" height="17" rx="8.5" fill="#f3b21b"/><text x="{m[0]:.1f}" y="{m[1]+3.8:.1f}" text-anchor="middle" font-size="10.5" font-weight="700">{n_(t)}</text>'
    x, y = (np.array(pt((74.34, 31.55))) - lo) * s; return f'<svg viewBox="-4 -4 428 {h+8:.0f}">{o}{lab}<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#fff" stroke="#15201f" stroke-width="2.4"/><text x="{x+8:.1f}" y="{y-7:.1f}" font-size="11" font-weight="700" stroke="#fff" stroke-width="3" paint-order="stroke">Lahore</text></svg>'


def page(plan, geo, ur, practice=False):
    """plan: row of the plans table with `body` parsed, plus its decision."""
    b = plan["body"]; X, M, k0 = np.array(b["burn"]), np.array(b["machine"]), np.array(b["k0"]); W = np.array(b["waiting"]); d = dt.date.fromisoformat(plan["day"]); st = "approved" if plan["approved"] == 1 else "rejected" if plan["approved"] == 0 else "proposal"
    en = d.strftime("%A, ") + f"{d.day} " + d.strftime("%B %Y"); du = f"{ltr(d.day)} {UM[d.month-1]} {ltr(d.year)}"
    S = dict(approved=("Approved", "منظور شدہ"), rejected=("Rejected", "مسترد"), proposal=("Proposal, not approved", "تجویز، ابھی منظور نہیں ہوئی"))[st]
    who = f"{'Approved' if st == 'approved' else 'Rejected'} by {esc(plan['officer'])} on {plan['decided'][:16]}" if plan["approved"] is not None else "No officer has approved this plan. It must not be used."
    whu = (f"فیصلہ: {ltr(esc(plan['officer']))}، {ltr(plan['decided'][:16])}") if plan["approved"] is not None else "کسی افسر نے اس منصوبے کی منظوری نہیں دی۔ اسے استعمال نہ کیا جائے۔"
    o = [i for i in np.argsort(-(X.sum(1) * 1000 + M)) if X[i].sum() or M[i] or W[i]]; act = [i for i in o if X[i].sum() or M[i]]; wait = [i for i in o if i not in act]
    rows = "".join(f'<tr><td>{esc(P.SHOW[i])}</td><td class="n">{n_(W[i])}</td>'+"".join(f'<td class="n{" on" if v else ""}">{n_(v) if v else "–"}</td>' for v in X[i])+f'<td class="n">{n_(M[i]) if M[i] else "–"}</td><td class="n b">{n_(X[i].sum())}</td><td class="u">{ur[P.SHOW[i]]}</td></tr>' for i in act)
    tot = f'<tr class="tot"><td>Total</td><td class="n">{n_(sum(W))}</td>'+"".join(f'<td class="n">{n_(v)}</td>' for v in X.sum(0))+f'<td class="n">{n_(M.sum())}</td><td class="n">{n_(X.sum())}</td><td class="u">کل</td></tr>'
    L = ""
    for i in act:
        n, u = esc(P.SHOW[i]), ur[P.SHOW[i]]; e, w = [], []
        for s, v in enumerate(X[i]):
            if v: a, z = HRS[s].split("–"); e.append(f"Up to {n_(v)} fields may be burned, only between {a} and {z}."); w.append(f"زیادہ سے زیادہ {ltr(n_(v))} کھیتوں میں پرالی جلائی جا سکتی ہے، صرف {ltr(a)} سے {ltr(z)} بجے تک۔")
        if M[i]: e.append(f"Machines clear {n_(M[i])} fields without burning."); w.append(f"{ltr(n_(M[i]))} کھیت مشینوں سے، جلائے بغیر، صاف کیے جائیں گے۔")
        if X[i].sum(): e.append("Burning at any other time is not allowed."); w.append("کسی اور وقت جلانا منع ہے۔")
        else: e.append("No burning on this day."); w.append("اس دن پرالی جلانا منع ہے۔")
        L += f'<div class="line"><p><b>{n}.</b> {" ".join(e)}</p><p class="u"><b>{u}:</b> {" ".join(w)}</p></div>'
    if wait: L += f'<div class="line"><p><b>No burning on this day:</b> {", ".join(esc(P.SHOW[i]) for i in wait)}.</p><p class="u"><b>اس دن پرالی جلانا منع ہے:</b> {"، ".join(ur[P.SHOW[i]] for i in wait)}۔</p></div>'
    note = f'<div class="line"><p><b>Officer\'s note.</b> {esc(plan["note"])}</p><p class="u"><b>افسر کا نوٹ:</b> {ltr(esc(plan["note"]))}</p></div>' if plan.get("note") else ""
    src = dict(forecast=("Weather forecast and 2023–24 averages", "موسم کی پیش گوئی اور گزشتہ اوسط"), average=("No forecast was available. Averages and the midday rule were used.", "پیش گوئی دستیاب نہیں تھی، اس لیے اوسط اور دوپہر کا اصول استعمال ہوا۔"))[b["weather"]]
    sm, li = f"{b['smoke']:.0f}%", f"{100*b['budget']:.0f}%"
    facts = [("Fields allowed to burn", f'{n_(X.sum())} of {n_(sum(W))} waiting', "جلانے کی اجازت", f'{ltr(n_(sum(W)))} میں سے {ltr(n_(X.sum()))} کھیت'), ("Cleared by machine", f"{n_(M.sum())} fields", "مشینوں سے صفائی", f"{ltr(n_(M.sum()))} کھیت"),
             ("Smoke, of an average ban day", f"{sm} (limit {li})", "پابندی کے عام دن کے مقابلے میں دھواں", f"{ltr(sm)} (حد {ltr(li)})"), ("Based on", src[0], "بنیاد", src[1])]
    F = "".join(f'<tr><td>{a}<b>{v}</b></td><td class="u">{c}<b>{w}</b></td></tr>' for a, v, c, w in facts); pr = '<p class="pr">PRACTICE PLAN, 2024 replay. Not for real use. <span class="u">مشق کے لیے، اصل استعمال کے لیے نہیں۔</span></p>' if practice else ""
    if b.get("sample"): pr = '<p class="pr">SAMPLE DATA: real 2024 satellite fires, simulated decisions. Not for real use. <span class="u">نمونے کا ڈیٹا، اصل استعمال کے لیے نہیں۔</span></p>'
    f = lambda x: (ROOT / "web/fonts" / x).as_uri()
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Burn plan {plan['day']}</title><style>
@font-face{{font-family:H;src:url({f('hanken.woff2')});font-weight:400 700}}@font-face{{font-family:N;src:url({f('nastaliq.woff2')})}}
@page{{size:A4;margin:13mm 13mm 15mm;@bottom-left{{content:"Burn plan {plan['day']}, version {plan['version']}. Prototype, not an official permit.";font:8pt H;color:#55615f}}@bottom-right{{content:counter(page) " / " counter(pages);font:8pt H;color:#55615f}}}}
*{{box-sizing:border-box;-webkit-print-color-adjust:exact}}body{{margin:0;font:9.6pt/1.42 H,sans-serif;color:#15201f}}p{{margin:0}}.u{{font-family:N,"Noto Nastaliq Urdu",serif;direction:rtl;text-align:right;line-height:2.05;font-size:9.6pt}}
bdi{{font-family:H,sans-serif;font-size:.92em}}
.top{{display:grid;grid-template-columns:1fr 1fr;gap:10mm;align-items:start;border-bottom:1.2pt solid #15201f;padding-bottom:4mm}}h1{{font-size:19pt;line-height:1.12;margin:0 0 1mm;letter-spacing:-.02em}}.top .u h1{{font-size:16pt;line-height:1.9;letter-spacing:0;font-family:N}}.top .u{{line-height:1.8}}
.st{{display:grid;grid-template-columns:1fr 1fr;gap:10mm;padding:2.4mm 4mm;margin:4mm 0;border-radius:2mm;align-items:center}}.approved{{background:#dff1e6}}.proposal{{background:#fdf0cc}}.rejected{{background:#f9dfdc}}.st b{{font-size:12pt}}.pr{{background:#15201f;color:#fff;padding:1.5mm 4mm;border-radius:2mm;margin-top:4mm}}.pr .u{{float:right;line-height:1.5}}
.sum{{display:grid;grid-template-columns:86mm 1fr;gap:8mm;align-items:center}}svg{{width:100%;max-height:98mm}}.facts{{width:100%;border-collapse:collapse}}.facts td{{border-bottom:.5pt solid #c9d1cf;padding:2mm 0;vertical-align:top;width:50%;color:#4c5856}}.facts b{{display:block;color:#15201f;font-size:11pt}}
h2{{font-size:12.5pt;margin:6mm 0 2mm;display:flex;justify-content:space-between;align-items:baseline;break-after:avoid}}h2 .u{{font-size:12pt;font-weight:400;line-height:1.7}}table.q{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}.q th{{text-align:right;font-weight:600;border-bottom:1pt solid #15201f;padding:1mm;font-size:8.4pt;vertical-align:bottom}}.q th:first-child{{text-align:left}}.q th .u{{display:block;font-weight:400;font-size:7.8pt;line-height:1.9}}.q td{{border-bottom:.5pt solid #d5dcda;padding:.5mm 1mm;height:6.9mm}}.q tr{{break-inside:avoid}}.n{{text-align:right;color:#4c5856}}.on{{color:#15201f;font-weight:700;background:#fdf0cc}}.b{{font-weight:700;color:#15201f}}.q td.u{{line-height:1.6;padding-left:4mm}}.tot td{{font-weight:700;border-top:1pt solid #15201f;border-bottom:0;color:#15201f}}
.line{{display:grid;grid-template-columns:1fr 1fr;gap:8mm;border-bottom:.5pt solid #d5dcda;padding:.7mm 0;font-size:9pt;break-inside:avoid;align-items:start}}.line .u{{line-height:1.85;font-size:9pt}}.foot{{margin-top:5mm;font-size:8.6pt;color:#4c5856;break-inside:avoid}}.foot .u{{font-size:8.6pt}}</style>
<div class="top"><div><h1>Crop residue burn plan</h1><p>{en}</p><p>22 districts of Punjab around Lahore</p><p>Plan {plan['day']}, version {plan['version']}</p></div><div class="u"><h1>پرالی جلانے کا منصوبہ</h1><p>{du}</p><p>لاہور کے گرد پنجاب کے {ltr(22)} اضلاع</p></div></div>{pr}
<div class="st {st}"><p><b>{S[0]}</b><br>{who}</p><p class="u"><b>{S[1]}</b><br>{whu}</p></div>
<div class="sum">{_map(geo, X, k0)}<table class="facts">{F}</table></div>
<h2>Fields by district and time <span class="u">ضلع اور وقت کے مطابق کھیت</span></h2>
<table class="q"><thead><tr><th>District</th><th>Waiting<span class="u">باقی</span></th>{"".join(f"<th>{h}</th>" for h in HRS)}<th>Machine<span class="u">مشین</span></th><th>May burn<span class="u">اجازت</span></th><th><span class="u">ضلع</span></th></tr></thead><tbody>{rows}{tot}</tbody></table>
<h2>Instructions for districts <span class="u">اضلاع کے لیے ہدایات</span></h2>{L}{note}
<div class="foot"><div class="line"><p>Research prototype, not an official permit. Smoke values are modelled, cover crop smoke only, and are not a health limit. The burning ban stays in force unless the Environmental Protection Agency decides otherwise.</p><p class="u">یہ ایک تحقیقی نمونہ ہے، سرکاری اجازت نامہ نہیں۔ دھوئیں کی مقدار ماڈل کا اندازہ ہے اور صحت کی حد نہیں۔ ادارہ تحفظ ماحول کے فیصلے تک پرالی جلانے پر پابندی برقرار ہے۔</p></div></div></html>"""


def pdf(html_text):
    b = browser()
    if not b: raise RuntimeError("Microsoft Edge or Google Chrome is needed to make the PDF.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        t = pathlib.Path(t); (t / "p.html").write_text(html_text, encoding="utf-8"); out = t / "p.pdf"
        subprocess.run([b, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", f"--user-data-dir={t/'u'}", "--no-pdf-header-footer", "--virtual-time-budget=4000", f"--print-to-pdf={out}", (t / "p.html").as_uri()], capture_output=True, timeout=60)
        if not out.exists() or out.stat().st_size < 2000: raise RuntimeError("The browser could not print the PDF.")
        return out.read_bytes()
