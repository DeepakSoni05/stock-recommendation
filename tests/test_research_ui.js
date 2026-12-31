// DOM-logic smoke test; does not claim to be a browser rendering test.
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const noop=()=>{},ctx={scale:noop,beginPath:noop,moveTo:noop,lineTo:noop,stroke:noop,fillText:noop,setLineDash:noop};
class Node{
 constructor(tag){this.tag=tag;this.tagName=tag.toUpperCase();this.children=[];this.style={};this.classList={toggle:noop};this.clientWidth=800;this.clientHeight=240;}
 append(...items){this.children.push(...items)} replaceChildren(...items){this.children=items}
 querySelectorAll(tag){return this.children.filter(i=>i.tag===tag)} getContext(){return ctx}
 setAttribute(){} click(){return this.onclick?.()}
}
const ids=new Map();
const document={createElement:t=>new Node(t),createTextNode:t=>t,getElementById:id=>{if(!ids.has(id))ids.set(id,new Node(id));return ids.get(id)}};
const $=document.getElementById;
$("periodSelect").value="2y";$("risk").value="balanced";
const stored={};
const localStorage={getItem:k=>stored[k],setItem:(k,v)=>stored[k]=v};
const metrics={total_return:.1,cagr:.05,volatility:.1,sharpe:.5,max_drawdown:-.1};
const tech={rsi14:55,macd:1.23,macd_signal:1,sma20:95,sma50:93,sma200:90,ema12:97,ema26:95,
 series:{dates:["2025-01-02","2025-12-31"],adjusted_close:[80,100],sma20:[null,95],sma50:[null,93],sma200:[null,90]}};
const fundamental={name:"Example",industry:"IT Services",sector:"Technology",currency:"INR",financial_currency:"INR",market_cap:100000000,trailing_pe:18,roe:.15,debt_to_equity:.2};
const result={source:"Mock provider",period:"2y",currency:"INR",benchmark:"^NSEI",observations:250,start:"2025-01-02",end:"2025-12-31",stocks:[{symbol:"TCS.NS",as_of:"2025-12-31",last_close:100,daily_change:.01,trailing_adjusted_low:70,trailing_adjusted_high:105,trailing_start:"2025-01-02",metrics,technical:tech}],benchmark_metrics:metrics,chart:{dates:["2025-01-02","2025-12-31"],series:{"TCS.NS":[1,1.1],"^NSEI":[1,1.05]}},portfolio:null};
const reply=body=>({ok:true,json:async()=>body});
const fetch=async(url,opts)=>{
 if(url.startsWith("/api/market/search"))return reply({results:[{symbol:"TCS.NS",name:"Example",exchange:"NSE",currency:"INR"}]});
 if(url.startsWith("/api/market/analysis"))return reply(result);
 if(url.startsWith("/api/market/company"))return reply({fundamentals:fundamental,quarterly:[{quarter_end:"2025-12-31",revenue:2000,net_income:200}],news:[{title:"Example growth",publisher:"Mock source",url:"https://example.com",tone:{score:1,label:"positive tone",positive_words:["growth"],negative_words:[]}}],retrieved_at:"2026-01-01T00:00:00Z",errors:{}});
 if(url.startsWith("/api/market/peers"))return reply({industry:"IT Services",candidates:[{symbol:"INFY.NS",name:"Peer"}]});
 if(url.startsWith("/api/market/compare"))return reply({companies:JSON.parse(opts.body).symbols.map(symbol=>({symbol,fundamentals:fundamental}))});
 if(url.startsWith("/api/market/quotes"))return reply({quotes:[{symbol:"TCS.NS",last_close:105,currency:"INR",as_of:"2025-12-31"}]});
 throw Error("Unexpected request "+url);
};
const context=vm.createContext({document,window:{devicePixelRatio:1,addEventListener:noop},fetch,localStorage,URL,Blob,Intl,setTimeout,setInterval,clearInterval});
for(const filename of ["static/market.js","static/research.js"])vm.runInContext(fs.readFileSync(filename,"utf8"),context);
(async()=>{
 $("query").value="Example";await $("searchForm").onsubmit({preventDefault:noop});$("matches").children[0].click();await new Promise(r=>setTimeout(r,0));
 assert.equal($("fundamentalBlock").hidden,false);assert.equal($("fundamentalMetrics").children.length,8);
 assert.equal($("quarterlyRows").children.length,1);assert.equal($("newsRows").children.length,1);
 assert.equal($("technicalLegend").children.length,4);assert.equal($("technicalSummary").children[0].children.length,8);
 await $("findPeers").click();assert.equal($("peerTable").hidden,false);assert.equal($("peerRows").children.length,2);
 $("watchAdd").click();assert.equal(JSON.parse(stored["stocklens.watch.v1"])[0].symbol,"TCS.NS");
 const input=$("watchRows").children[0].children[3];input.value="104";input.onchange();await $("watchCheck").click();
 assert($("watchRows").children[0].children[1].children.some(c=>c.textContent.includes("Threshold met")));
 $("clear").click();assert.equal($("results").hidden,true);assert.equal($("fundamentalBlock").hidden,true);
 console.log("Research UI fundamentals, technical chart, news, peer table, local watchlist and thresholds passed (mock DOM).");
})().catch(e=>{console.error(e);process.exitCode=1});
