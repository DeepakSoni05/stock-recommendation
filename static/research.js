"use strict";
// This module shares the market explorer's DOM helpers and current report.
let researchGeneration=0, companySnapshot=null, activeTechnical=null;
const unavailable="N/A";
const value=(v,format=num)=>v==null||!Number.isFinite(v)?unavailable:format(v);
const compact=(v,currency)=>v==null?unavailable:(currency?currency+" ":"")+new Intl.NumberFormat(currency==="INR"?"en-IN":"en-US",{notation:"compact",maximumFractionDigits:2}).format(v);
const ratio=v=>value(v,n=>num(n)+"x");
const post=(url,body)=>request(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
function resetResearch(){
 researchGeneration++;companySnapshot=null;activeTechnical=null;
 $("fundamentalBlock").hidden=true;$("quarterlyBlock").hidden=true;$("newsBlock").hidden=true;$("peerTable").hidden=true;
 $("peerStatus").textContent="";$("companyStatus").textContent="";
}
function renderResearch(data){
 resetResearch();
 $("focusTicker").replaceChildren();
 data.stocks.forEach(s=>{const o=node("option",s.symbol);o.value=s.symbol;$("focusTicker").append(o)});
 $("focusTicker").value=data.stocks[0].symbol;
 $("compareSelected").disabled=data.stocks.length<2;
 focusResearch();
}
async function focusResearch(){
 if(!report)return;
 const generation=++researchGeneration,symbol=$("focusTicker").value;
 const stock=report.stocks.find(s=>s.symbol===symbol);
 if(!stock)return;
 activeTechnical=stock.technical||null;companySnapshot=null;
 $("fundamentalBlock").hidden=true;$("quarterlyBlock").hidden=true;$("newsBlock").hidden=true;$("peerTable").hidden=true;$("peerStatus").textContent="";
 $("findPeers").disabled=false;$("compareSelected").disabled=report.stocks.length<2;
 $("technicalSummary").replaceChildren();
 const tech=activeTechnical;
 if(tech){
  const cards=node("div",undefined,"metrics research-metrics");
  const fields=[["RSI (14)","rsi14","Wilder smoothing · 0–100"],["MACD (12, 26)","macd","EMA difference"],["MACD signal (9)","macd_signal","EMA of MACD"],["SMA (20)","sma20","Short moving average"],["SMA (50)","sma50","Medium moving average"],["SMA (200)","sma200","Long moving average"],["EMA (12)","ema12","Exponential average"],["EMA (26)","ema26","Exponential average"]];
  fields.forEach(([l,k,s])=>cards.append(metric(l,value(tech[k]),s)));$("technicalSummary").append(cards);
  drawTechnical();
 }
 status("companyStatus","Loading provider-reported fundamentals and headlines…");
 try{
  const d=await request("/api/market/company?symbol="+encodeURIComponent(symbol));
  if(generation!==researchGeneration)return;
  companySnapshot=d;renderCompany(d);
 }catch(e){if(generation===researchGeneration)status("companyStatus",e.message,true)}
}
function renderCompany(d){
 const f=d.fundamentals;
 $("fundamentalBlock").hidden=!f;
 if(f){
  $("companyIdentity").textContent=[f.name||d.symbol,f.sector,f.industry].filter(Boolean).join(" · ");
  const entries=[["Market cap",compact(f.market_cap,f.currency),"Provider market capitalization"],["Trailing P/E",ratio(f.trailing_pe),"Trailing earnings"],["Forward P/E",ratio(f.forward_pe),"Provider estimate"],["Price / book",ratio(f.price_to_book),"Valuation"],["Return on equity",value(f.roe,pct),"Provider reported"],["Debt / equity",ratio(f.debt_to_equity),"Not directly comparable across all industries"],["Trailing EPS",value(f.trailing_eps),"Per share, "+(f.currency||"provider currency")],["Profit margin",value(f.profit_margin,pct),"Provider reported"]];
  $("fundamentalMetrics").replaceChildren(...entries.map(e=>metric(...e)));
 }
 $("quarterlyBlock").hidden=!d.quarterly.length;$("quarterlyRows").replaceChildren();
 $("quarterlyCurrency").textContent="Reported quarter ends · "+(f?.financial_currency||"provider currency unspecified");
 for(const q of d.quarterly)tableRow($("quarterlyRows"),[q.quarter_end,compact(q.revenue,f?.financial_currency),compact(q.net_income,f?.financial_currency)]);
 $("newsBlock").hidden=!d.news.length;$("newsRows").replaceChildren();
 for(const article of d.news){
  const row=node("div",undefined,"news-item"),content=node("div");
  const link=article.url&&/^https?:\/\//i.test(article.url)?node("a",article.title):node("strong",article.title);
  if(link.tagName==="A"){link.href=article.url;link.target="_blank";link.rel="noopener noreferrer";}
  content.append(link,node("small",[article.publisher,article.published_at?.slice(0,10)].filter(Boolean).join(" · ")));
  const tone=node("span",article.tone.label,"tone "+(article.tone.score>0?"positive":article.tone.score<0?"negative":""));
  tone.title="Keywords: "+[...article.tone.positive_words,...article.tone.negative_words].join(", ");row.append(content,tone);$("newsRows").append(row);
 }
 const errors=Object.entries(d.errors||{}).map(([key,msg])=>key+": "+msg);
 status("companyStatus","Provider snapshot retrieved "+d.retrieved_at.replace("T"," ")+". "+errors.join(" "),errors.length===3);
}
function drawTechnical(){
 if(!activeTechnical||$("results").hidden)return;
 const series=activeTechnical.series,canvas=$("technicalChart"),w=canvas.clientWidth,h=canvas.clientHeight;
 if(!w||!h)return;
 const ctx=canvas.getContext("2d"),dpr=window.devicePixelRatio||1;canvas.width=w*dpr;canvas.height=h*dpr;ctx.scale(dpr,dpr);
 const lines=[["adjusted_close","Adjusted close","#233f54"],["sma20","SMA 20","#087f81"],["sma50","SMA 50","#ca7137"],["sma200","SMA 200","#9158a4"]];
 const all=lines.flatMap(([k])=>series[k].filter(Number.isFinite));if(!all.length)return;
 const lo=Math.min(...all),hi=Math.max(...all),pad=(hi-lo)*.08||1,min=lo-pad,max=hi+pad,left=65,right=w-10,top=10,bottom=h-28;
 ctx.font="11px system-ui";ctx.fillStyle="#667787";ctx.lineWidth=1;
 for(let i=0;i<=4;i++){const y=top+(bottom-top)*i/4;ctx.strokeStyle="#e6edf0";ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText((max-(max-min)*i/4).toFixed(1),4,y+4)}
 ctx.fillText(series.dates[0],left,bottom+20);ctx.textAlign="right";ctx.fillText(series.dates.at(-1),right,bottom+20);ctx.textAlign="left";
 $("technicalLegend").replaceChildren();
 for(const [key,label,color] of lines){
  ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=key==="adjusted_close"?2.3:1.5;let started=false;
  series[key].forEach((v,i)=>{if(v===null){started=false;return}const x=left+(right-left)*i/Math.max(1,series.dates.length-1),y=bottom-(bottom-top)*(v-min)/(max-min);if(started)ctx.lineTo(x,y);else ctx.moveTo(x,y);started=true});
  ctx.stroke();const l=node("span"),dot=node("i");dot.style.backgroundColor=color;l.append(dot,document.createTextNode(label));$("technicalLegend").append(l);
 }
}
$("focusTicker").onchange=focusResearch;window.addEventListener("resize",drawTechnical);
let comparisonGeneration=0;
async function compareCompanies(symbols,description){
 const generation=researchGeneration,comparisonId=++comparisonGeneration;
 $("peerTable").hidden=true;status("peerStatus","Retrieving company fundamentals…");
 try{
  const d=await post("/api/market/compare",{symbols});
  if(generation!==researchGeneration||comparisonId!==comparisonGeneration)return;
  $("peerRows").replaceChildren();
  for(const c of d.companies){const f=c.fundamentals||{};tableRow($("peerRows"),[c.symbol,f.industry||unavailable,ratio(f.trailing_pe),ratio(f.price_to_book),value(f.roe,pct),ratio(f.debt_to_equity),value(f.profit_margin,pct)])}
  $("peerTable").hidden=false;status("peerStatus",description+" · Provider-reported ratios; sector differences and reporting periods may limit comparability.");
 }catch(e){if(generation===researchGeneration&&comparisonId===comparisonGeneration)status("peerStatus",e.message,true)}
}
$("compareSelected").onclick=()=>{if(report)compareCompanies(report.stocks.slice(0,5).map(s=>s.symbol),report.stocks.length>5?"First five selected listings":"Selected listings")};
$("findPeers").onclick=async()=>{
 if(!report)return;
 const symbol=$("focusTicker").value,generation=researchGeneration,comparisonId=++comparisonGeneration;
 $("findPeers").disabled=true;$("peerTable").hidden=true;status("peerStatus","Checking provider industry listings…");
 try{
  const d=await request("/api/market/peers?symbol="+encodeURIComponent(symbol));
  if(generation!==researchGeneration||comparisonId!==comparisonGeneration)return;
  if(!d.candidates.length){status("peerStatus","No same-market candidates returned. Search and select your own peers.");return}
  await compareCompanies([symbol,...d.candidates.slice(0,4).map(c=>c.symbol)],"Provider industry candidates: "+(d.industry||"industry unspecified"));
 }catch(e){if(generation===researchGeneration)status("peerStatus",e.message,true)}
 finally{if(generation===researchGeneration)$("findPeers").disabled=false}
};
$("exportPDF").onclick=async()=>{
 if(!report)return;
 const params={symbols:report.stocks.map(s=>s.symbol),period:report.period,profile:report.portfolio?.config.profile||$("risk").value};
 $("exportPDF").disabled=true;status("marketStatus","Building downloadable research PDF…");
 try{
  const response=await fetch("/api/market/pdf",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(params)});
  if(!response.ok){const d=await response.json();throw Error(typeof d.detail==="string"?d.detail:"PDF export unavailable.")}
  const url=URL.createObjectURL(await response.blob()),a=node("a");a.href=url;a.download="stocklens-research.pdf";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  status("marketStatus","Research PDF generated.");
 }catch(e){status("marketStatus",e.message,true)}
 finally{$("exportPDF").disabled=false}
};
// Watchlist and alerts are local to the browser, with no external notifications.
let watch=[],latestWatch={},watchBusy=false,watchTimer=null;
try{const saved=JSON.parse(localStorage.getItem("stocklens.watch.v1")||"[]");if(Array.isArray(saved))watch=saved.filter(x=>x&&typeof x.symbol==="string").slice(0,10)}catch{}
function persistWatch(){try{localStorage.setItem("stocklens.watch.v1",JSON.stringify(watch))}catch{status("watchStatus","Browser storage unavailable; watchlist is session-only.",true)}}
function showWatch(){
 $("watchRows").replaceChildren();$("watchCheck").disabled=watchBusy||!watch.length;
 if(!watch.length){$("watchRows").append(node("p","Search for a company and choose + Watchlist to save it.","watch-empty"));return}
 for(const item of watch){
  const r=node("div",undefined,"watch-row"),name=node("div"),quote=node("div"),q=latestWatch[item.symbol];
  name.append(node("strong",item.symbol),node("small",item.name||""));
  if(q?.last_close!=null){
   quote.append(node("strong",money(q.last_close,q.currency)),node("small","Daily bar "+q.as_of));
   const level=Number(item.level),met=item.level!==""&&item.level!=null&&Number.isFinite(level)&&level>0&&(item.direction==="below"?q.last_close<=level:q.last_close>=level);
   if(met)quote.append(node("small","Threshold met · verify price","alert-met"));
  }else quote.append(node("small",q?.error||"Not checked"));
  const dir=node("select");dir.setAttribute("aria-label","Alert direction for "+item.symbol);
  for(const [v,t] of [["above","At / above"],["below","At / below"]]){const o=node("option",t);o.value=v;dir.append(o)}dir.value=item.direction==="below"?"below":"above";
  const level=node("input");level.type="number";level.min="0.01";level.step="any";level.placeholder="Alert price";level.value=item.level??"";level.setAttribute("aria-label","Alert price for "+item.symbol);
  dir.onchange=()=>{item.direction=dir.value;persistWatch();showWatch()};
  level.onchange=()=>{item.level=level.value;persistWatch();showWatch()};
  const remove=node("button","×","remove");remove.type="button";remove.setAttribute("aria-label","Remove "+item.symbol);remove.disabled=watchBusy;remove.onclick=()=>{watch=watch.filter(s=>s.symbol!==item.symbol);delete latestWatch[item.symbol];persistWatch();showWatch()};
  r.append(name,quote,dir,level,remove);$("watchRows").append(r);
 }
}
$("watchAdd").onclick=()=>{
 if(!report)return;let full=false;
 for(const s of report.stocks){
  if(watch.some(w=>w.symbol===s.symbol))continue;
  if(watch.length>=10){full=true;break}
  watch.push({symbol:s.symbol,name:selected.get(s.symbol)?.name||s.symbol,direction:"above",level:""});
  latestWatch[s.symbol]={symbol:s.symbol,last_close:s.last_close,as_of:s.as_of,currency:report.currency};
 }
 persistWatch();showWatch();status("watchStatus",full?"Watchlist maximum is ten listings.":"Selected listings saved on this browser.");
};
async function refreshWatch(){
 if(watchBusy||!watch.length)return;
 watchBusy=true;showWatch();status("watchStatus","Checking latest available daily prices…");
 try{
  const d=await post("/api/market/quotes",{symbols:watch.map(s=>s.symbol)});latestWatch=Object.fromEntries(d.quotes.map(q=>[q.symbol,q]));
  status("watchStatus","Checked daily bars. Thresholds use reported closing prices, not live quotes.");
 }catch(e){status("watchStatus",e.message,true)}
 finally{watchBusy=false;showWatch()}
}
$("watchCheck").onclick=refreshWatch;
$("autoWatch").onchange=()=>{if(watchTimer!==null){clearInterval(watchTimer);watchTimer=null}if($("autoWatch").checked){refreshWatch();watchTimer=setInterval(()=>{if(!document.hidden)refreshWatch()},300000)}};
showWatch();
