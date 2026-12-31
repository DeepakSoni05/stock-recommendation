"""Build a self-contained, no-network dashboard from three tested synthetic runs."""
import json
from pathlib import Path
from .demo import demo_prices
from .engine import Config, run, PROFILES

ROOT=Path(__file__).resolve().parents[1]

def build(dest):
    reports={}
    for profile in PROFILES:
        r=run(demo_prices(),Config(profile=profile))
        r["data_mode"]="synthetic"
        reports[profile]=r
    html=(ROOT/"static/index.html").read_text()
    css=(ROOT/"static/styles.css").read_text()
    js=(ROOT/"static/app.js").read_text()
    side_start=html.index('<aside class="sidebar">')
    side_end=html.index('</aside>',side_start)+len('</aside>')
    side='''<aside class="sidebar">
    <div class="sidebar-heading"><h2>Research setup</h2><p>Explore the same simulated market under three risk profiles.</p></div>
    <div class="dataset">Synthetic demo · 8 fictional assets</div>
    <label>Risk profile</label><div class="profiles" role="group" aria-label="Risk profile"><button data-profile="conservative">Conservative</button><button data-profile="balanced" class="selected" aria-pressed="true">Balanced</button><button data-profile="growth">Growth</button></div>
    <p class="helper" id="profileHelp">Balances momentum and risk-adjusted returns.</p>
    <label>Fixed demonstration settings</label>
    <div class="audit-item"><span>Benchmark</span><strong>DEMO_INDEX</strong></div><br>
    <div class="audit-item"><span>Lookback</span><strong>126 sessions</strong></div><br>
    <div class="audit-item"><span>Holdings</span><strong>4 · cap 40%</strong></div><br>
    <div class="audit-item"><span>Rebalance</span><strong>21 sessions</strong></div><br>
    <div class="audit-item"><span>Trading cost</span><strong>10 bps</strong></div>
    <div class="side-note"><strong>Offline demonstration</strong><p>All three result sets are precomputed by the Python research engine. The full local web app supports custom CSV data and parameters.</p></div>
    </aside>'''
    html=html[:side_start]+side+html[side_end:]
    html=html.replace('<link rel="stylesheet" href="/styles.css">','<style>'+css+'</style>')
    html=html.replace('<a href="/docs" target="_blank" rel="noopener">API docs ↗</a>','<span class="offline-text">OFFLINE PREVIEW</span>')
    js=js[:js.index('$("cost").oninput')]+js[js.index('function metric('):js.index('async function analyze(')]+'''
const REPORTS = '''+json.dumps(reports,separators=(",",":"),allow_nan=False).replace("</","<\\/")+''';
function show(){
 report=REPORTS[profile];render(report);
 $("export").disabled=false;
 $("status").textContent="Synthetic demonstration · precomputed offline results, not real stock performance.";
}
document.querySelectorAll("[data-profile]").forEach(b=>b.addEventListener("click",show));
$("export").onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));const a=el("a");a.href=url;a.download="stocklens-"+profile+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
window.addEventListener("resize",draw);show();
'''
    html=html.replace('<script src="/app.js"></script>','<script>'+js+'</script>')
    Path(dest).write_text(html,encoding="utf-8")

if __name__=="__main__":
    import sys
    build(sys.argv[1] if len(sys.argv)>1 else ROOT/"reports/StockLens_Offline_Demo.html")
