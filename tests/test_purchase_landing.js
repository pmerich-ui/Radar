// Offline DOM harness: exercise the real published catalog script without clicks.
const assert=require("node:assert/strict");
const fs=require("node:fs"), vm=require("node:vm");
const code=fs.readFileSync("docs/offers.js","utf8");
class Node {
  constructor(tag){this.tag=tag;this.children=[];this.value=tag==="select"?"default":"";this.style={};}
  append(...nodes){this.children.push(...nodes);}
  prepend(...nodes){this.children.unshift(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  get firstElementChild(){return this.children[0];}
  addEventListener(){}
  focus(){}
  contains(n){return this.children.includes(n);}
}
const id="0123456789abcdef01234567", other="abcdef0123456789abcdef01";
const offer=(id,p,expired=false)=>({id,name:"Fixture "+id,merchant:"Fixture",currency:"CHF",available:true,price:19.9,
  affiliate_url:"https://www.awin1.com/pclick.php?a=3142204&m=123&p="+p,
  checked_at:new Date(Date.now()-60000).toISOString(),expires_at:new Date(Date.now()+(expired?-1000:3600000)).toISOString()});
async function check(channel,ref,expired=false){
  const root=new Node("div");root.append(new Node("fallback"));
  const nodes={"offer-list":root,"offer-search":new Node("input"),"offer-sort":new Node("select"),"offer-count":new Node("p")};
  const href="https://pmerich-ui.github.io/Radar/?src="+channel+"&offer="+id+"#angebote";
  const env={URL,URLSearchParams,Date,Intl,Number,Set, location:new URL(href),setTimeout:()=>{},
    fetch:async()=>({ok:true,json:async()=>[offer(id,456,expired),offer(other,789)]}),
    document:{getElementById:k=>nodes[k],createElement:t=>new Node(t),addEventListener:()=>{}}};
  await vm.runInNewContext(code,env);
  const cards=root.children.filter(x=>x.tag==="article");
  if(expired){assert.equal(cards.length,0);assert(root.children.some(x=>x.textContent==="Dieses Angebot ist nicht mehr verfügbar."));}
  else {
    assert.equal(cards.length,1);
    const buy=cards[0].children.find(x=>x.tag==="a");
    const a=new URL(buy.href);
    assert.equal(a.searchParams.get("p"),"456");
    assert.equal(a.searchParams.get("a"),"3142204");
    assert.equal(a.searchParams.get("clickref"),"dr_"+ref+"_"+id);
    assert(cards[0].children.some(x=>x.textContent==="Produktcode: "+id.slice(0,8).toUpperCase()));
  }
}
(async()=>{await check("erco227","s");await check("dy3ko4nveu0o","p");await check("erco227","s",true);console.log("3 landing route tests passed");})().catch(e=>{console.error(e);process.exitCode=1;});
