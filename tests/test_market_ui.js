// Dependency-free DOM-logic smoke test (not a rendered-browser test).
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const noop=()=>{},ctx={scale:noop,beginPath:noop,moveTo:noop,lineTo:noop,stroke:noop,fillText:noop,setLineDash:noop};
class Node{
 constructor(tag){this.tag=tag;this.children=[];this.style={};this.classList={toggle:noop};this.clientWidth=800;this.clientHeight=300;}
 append(...items){this.children.push(...items)} replaceChildren(...items){this.children=items}
 querySelectorAll(tag){return this.children.filter(i=>i.tag===tag)}
 getContext(){return ctx}
 click(){return this.onclick?.()}
}
const ids=new Map();
const document={createElement:tag=>new Node(tag),createTextNode:t=>t,getElementById:id=>{if(!ids.has(id))ids.set(id,new Node(id));return ids.get(id)}};
const $=document.getElementById;
$("periodSelect").value="2y";$("risk").value="balanced";
const quotes=["TCS.NS","RELIANCE.NS","ICICIBANK.NS"].map(s=>({symbol:s,name:s,exchange:"NSE",currency:"INR"}));
const m={total_return:.1,cagr:.05,volatility:.1,sharpe:.5,max_drawdown:-.1};
const response=async(url,opts)=>{
 if(url.startsWith("/api/market/search"))return {ok:true,json:async()=>({results:quotes})};
 const symbols=JSON.parse(opts.body).symbols;
 const result={source:"Mock provider",currency:"INR",benchmark:"^NSEI",observations:520,start:"2023-01-02",end:"2024-12-27",stocks:symbols.map(symbol=>({symbol,as_of:"2024-12-27",last_close:100,daily_change:.01,trailing_adjusted_low:70,trailing_adjusted_high:105,trailing_start:"2023-12-27",metrics:m})),benchmark_metrics:m,chart:{dates:["2023-01-02","2024-12-27"],series:Object.fromEntries([...symbols,"^NSEI"].map(s=>[s,[1,1.1]]))},portfolio:symbols.length<3?null:{strategy_metrics:m,benchmark_metrics:m,config:{profile:"balanced",top_n:3},rankings:symbols.map(asset=>({asset,weight:1/3,score:80,momentum:.1}))}};
 return{ok:true,json:async()=>result};
};
vm.runInNewContext(fs.readFileSync("static/market.js","utf8"),{document,window:{devicePixelRatio:1,addEventListener:noop},fetch:response,URL,Blob,setTimeout,Intl});
(async()=>{
 $("query").value="TCS";await $("searchForm").onsubmit({preventDefault:noop});assert.equal($("matches").children.length,3);
 $("matches").children[0].click();await new Promise(r=>setTimeout(r,0));
 assert.equal($("results").hidden,false);assert.equal($("stockCards").children.length,1);
 assert.equal($("comparison").children.length,2);assert.equal($("portfolioPanel").hidden,true);
 $("matches").children[1].click();$("matches").children[2].click();await $("analyze").click();
 assert.equal($("portfolioPanel").hidden,false);assert.equal($("portfolioRank").children.length,3);
 assert.equal($("stockCards").children.length,3);assert.equal($("comparison").children.length,4);
 $("clear").click();assert.equal($("results").hidden,true);assert.equal($("selection").hidden,true);
 console.log("Market UI search, single-stock analysis, portfolio analysis and reset passed (mock DOM).");
})().catch(err=>{console.error(err);process.exitCode=1;});
