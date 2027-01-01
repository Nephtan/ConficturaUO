"""Render a local, read-only summary of the development review. No third-party assets."""
from html import escape


HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Living World • Milestone 4 review</title>
<style>
*{box-sizing:border-box}
:root{--green:#145448;--ink:#172d31;--mute:#476168;--light:#dce4df;--warn:#92461e}
body{background:#f7f8f4;color:var(--ink);font:16px/1.55 "Segoe UI",sans-serif;margin:auto;max-width:1120px;padding:1.8rem}
h1,h2{line-height:1.12;font-family:Georgia,serif;font-weight:400;letter-spacing:-.017em}h1{font-size:clamp(2rem,6vw,3.55rem);margin:.6rem 0}
h2{margin:2.1em 0 .5em;font-size:1.9rem}a{color:var(--green);text-underline-offset:.2em}
header{background:#123737;color:#f8faf2;border-radius:10px;padding:clamp(1.25rem,4vw,3rem)}
header a{color:#ffdfa1}header p{max-width:76ch;margin:1rem 0 .25rem}
nav{display:flex;gap:1.3em;flex-wrap:wrap;border-bottom:1px solid var(--light);padding:1em 0}nav a{font-weight:600}
small,summary span{color:var(--mute)}header small{color:#efe3bc;font-weight:650;letter-spacing:.12em}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(188px,1fr));gap:1rem;margin-block:1.5rem}
article{background:white;padding:1.15rem;border:1px solid var(--light);border-radius:8px}article strong{font-size:1.75rem;display:block;color:var(--green)}
article span{display:block;color:var(--mute);font-size:.94rem}
p{max-width:88ch}aside{background:#fbf0e1;border-left:4px solid #b06531;padding:1rem 1.3rem;margin:1em 0}aside strong{color:var(--warn)}
details{background:#fff;border:1px solid var(--light);padding:.7em 1em;margin:.4rem 0;border-radius:6px}
summary{cursor:pointer;overflow-wrap:anywhere}summary span{display:inline-block;min-width:7.4em;font-size:.86em;font-weight:600}
details p{margin:.6em 0}summary:focus-visible,a:focus-visible{outline:3px solid #bf791a;outline-offset:3px}
div{overflow:auto;border-radius:6px;margin:1.2rem 0}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap;background:white}
th,td{text-align:right;padding:.43em .8em;border-bottom:1px solid #e3e9e5}
th{background:#224843;color:white;font-weight:500}td:first-child,th:first-child{text-align:left}
tr:nth-child(even){background:#edf3ef}.bar{background:linear-gradient(90deg,#f5d7b7 var(--n),transparent var(--n));color:#582907}
code{word-break:break-all;font-size:.9em}footer{margin:3em 0;border-top:1px solid var(--light);padding-top:1em}
@media(max-width:660px){body{padding:1rem}nav{gap:.9rem}section{grid-template-columns:1fr 1fr;gap:.6rem}article strong{font-size:1.4rem}}
@media print{body{padding:0}details{break-inside:avoid}div{overflow:visible}table{font-size:.7rem}nav{display:none}}
</style></head><body>
<header><small>CONFICTURA &nbsp; / &nbsp; PRIVATE RELEASE REVIEW &nbsp; / &nbsp; M4</small>
<h1>Living World</h1>
<p>400 residents and 1,504 linked doubles. Three local test clients. The warm save target held. One scheduled ping was skipped during a save, and two clients repeatedly received movement refusals.</p>
<p><a href="Manifest.json">Release x64 · 54e43a64</a> &nbsp; · &nbsp; <a href="Evidence/final.json">Evidence index</a> &nbsp; · &nbsp; Local candidate only</p>
</header>
<nav><a href="#service">Service</a><a href="#towns">Districts</a><a href="#roles">Professions</a><a href="#stories">Stories</a>
<a href="#checks">Checks</a><a href="#additional">Additional scope</a><a href="#cases">Interactions</a></nav>
<section id="service">
<article>Save callback<strong>328 ms</strong><span>95th percentile of 30 warm saves</span></article>
<article>Player response<strong>17.71 ms</strong><span>95th percentile from scheduled input</span></article>
<article>Worst response<strong>479 ms</strong><span>All 20 delays of at least 150 ms overlapped saves</span></article>
<article>Requests answered<strong>2,266</strong><span>All sent requests in 220 seconds</span></article></section>
<aside><strong>Release remains open.</strong> Keep the provider off. External access, willing human participation and blind observations remain unresolved. The figures cover local test clients. Only one of the three moved successfully during the longer visit.</aside>
<p>The interval containing a save reached 343 ms at the 95th percentile. Finishing the background write took 1,237 ms from the start at that percentile.
The elapsed update indicator missed its 18.36 ms comparison limit at 33.50 ms. It includes time spent waiting. Earlier controls had a different build or population. <a href="Evidence/service.json">See the timing and comparison data</a>.</p>
<p>The continuing world reached G35. A separate copy reached G66 with matching cold files. That copy never replaced G35.
At night, three of 871 saved doubles and 70 of 633 added doubles received AI calls. Presence, movement and service are different measures.</p>"""


def grid(titles,rows):
    return "<div><table><thead><tr>"+"".join("<th>"+escape(t)+"</th>" for t in titles)+ \
           "</tr></thead><tbody>"+"".join(rows)+"</tbody></table></div>"


def reader(key, records, gaps, reports, cases, metrics):
    out = [HEAD]
    out.append('<h2 id="towns">Which residents got somewhere?</h2>'
               '<p>306 residents moved and 293 reached at least one destination. The 1,114 starts included 815 arrivals, '
               '164 failures and 135 unfinished trips. The table groups people by admission district. '
               'It cannot locate an obstacle or prove a purchase. Shading shows the percentage of starts with no route.</p>')
    rows = []
    for name,act in sorted(metrics["byAdmission"].items(),key=lambda row:-row[1]["noRoute"]):
        rate = 100*act["noRoute"]/act["starts"]
        cells = "".join(f"<td>{act[n]}</td>" for n in ("members","started","moved","reached","starts","arrivals","noRoute","open"))
        rows.append(f'<tr><td>{escape(name)}</td>{cells}<td class="bar" style="--n:{rate:.2f}%">{rate:.1f}%</td></tr>')
    out.append(grid(("Home district","People","Tried","Moved","Reached","Trips","Arrivals","No route","Open","Miss rate"),rows))
    out.append('<h2 id="roles">What changed hands?</h2><p>The continuing ledger through G35 shows 2,379 sales '
               'worth 18,820g from 83 sellers. Sales are gross. A quiet day, a purchase or an unsold listing can be a valid outcome. '
               'Movement columns come from the separate connected copy. <a href="Evidence/population.json">See all totals</a>.</p>')
    rows = []
    for job,bill in sorted(metrics["through35"].items()):
        cells = "".join(f"<td>{bill.get(k,0):,}</td>" for k in ("members","sellers","Sale","SaleGold","PurchaseGold","MealGold"))
        cells += "".join(f'<td>{metrics["byRole"][job][k]}</td>' for k in ("moved","reached"))
        rows.append(f"<tr><td>{escape(job)}</td>{cells}</tr>")
    out.append(grid(("Profession","People","Sellers","Sales","Sales g","Purchases g","Meals g","Moved","Reached"),rows))
    for group,title in (("stories","Six player stories"),("checks","Release checks"),("additional","Additional scope")):
        out.append(f'<h2 id="{group}">{title}</h2>')
        if group=="checks":
            out.append("<p>Observed records describe a bounded result. Each phase still needs an independent release verdict.</p>")
        for name,path in reports[group].items():
            r = records[name]
            out.append(f'<details><summary><span>{escape(r["state"])}</span>{escape(r["expected"])}</summary>'
                       f'<p>{escape(r["actual"])}</p><p><b>Scope</b> &nbsp; {escape(gaps[name]["scope"])}</p>'
                       f'<a href="{path}">{escape(name)}</a> &nbsp; <small>{escape(" · ".join(r["studies"]))}</small></details>')
    out.append('<h2 id="cases">Who took each action?</h2><p>27 ClassicUO cases and four directed server cases '
               'used the selected build. Nine earlier cases remain separate. A scripted patient response never counts as an independent human choice.</p>')
    for name,c in cases.items():
        label = c["method"] if c["sameBuild"] else "Earlier"
        out.append(f'<details><summary><span>{label}</span>{escape(c["expected"])}</summary>'
                   f'<p>{escape(c["actual"])}</p><p>{escape(c["role"])} · {c["method"]} · {c["study"]}</p>'
                   f'<a href="{reports["interactions"][name]}">Case details</a> &nbsp; <small>{escape(c["source"])}</small></details>')
    out.append('<footer><p><a href="Evidence/receipts.json">Source receipts</a> · '
               '<a href="Evidence/changed.json">Changed handlers</a> · <a href="Evidence/coverage.json">Evidence map</a> · '
               '<a href="Evidence/OPERATIONS.md">Local operations</a></p>'
               f'<small>Manifest SHA-256 &nbsp; <code>{key}</code></small></footer></body></html>')
    return ("\n".join(out)+"\n").encode("utf8")
