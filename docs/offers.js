"use strict";
(async()=>{
const root=document.getElementById("offer-list");
const fallback=root.firstElementChild;
const safe=(v)=>{try{const u=new URL(v);return u.protocol==="https:"&&!u.username&&!u.password?u:null}catch{return null}};
const money=v=>new Intl.NumberFormat("de-CH",{style:"currency",currency:"CHF"}).format(v);
const el=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;return n};
try{
const res=await fetch("offers.json",{cache:"no-store"});if(!res.ok)return;
const data=await res.json();if(!Array.isArray(data))return;
const now=Date.now(),seen=new Set(),cards=[];
const params=new URLSearchParams(location.search), selected=params.get("offer");
const sourceCode={dy3ko4nveu0o:"p",erco227:"s"}[params.get("src")];
for(const o of data){
if(!o||typeof o!=="object")continue;
const link=safe(o.affiliate_url),image=safe(o.image_url),checked=Date.parse(o.checked_at),expires=Date.parse(o.expires_at);
if(o.currency!=="CHF"||o.available!==true||!Number.isFinite(o.price)||o.price<=0||!link||!["awin1.com","www.awin1.com"].includes(link.hostname)||!Number.isFinite(checked)||checked>now||now-checked>86400000||!Number.isFinite(expires)||expires<=now||typeof o.name!=="string"||!o.name.trim()||typeof o.merchant!=="string"||!o.merchant.trim()||seen.has(link.href))continue;
seen.add(link.href);
const card=el("article");card.className="tile";
if(image){const img=el("img");img.src=image.href;img.alt=o.name;img.loading="lazy";img.referrerPolicy="no-referrer";img.style.cssText="width:100%;height:180px;object-fit:contain";card.append(img);}card.append(el("h3",o.name),el("p",o.merchant),el("strong",money(o.price)));
if(Number.isFinite(o.previous_price)&&o.previous_price>o.price){card.append(el("p","Vorher "+money(o.previous_price)+" · "+Math.floor((1-o.price/o.previous_price)*100)+" % günstiger"))}
if(/^[a-f0-9]{24}$/.test(o.id||""))card.append(el("p","Produktcode: "+o.id.slice(0,8).toUpperCase()));
card.append(el("p","Lieferbar laut Prüfung · "+new Date(checked).toLocaleString("de-CH",{timeZone:"Europe/Zurich"})),el("p","Werbung · Affiliate-Link"));
const a=el("a","Jetzt Angebot ansehen");
if(["p","s"].includes(sourceCode) && /^[a-f0-9]{24}$/.test(o.id||"") && link.pathname==="/cread.php" && link.searchParams.getAll("awinaffid").length===1 && link.searchParams.get("awinaffid")==="3142204" && /^[1-9][0-9]{0,11}$/.test(link.searchParams.get("awinmid")||"") && link.searchParams.getAll("awinmid").length===1 && link.searchParams.getAll("ued").length===1 && safe(link.searchParams.get("ued")) && !link.hash && !link.port){
// Use the existing Awin attribution convention only when no clickref is present.
if(!link.searchParams.has("clickref") && !link.searchParams.has("clickref2")) link.searchParams.set("clickref","dr_"+sourceCode+"_"+o.id);
}
if(["p","s"].includes(sourceCode) && /^[a-f0-9]{24}$/.test(o.id||"") && link.pathname==="/pclick.php" &&
   link.searchParams.get("a")==="3142204" && ["a","m","p"].every(k=>link.searchParams.getAll(k).length===1 && /^[1-9][0-9]{0,23}$/.test(link.searchParams.get(k))) &&
   !link.hash && !link.port && !link.searchParams.has("clickref") && !link.searchParams.has("clickref2")) link.searchParams.set("clickref","dr_"+sourceCode+"_"+o.id);
a.addEventListener("click",event=>{if(Date.now()>=expires){event.preventDefault();render()}});
a.href=link.href;a.rel="sponsored noopener noreferrer";a.className="button";card.append(a);cards.push({card,expires,id:o.id,price:o.price,search:(o.name+" "+o.merchant+" "+(o.id||"")).toLocaleLowerCase("de-CH")});
}
const search=document.getElementById("offer-search"),sort=document.getElementById("offer-sort"),count=document.getElementById("offer-count");
let limit=100;
function render(){
const q=(search?.value||"").trim().toLocaleLowerCase("de-CH");
const list=cards.filter(x=>x.expires>Date.now()&&x.search.includes(q)&&(!selected||x.id===selected));
if(sort?.value==="asc")list.sort((a,b)=>a.price-b.price);
if(sort?.value==="desc")list.sort((a,b)=>b.price-a.price);
if(sort?.value==="default" && selected)list.sort((a,b)=>Number(b.id===selected)-Number(a.id===selected));
if(count)count.textContent=list.length+(list.length===1?" Angebot":" Angebote");
if(list.length)root.replaceChildren(...list.slice(0,limit).map(x=>x.card));
else if(cards.length)root.replaceChildren(el("p","Keine passenden Angebote gefunden."));
else root.replaceChildren(fallback);
if(selected){
if(!cards.some(x=>x.id===selected&&x.expires>Date.now()))root.prepend(el("p","Dieses Angebot ist nicht mehr verfügbar."));
const all=el("a","Alle aktuellen Angebote");const target=new URL(location.href);target.searchParams.delete("offer");all.href=target.href;all.className="button";root.append(all);
}
if(list.length>limit){
 const more=el("button","Weitere Angebote anzeigen");
 more.addEventListener("click",()=>{limit+=100;render()});
 root.append(more);
}
}
search?.addEventListener("input",render);sort?.addEventListener("change",render);render();
for(const expiry of new Set(cards.map(x=>x.expires)))setTimeout(render,Math.max(0,expiry-Date.now()+5));
document.addEventListener("visibilitychange",render);
if(selected){const match=cards.find(x=>x.id===selected);if(match){match.card.tabIndex=-1;match.card.focus()}}
}catch{if(fallback&&!root.contains(fallback))root.replaceChildren(fallback)}
})();