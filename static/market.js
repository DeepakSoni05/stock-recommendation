"use strict";
const $ = id => document.getElementById(id);
const selected = new Map();
let matches = [], report = null, busy = false;
const colors = ["#087f81","#ca7137","#4267a0","#9158a4","#b85378","#608749","#6c708d","#ad8a27","#477b9e","#9e5844"];
const node=(tag, text, cls)=>{const n=document.createElement(tag); if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const pct = n => (100*n).toFixed(2)+"%";
const num = n => n == null ? "—" : Number(n).toFixed(2);
const money = (n,c)=>new Intl.NumberFormat(c==="INR"?"en-IN":"en-US",{style:"currency",currency:c,maximumFractionDigits:2}).format(n);
function status(id,text,error=false){$(id).textContent=text;$(id).classList.toggle("error",error);}
async function request(url,opts={}){
 const r=await fetch(url,opts);const body=await r.json();
 if(!r.ok)throw new Error(typeof body.detail==="string"?body.detail:"Unable to complete request.");
 return body;
}
function resetReport(){report=null;$("results").hidden=true;status("marketStatus","");if(typeof resetResearch==="function")resetResearch();}
function selectionChanged(){
 resetReport();
 $("selection").hidden=selected.size===0;$("profileBox").hidden=selected.size<3;
 $("chips").replaceChildren();
 for(const [s,item] of selected){
  const b=node("button",s+" ×","chip");b.type="button";b.title="Remove "+item.name;b.disabled=busy;
  b.onclick=()=>{selected.delete(s);selectionChanged()};$("chips").append(b);
 }
 $("analyze").disabled=busy||selected.size===0;$("clear").disabled=busy;
 showMatches();
}
function showMatches(){
 $("matches").replaceChildren();
 for(const item of matches){
  const b=node("button",undefined,"match");b.type="button";b.disabled=busy||selected.has(item.symbol);
  const info=node("div");info.append(node("strong",item.name),node("small",item.symbol+" · "+item.exchange+" · "+item.currency));
  b.append(info,node("span",selected.has(item.symbol)?"✓":"+","add"));
  b.onclick=()=>{
   if(selected.size>=10){status("searchStatus","Select at most ten companies.",true);return}
   if(selected.size&&[...selected.values()][0].currency!==item.currency){status("searchStatus","Choose Indian or US stocks, not both in the same analysis.",true);return}
   selected.set(item.symbol,item);status("searchStatus",item.name+" selected.");
   selectionChanged();
   if(selected.size===1)analyze();
  };
  $("matches").append(b);
 }
}
$("searchForm").onsubmit=async e=>{
 e.preventDefault();if(busy)return;
 const q=$("query").value.trim();if(!q)return;
 $("searchBtn").disabled=true;matches=[];showMatches();status("searchStatus","Searching Yahoo Finance…");
 try{const r=await request("/api/market/search?q="+encodeURIComponent(q));matches=r.results;showMatches();status("searchStatus",matches.length?"Select the matching company and exchange.":"No supported equity found. Try the ticker (e.g. TCS.NS).")}
 catch(err){status("searchStatus",err.message,true)}
 finally{$("searchBtn").disabled=busy;}
};
$("clear").onclick=()=>{selected.clear();selectionChanged()};
function metric(label,value,sub){
 const d=node("div",undefined,"metric");d.append(node("div",label,"label"),node("div",value,"value"),node("div",sub||"","sub"));return d;
}
function tableRow(body,cells){const r=node("tr");for(const x of cells)r.append(node("td",x));body.append(r);}
function render(data){
 $("results").hidden=false;$("stockCards").replaceChildren();$("comparison").replaceChildren();
 $("sourceLine").textContent=data.source+" · "+data.currency;
 $("stockTitle").textContent=data.stocks.length===1?(selected.get(data.stocks[0].symbol)?.name||data.stocks[0].symbol):"Stock overview";
 for(const s of data.stocks){
   const row=node("div",undefined,"stock-row"),heading=node("div",undefined,"stock-name");
   heading.append(node("h3",s.symbol),node("span","Latest available daily bar: "+s.as_of)); row.append(heading);
   row.append(metric("Reported close",money(s.last_close,data.currency),"Not a live quote"),
     metric("Daily change (adjusted)",pct(s.daily_change),"Previous available session"),
     metric("Trailing adjusted low",money(s.trailing_adjusted_low,data.currency),"Since "+s.trailing_start),
     metric("Trailing adjusted high",money(s.trailing_adjusted_high,data.currency),"Since "+s.trailing_start));
   $("stockCards").append(row);
   const m=s.metrics;tableRow($("comparison"),[s.symbol,pct(m.total_return),pct(m.cagr),pct(m.volatility),num(m.sharpe),pct(m.max_drawdown)]);
 }
 const b=data.benchmark_metrics;tableRow($("comparison"),[data.benchmark+" (index)",pct(b.total_return),pct(b.cagr),pct(b.volatility),num(b.sharpe),pct(b.max_drawdown)]);
 $("dateRange").textContent=data.start+" to "+data.end+" · "+data.observations+" common sessions";
 $("portfolioPanel").hidden=!data.portfolio;$("portfolioNote").textContent=data.portfolio_note||"";
 if(data.portfolio){
  const p=data.portfolio,m=p.strategy_metrics;
  $("portfolioSettings").textContent=p.config.profile+" · "+p.config.top_n+" holdings · 126-session signal · 21-session rebalance · 10 bps costs";
  $("portfolioMetrics").replaceChildren(metric("Portfolio return",pct(m.total_return),"Net of modelled costs"),metric("Index return",pct(p.benchmark_metrics.total_return),"Same simulation dates"),metric("Sharpe",num(m.sharpe),"Annualized"),metric("Max drawdown",pct(m.max_drawdown),"Peak-to-trough"));
  $("portfolioRank").replaceChildren();for(const r of p.rankings)tableRow($("portfolioRank"),[r.asset,num(r.score),pct(r.weight),pct(r.momentum)]);
 }
 draw();
 if(typeof renderResearch==="function")renderResearch(data);
}
function draw(){
 if(!report||$("results").hidden)return;
 const canvas=$("marketChart"),ctx=canvas.getContext("2d"),w=canvas.clientWidth,h=canvas.clientHeight;
 if(!w||!h)return;
 const dpr=window.devicePixelRatio||1;canvas.width=w*dpr;canvas.height=h*dpr;ctx.scale(dpr,dpr);
 const entries=Object.entries(report.chart.series);const values=entries.flatMap(([,a])=>a.map(v=>100*v));
 const lo=Math.min(...values),hi=Math.max(...values),pad=(hi-lo)*.08||5,min=lo-pad,max=hi+pad;
 const left=50,right=w-12,top=12,bottom=h-32;
 ctx.font="11px system-ui";ctx.lineWidth=1;ctx.fillStyle="#667787";
 for(let i=0;i<=4;i++){const y=top+(bottom-top)*i/4,v=max-(max-min)*i/4;ctx.strokeStyle="#e6edf0";ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText(v.toFixed(0),4,y+4);}
 const dates=report.chart.dates;ctx.fillText(dates[0],left,bottom+22);ctx.textAlign="right";ctx.fillText(dates.at(-1),right,bottom+22);ctx.textAlign="left";
 $("marketLegend").replaceChildren();
 entries.forEach(([symbol,a],i)=>{
  const index=symbol===report.benchmark,c=index?"#8e9ba7":colors[i%colors.length];ctx.strokeStyle=c;ctx.lineWidth=index?1.5:2;ctx.setLineDash(index?[5,4]:[]);ctx.beginPath();
  a.forEach((v,j)=>{const x=left+(right-left)*j/(a.length-1),y=bottom-(bottom-top)*(v*100-min)/(max-min);j?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke();
  const l=node("span"),dot=node("i");dot.style.backgroundColor=c;l.append(dot,document.createTextNode(symbol));$("marketLegend").append(l);
 });ctx.setLineDash([]);
}
async function analyze(){
 if(!selected.size||busy)return;
 busy=true;resetReport();$("analyze").disabled=true;$("searchBtn").disabled=true;$("clear").disabled=true;$("periodSelect").disabled=true;$("risk").disabled=true;
 $("chips").querySelectorAll("button").forEach(b=>b.disabled=true);showMatches();
 status("marketStatus","Retrieving daily price history and calculating metrics…");
 try{
  report=await request("/api/market/analysis",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({symbols:[...selected.keys()],period:$("periodSelect").value,profile:$("risk").value})});
  render(report);status("marketStatus","Analysis complete · historical data as of "+report.end+".");
 }catch(err){status("marketStatus",err.message,true)}
 finally{busy=false;$("analyze").disabled=false;$("searchBtn").disabled=false;$("clear").disabled=false;$("periodSelect").disabled=false;$("risk").disabled=false;$("chips").querySelectorAll("button").forEach(b=>b.disabled=false);showMatches();}
}
$("analyze").onclick=analyze;$("periodSelect").onchange=resetReport;$("risk").onchange=resetReport;
$("exportMarket").onclick=()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));const a=node("a");a.href=url;a.download="stocklens-market.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
window.addEventListener("resize",draw);
