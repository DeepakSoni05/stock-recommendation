"use strict";
const $=id=>document.getElementById(id);
const el=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n};
const pct=x=>(x*100).toFixed(2)+"%";
const fmt=x=>x==null?"—":Number(x).toFixed(2);
let csvText=null, profile="balanced", report=null, busy=false;
const help={conservative:"Prioritises lower volatility, drawdown and Sharpe ratio.",balanced:"Balances momentum and risk-adjusted returns.",growth:"Emphasises momentum while retaining risk factors."};
const names=["Momentum","Sharpe","Low volatility","Drawdown"];
const weights={conservative:[20,35,30,15],balanced:[40,30,20,10],growth:[60,25,10,5]};
document.querySelectorAll("[data-profile]").forEach(b=>{b.setAttribute("aria-pressed",b.dataset.profile===profile);b.onclick=()=>{profile=b.dataset.profile;document.querySelectorAll("[data-profile]").forEach(x=>{x.classList.toggle("selected",x===b);x.setAttribute("aria-pressed",x===b)});$("profileHelp").textContent=help[profile];};});
$("cost").oninput=()=>$("costLabel").textContent=$("cost").value+" bps";
function options(id,values,selected){const n=$(id);n.replaceChildren();values.forEach(v=>{const o=el("option","",String(v));o.value=v;n.append(o)});if(values.map(String).includes(String(selected)))n.value=selected;}
function parseHeader(line){let values=[],v="",quoted=false;for(let i=0;i<line.length;i++){let c=line[i];if(c==='"'){if(quoted&&line[i+1]==='"'){v+='"';i++}else quoted=!quoted;}else if(c===','&&!quoted){values.push(v);v=""}else v+=c;}values.push(v);return values}
function setStatus(message,err=false){$("status").textContent=message;$("status").classList.toggle("error",err)}
function setDataset(file,text){
 csvText=text;
 let cols=text?parseHeader(text.replace(/^\uFEFF/,"").split(/\r?\n/,1)[0]).slice(1):["DEMO_INDEX","ALPHA_FIN","BETA_TECH","CEDAR_HEALTH","DELTA_ENERGY","EMBER_CONS","FJORD_INDUSTRIAL","GROVE_UTIL","HARBOR_LOGISTICS"];
 options("benchmark",cols,cols[0]);options("topn",Array.from({length:Math.max(0,Math.min(15,cols.length-1)-2)},(_,i)=>i+3),4);
 $("dataInfo").textContent=text?file+" · "+Math.max(0,cols.length-1)+" assets":"Demo universe · 8 assets";
 $("dataBadge").textContent=text?"UPLOADED CSV":"SYNTHETIC DEMO";
 report=null;$("export").disabled=true;
 ["metrics","allocation","audit","rankings"].forEach(id=>$(id).replaceChildren());
 $("period").textContent="";$("equity").getContext("2d").clearRect(0,0,$("equity").width,$("equity").height);
 setStatus(text?"Dataset loaded. Choose a benchmark and run research.":"Synthetic demonstration ready. Run research.");
}
$("csv").onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>8_000_000){setStatus("File exceeds 8 MB.",true);return}try{setDataset(f.name,await f.text())}catch(err){setStatus(String(err),true)}};
$("demoReset").onclick=e=>{e.preventDefault();if(busy)return;$("csv").value="";setDataset("",null);analyze()};
function metric(label,value,baseline,color=""){const card=el("div","metric");card.append(el("div","label",label),el("div","value "+color,value),el("div","sub",baseline));return card}
function render(r){
 const s=r.strategy_metrics,b=r.benchmark_metrics;
 $("metrics").replaceChildren(metric("Total return",pct(s.total_return),"Benchmark "+pct(b.total_return),s.total_return>=0?"positive":"negative"),metric("Annualised volatility",pct(s.volatility),"Benchmark "+pct(b.volatility)),metric("Sharpe ratio",fmt(s.sharpe),"Benchmark "+fmt(b.sharpe)),metric("Maximum drawdown",pct(s.max_drawdown),"Benchmark "+pct(b.max_drawdown),"negative"));
 $("chartPeriod").textContent=r.equity.date[0]+" to "+r.as_of+" · net of configured costs";$("period").textContent=s.sessions+" evaluation sessions · "+r.rebalance_log.length+" rebalances";
 $("rankSubtitle").textContent="As of "+r.as_of+" · "+names.map((n,i)=>n+" "+weights[r.config.profile][i]+"%").join(" · ");
 $("allocation").replaceChildren();
 r.rankings.filter(x=>x.weight>0).forEach(x=>{const row=el("div","allocation-row");const track=el("div","track"),fill=el("div","fill");fill.style.width=(100*x.weight)+"%";track.append(fill);row.append(el("span","asset-name",x.asset),track,el("span","weight",pct(x.weight)));$("allocation").append(row)});
 const first=r.rebalance_log[0],last=r.rebalance_log.at(-1);$("audit").replaceChildren();
 [["Rebalances",r.rebalance_log.length],["Average turnover",pct(r.average_turnover)],["Cost / initial NAV",pct(r.trading_cost_nav_units)],["First execution",first.execution_date]].forEach(([k,v])=>{const item=el("div","audit-item");item.append(el("span","",k),el("strong","",String(v)));$("audit").append(item)});
 $("rankings").replaceChildren();r.rankings.forEach((x,i)=>{const row=el("tr");[String(i+1),x.asset,fmt(x.score),pct(x.momentum),pct(x.volatility),fmt(x.sharpe),pct(x.drawdown),pct(x.weight)].forEach((t,j)=>{const cell=el("td");if(j===2)cell.append(el("span","score-pill",t));else cell.textContent=t;row.append(cell)});$("rankings").append(row)});
 $("subhead").textContent=r.assets.length+" assets · "+r.observations+" price observations · "+r.config.profile+" risk profile";
 draw();
}
function draw(){if(!report)return;const c=$("equity"),ratio=window.devicePixelRatio||1,rect=c.getBoundingClientRect();if(!rect.width)return;c.width=Math.round(rect.width*ratio);c.height=Math.round(rect.height*ratio);const ctx=c.getContext("2d");ctx.scale(ratio,ratio);const w=rect.width,h=rect.height,p={l:48,r:27,t:10,b:28};let [a,b]=[report.equity.strategy,report.equity.benchmark];let lo=Math.min(...a,...b),hi=Math.max(...a,...b);const pad=Math.max(.02,(hi-lo)*.08);lo-=pad;hi+=pad;const x=i=>p.l+(w-p.l-p.r)*i/(a.length-1),y=v=>p.t+(h-p.t-p.b)*(hi-v)/(hi-lo);ctx.font="10px system-ui";ctx.textAlign="right";ctx.fillStyle="#71828b";ctx.strokeStyle="#e5ebef";for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4,yy=y(v);ctx.beginPath();ctx.moveTo(p.l,yy);ctx.lineTo(w-p.r,yy);ctx.stroke();ctx.fillText(v.toFixed(2),p.l-7,yy+3)}
 const ticks=5;ctx.textAlign="center";for(let j=0;j<ticks;j++){const i=Math.round((a.length-1)*j/(ticks-1)),d=report.equity.date[i];ctx.fillText(d.slice(0,7),x(i),h-8)}
 function line(values,col,width){ctx.strokeStyle=col;ctx.lineWidth=width;ctx.beginPath();values.forEach((v,i)=>{if(i===0)ctx.moveTo(x(i),y(v));else ctx.lineTo(x(i),y(v))});ctx.stroke()}
 line(b,"#9aaab5",1.6);ctx.beginPath();ctx.moveTo(x(0),y(a[0]));a.forEach((v,i)=>ctx.lineTo(x(i),y(v)));ctx.lineTo(x(a.length-1),h-p.b);ctx.lineTo(x(0),h-p.b);ctx.closePath();const gr=ctx.createLinearGradient(0,p.t,0,h-p.b);gr.addColorStop(0,"rgba(8,127,129,.14)");gr.addColorStop(1,"rgba(8,127,129,0)");ctx.fillStyle=gr;ctx.fill();line(a,"#087f81",2.25);
}
async function analyze(){if(busy)return;busy=true;document.querySelectorAll(".sidebar input,.sidebar select,.profiles button").forEach(n=>n.disabled=true);$("run").disabled=true;$("run").textContent="Running research…";setStatus("Computing signals, allocations and historical backtest…");const request={csv_text:csvText,benchmark:$("benchmark").value,profile,lookback:+$("lookback").value,top_n:+$("topn").value,rebalance:+$("rebalance").value,cost_bps:+$("cost").value};try{const res=await fetch("/api/analysis",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(request)});const data=await res.json();if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Invalid input parameters.");report=data;render(data);$("export").disabled=false;setStatus(data.data_mode==="synthetic"?"Synthetic demonstration · results are fictional, not real stock performance.":"Uploaded price series · provenance not verified; results are not forecasts.")}catch(err){setStatus(err.message||"Research failed.",true)}finally{busy=false;document.querySelectorAll(".sidebar input,.sidebar select,.profiles button").forEach(n=>n.disabled=false);$("run").disabled=false;$("run").textContent="Run research →"}}
$("run").onclick=analyze;$("export").onclick=()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));const a=el("a");a.href=url;a.download="stocklens-research.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
window.addEventListener("resize",draw);analyze();
