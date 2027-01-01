"""Standalone, local-only release reader. Every row has an offline evidence link."""
from html import escape
from html.parser import HTMLParser
import re


HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Confictura · Living World release review</title>
<style>
:root{--ink:#193033;--paper:#f8f8f3;--muted:#506366;--edge:#d2dcd4;--teal:#005c51;--copper:#89411d}
*{box-sizing:border-box}html{scroll-padding-top:1rem}
body{margin:auto;padding:clamp(.85rem,4vw,3.5rem);max-width:1180px;color:var(--ink);background:var(--paper);font:16px/1.55 "Segoe UI",Arial,sans-serif}
a{color:var(--teal);text-underline-offset:.2em}a:hover{color:var(--copper)}:focus-visible{outline:3px solid #c67935;outline-offset:3px}
h1,h2,h3{line-height:1.17;margin:.3em 0 .45em}h1,h2{font:normal clamp(1.8rem,4vw,2.6rem)/1.12 Georgia,serif;letter-spacing:-.02em}
h1{font-size:clamp(2.05rem,5vw,3.9rem)}h3{font-size:1.08rem}
p{margin:.45em 0 .8em;max-width:86ch}section{margin:2.5rem 0}
header{background:#113c3e;color:#fcfcf4;padding:clamp(1.2rem,4vw,3rem);border-top:6px solid #cc9e55}
header a,header .kicker{color:#f7dca0}header p{max-width:70ch}
.kicker{font-weight:700;font-size:.78rem;text-transform:uppercase;letter-spacing:.12em;color:var(--teal)}
nav,.links{display:flex;flex-wrap:wrap;gap:.7rem 1.4rem}nav{padding:1rem 0;border-bottom:1px solid var(--edge);font-weight:600}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1.6rem;margin:1rem 0}
.cols>article{border-top:2px solid var(--edge);padding-top:.65rem}
small,.muted,.meta{color:var(--muted);font-size:.93rem}.hold,.Open,.Partial{color:var(--copper)}
table{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}
td,th{padding:.65em .45em;border-bottom:1px solid var(--edge);vertical-align:top}
th{font-weight:600}td:nth-child(2){font-weight:600}tr th:first-child{padding-left:0}
.frame{overflow:auto}.accent{border-left:3px solid #c67935;padding-left:1rem;margin:1.3rem 0}
details{border-top:1px solid var(--edge);padding:.75em 0}
details[open]{background:#fff;padding:1.05em;border-left:3px solid var(--teal)}
summary{cursor:pointer;font-weight:600;overflow-wrap:anywhere}summary span{display:inline-block}
summary .tag{min-width:7.7em;font-size:.85em;font-weight:600;letter-spacing:.02em}
summary .number{min-width:4.2em;color:var(--muted);font-size:.9em}
summary:hover{color:var(--teal)}details p{margin:.7rem 0}
code,.mono{font: .87em/1.5 Consolas,monospace;overflow-wrap:anywhere}
.count{font-size:1rem;color:var(--muted);letter-spacing:0;font-family:"Segoe UI",Arial,sans-serif}
form,footer{border-top:1px solid var(--edge);padding:1.15rem 0}form{border-bottom:1px solid var(--edge);background:var(--paper)}
input,select,button{font:inherit;padding:.55rem .7rem;border:1px solid #8aa3a2;background:white;border-radius:4px;color:var(--ink);max-width:100%}
button{background:var(--teal);color:white;cursor:pointer;border-color:var(--teal)}label{display:grid;font-weight:600;gap:.25rem;min-width:0}
.controls{display:grid;grid-template-columns:1fr auto auto;gap:1rem;align-items:end}
output{display:block;font-size:.93rem;margin-top:.55rem}
@media(max-width:680px){.controls{grid-template-columns:1fr}summary .tag{display:block}body{font-size:15px}}
@media print{nav,form,button{display:none}body{padding:0;background:white}header{background:white;color:var(--ink);padding:0}
header a,header .kicker{color:var(--ink)}details,tr,article{break-inside:avoid}section{margin:1rem 0}}
</style></head><body id="top">
<header><div class="kicker">Confictura &nbsp; / &nbsp; Milestone 4 &nbsp; / &nbsp; Private x64 build</div>
<h1>Living World release review</h1>
<p><strong>Release on hold.</strong> The new party code ran in the continuing world and in focused visits. Independent review and owner decisions remain. Production is unchanged.</p>
<div class="links"><a href="Manifest.json">Package 02fa15b4</a><a href="Evidence/final.json">Evidence index</a><a href="Evidence/M4-STATUS.md">Checklist</a><a href="Evidence/OPERATIONS.md">Operations</a></div></header>
<nav aria-label="Sections"><a href="#decisions">Decisions</a><a href="#performance">Responsiveness</a><a href="#find">Find evidence</a><a href="#stories">Stories</a><a href="#checks">Checks</a><a href="#additional">Other obligations</a><a href="#actions">Actions</a><a href="#sources">Sources</a></nav>
<section id="decisions"><div class="kicker">Read first</div><h2>What still needs a decision</h2>
<div class="cols">
<article><h3>Independent play</h3><p>There is no evidence here of independent players choosing to return or of unbriefed first impressions at normal speed. Jeremy decides whether to retain both criteria. If retained, observe these before giving players the answers.</p></article>
<article><h3>Generated dialogue</h3><p>Keep the provider off. Local dialogue and simulated failures have evidence. Defer the optional live Free check only with approval, or arrange a separately authorized demonstration with synthetic input.</p></article>
<article><h3>Acceptance and scope</h3><p>Independent QA owns the final verdict. Jeremy decides which older comparisons of every role and viewer count still apply to basic residents. Deployment needs separate approval.</p></article>
</div></section>"""

END = """<script>
const ui=document.getElementById('controls'), q=document.getElementById('q'), state=document.getElementById('state'),
    amount=document.getElementById('total'), rows=Array.from(document.querySelectorAll('details[data-state]'));
const search=rows.map(r=>(r.textContent+' '+r.dataset.key).toLowerCase());
function apply(){
    const terms=q.value.trim().toLowerCase().split(/\\s+/);
    let matched=0;
    rows.forEach((r,i)=>{
        r.hidden=(state.value && r.dataset.state!==state.value) || !terms.every(t=>search[i].includes(t));
        if(!r.hidden)matched++;
    });
    document.querySelectorAll('section.list').forEach(s=>{
        const visible=s.querySelectorAll('details:not([hidden])').length;
        s.querySelector('.count').textContent='· '+visible+' shown';
        s.querySelector('.empty').hidden=visible>0;
    });
    amount.textContent=matched+' of '+rows.length+' entries shown';
}
ui.hidden=false;
ui.addEventListener('submit',e=>e.preventDefault());
q.addEventListener('input',apply);state.addEventListener('change',apply);
document.getElementById('clear').addEventListener('click',()=>{q.value='';state.value='';apply();q.focus();});
apply();
</script></body></html>"""


def page(records, cases, indexes, refs, service, identities, totals):
    parts = [HEAD]
    arm = service["arms"]["lw454"]
    before = service["arms"]["lw439"]
    w = arm["warmMs"]
    parts.append(f"""<section id="performance">
<div class="kicker">Two separate visits</div><h2>What players waited for</h2>
<p>On a local copy of G35, three scripted clients sent 2,266 requests in 220 seconds. Every sent request returned. A scheduled ping was skipped during a save. One seat advanced and two received movement refusals. These results apply to the earlier recovery package.</p>
<div class="frame"><table><thead><tr><th scope="col">95th percentile</th><th scope="col">G35 copy</th><th scope="col">Reference</th></tr></thead><tbody>""")
    for name, value, scope in (
            ("Scheduled input to reply", arm["dueMs"]["p95"], f'{before["dueMs"]["p95"]:.2f} ms on original'),
            ("Ping after send", arm["roundTripMs"]["ping"]["p95"], f'{before["roundTripMs"]["ping"]["p95"]:.2f} ms on original'),
            ("Elapsed update including wait", arm["elapsed"]["p95"], "18.36 ms target · missed"),
            ("Warm save callback", w["callback"]["p95"], "500 ms target · met"),
            ("Update containing the save", w["interval"]["p95"], "500 ms target · met"),
            ("Completion with rotation", w["drain"]["p95"], "Background work included")):
        parts.append(f'<tr><th scope="row">{name}</th><td>{value:,.2f} ms</td><td>{scope}</td></tr>')
    parts.append(f"""</tbody></table></div><p class="muted">Original population and instrumentation differed. The 10% comparison uses the original 16.69 ms interval. Waiting contributes to that interval. The longest scheduled response took {arm["dueMs"]["max"]:.2f} ms. Thirty warm saves supplied the pause measurements. <a href="{refs['service']}">Five measurements</a></p>
<div class="accent"><h3>G36 · Last preserved world</h3><p>On the corrected package, {identities["people"]} residents and {identities["original"]+identities["added"]:,} linked doubles survived the transition. Only {identities["original"]} links belong to the existing cohort. The others support growth testing. The first save took 536.02 ms and drained in 1,517.77 ms. There were no clients. The stopped file check leaves the next startup untested.</p>
<p>Sales through G36 totaled {totals["Sale"]:,} for {totals["SaleGold"]:,} gold across {totals["sellers"]} sellers. No Merchant registered a sale here. The player-owned stall purchase has a separate case. <a href="{refs['population']}">World records</a></p></div>
<p>Use the newest verified successor for any ordinary continuation. Keep G36 and its six backups protected. The connected comparison never replaces it.</p>
<p class="muted">At this review cutoff the earlier gate evidence did not establish a companion following a connected player on a steep stair. The opt-in iron counter also gained a movement restriction on load. Use any later focused observations with their own receipts.</p></section>
<section id="find"><div class="kicker">Evidence browser</div><h2>Find an observation</h2>
<p>Open a row to see the outcome, its limits and the matching report. An earlier case keeps its original build. A failed run can contain a useful observation. Only the exact action in a successful ClassicUO visit on the selected build can carry a scoped pass.</p>
<form id="controls" hidden><div class="controls"><label>Find a case, role or result<input type="search" id="q" placeholder="Try lw471, healer or party"></label>
<label>Evidence status<select id="state"><option value="">All statuses</option>""")
    for state in sorted({item["state"] for item in records.values()} | {item["status"] for item in cases.values()}):
        parts.append(f'<option>{escape(state)}</option>')
    parts.append('</select></label><button type="button" id="clear">Clear</button></div><output id="total" aria-live="polite"></output></form></section>')


    def link(path, title):
        return f'<a href="{escape(path)}">{escape(title)}</a>'

    for group, label in (("stories", "Six connected stories"), ("checks", "Phase checks"),
                         ("additional", "Additional obligations"), ("actions", "Recorded actions")):
        bucket = "interactions" if group == "actions" else group
        items = indexes[bucket]
        parts.append(f'<section class="list" id="{group}"><h2>{label} <span class="count">· {len(items)}</span></h2>')
        if group == "actions":
            parts.append('<p>These include protocol visitors and directed server checks. The role, method, times and raw hash accompany each observation. Partial preserves a failed run. Earlier keeps the source that was actually tested.</p>')
        parts.append('<p class="empty muted" hidden>No matches here.</p>')
        for code, path in items.items():
            action = group == "actions"
            row = cases[code] if action else records[code]
            status = row["status"] if action else row["state"]
            badge = "Scoped pass" if status == "Passed" else status
            title = row["expected"]
            number = "lw"+row["trial"] if action else ""
            parts.append(f'<details data-state="{escape(status)}" data-key="{escape(code)}">'
                         f'<summary><span class="tag {escape(status)}">{escape(badge)}</span> '
                         + (f'<span class="number">{escape(number)}</span> ' if number else "")
                         + f'{escape(title)}</summary>')
            if action:
                verdict = "success" if row["runSuccess"] else "failed"
                parts.append(f'<p class="meta">{escape(row["study"])} · {escape(row["method"])} · '
                             f'{escape(row["role"])} · Run recorded {verdict}</p>')
            parts.append(f'<p>{escape(row["actual"])}</p>')
            if action:
                parts.append(f'<p class="mono">{escape(row["source"])}<br>SHA-256 {escape(row["raw"])}</p>')
            else:
                parts.append(f'<p class="muted">{escape(row["scope"])}</p>')
                if row["studies"]:
                    parts.append('<p class="mono">'+escape(" · ".join(row["studies"]))+'</p>')
            parts.append('<div class="links">'+link(path, code+" · report")+
                         link(refs["catalog"], "Receipt catalogue")+'</div></details>')
        parts.append('<p>'+link("#find", "Back to filters")+'</p></section>')
    parts.append('<section id="sources"><h2>Sources and reproducibility</h2>'
                 '<p>The 611 files form a delta against 4a549cf5. Keep the private configuration separate. '
                 'The seven earlier regression suites used source 54e43a64. Five corrected party methods have focused observations. The other 605 archive entries are unchanged.</p>'
                 '<p>From the private checkout, run <code>python -B -X utf8 scripts/living-world/release_handoff.py --check</code> to verify the package and review. The reports contain no credentials or copied world save.</p><div class="links">')
    for code, title in (("catalog","Receipts"),("previous","Earlier review"),("coverage","Coverage"),
                        ("inventory","Inventory"),("changed","Source changes"),("stock","Compiler"),
                        ("decisions","Decisions"),("basis","Historical sources"),("coveragePolicy","Coverage policy")):
        parts.append(link(refs[code], title))
    parts.append('</div></section><footer>Living World · Local review only &nbsp; '+link("#top", "Back to top")+'</footer>')
    return ("\n".join(parts)+END).encode("utf8")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.ids = set()
        self.keys = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError("duplicate reader ID")
            self.ids.add(attrs["id"])
        if tag == "a":
            self.targets.append(attrs["href"])
        if tag == "details":
            if attrs["data-key"] in self.keys:
                raise ValueError("duplicate reader entry")
            self.keys.add(attrs["data-key"])


def validate_page(files):
    reader = Links()
    reader.feed(files["index.html"].decode())
    reader.close()
    if len(reader.keys) != 147:
        raise ValueError("missing reader entries")
    for target in reader.targets:
        if target.startswith("#") and target[1:] in reader.ids:
            continue
        if not files.get(target):
            raise ValueError("invalid reader link "+target)
    for key in reader.keys:
        if not any(re.fullmatch(r"Evidence/(checks|additional|stories|actions)/"+re.escape(key)+r"\.json", target)
                   for target in reader.targets):
            raise ValueError("missing reader report "+key)
