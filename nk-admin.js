/* Nikouie staff area: login, Farsi mode, spec editing, publish through the GitHub API.
   Loaded after the main inline script, so it can see C, byId, IDX, app, esc, img, route. */
(function(){
"use strict";
const REPO="Sunshayan/nikouierugs",BR="main",SKEY="nk_staff",TKEY="nk_ghkey",DKEY="nk_draft";
const $=(s,r)=>(r||document).querySelector(s);
let ADM=null,OVR={v:1,edit:{},add:[],remove:[]},KEY=null,USER="",DIRTY=false,TAB="all",MSG="",Q="";
const GONE={};
const LS={get(k){try{return localStorage.getItem(k)}catch(_){return null}},set(k,v){try{localStorage.setItem(k,v)}catch(_){}},del(k){try{localStorage.removeItem(k)}catch(_){}}};

/* ---------- bytes ---------- */
const b64=u=>{let s="";for(let i=0;i<u.length;i+=0x8000)s+=String.fromCharCode.apply(null,u.subarray(i,i+0x8000));return btoa(s)};
const unb64=s=>Uint8Array.from(atob(s.replace(/\s/g,"")),c=>c.charCodeAt(0));
const utf8=s=>new TextEncoder().encode(s);
async function deriveKey(u,p){
  const base=await crypto.subtle.importKey("raw",utf8(p),"PBKDF2",false,["deriveBits"]);
  const bits=await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:utf8("nikouie:"+u.toLowerCase()),iterations:150000},base,256);
  return new Uint8Array(bits)}
const aes=raw=>crypto.subtle.importKey("raw",raw,"AES-GCM",false,["encrypt","decrypt"]);
async function decrypt(raw,txt){const d=unb64(txt);const k=await aes(raw);
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:"AES-GCM",iv:d.subarray(0,12)},k,d.subarray(12))))}
async function encrypt(raw,obj){const iv=crypto.getRandomValues(new Uint8Array(12));const k=await aes(raw);
  const ct=new Uint8Array(await crypto.subtle.encrypt({name:"AES-GCM",iv},k,utf8(JSON.stringify(obj))));
  const out=new Uint8Array(12+ct.length);out.set(iv);out.set(ct,12);return b64(out)}

/* ---------- spec helpers (same rules as the build script) ---------- */
const ftin=m=>{const i=Math.round(m*39.3701);return Math.floor(i/12)+"′"+(i%12)+"″"};
function normSize(t){t=String(t||"").trim();const n=(t.match(/\d+(?:[.,]\d+)?/g)||[]).map(x=>parseFloat(x.replace(",",".")));
  if(n.length!==2||!n[0]||!n[1])return{size:t,ft:"",area:null};
  const m=n.map(x=>x>10?x/100:x);
  return{size:Math.round(m[0]*100)+" × "+Math.round(m[1]*100)+" cm",ft:ftin(m[0])+" × "+ftin(m[1]),area:Math.round(m[0]*m[1]*100)/100}}
function normKnots(t){t=String(t||"").trim();const n=(t.match(/\d+/g)||[]).map(Number);
  if(n.length<2||!n[0]||!n[1])return{knots:t,kd:null};const d=n[0]*n[1];
  return{knots:n[0]+" × "+n[1]+" knots per cm² · about "+d+" per cm², "+Math.round(d*6.4516).toLocaleString("en-US")+" per in²",kd:d}}
const knShort=k=>{const m=String(k||"").match(/^(\d+)\s*×\s*(\d+)/);return m?m[1]+" × "+m[2]:String(k||"")};
const FIELDS=[["type","نوع","Type"],["size","اندازه","Size"],["knots","رج‌شمار (گره در سانتی‌متر)","Knots"],["colors","رنگ‌ها","Colours"],["design","نقشه","Design"],["designer","طراح (نقاش)","Designer"],["weaver","بافنده","Weaver"],["material","جنس","Material"],["pile","پرز","Pile"],["warp","چله","Warp"],["origin","محل بافت","Origin"],["age","قدمت (سال یا دهه، مثلاً 80 یا c. 1940s)","Period"],["notes","یادداشت","Notes"],["price","قیمت به دلار آمریکا (فقط عدد، مثلاً 35000؛ خالی = قیمت با استعلام)","Price (USD)"],["sold","وضعیت","Available or sold"]];
function applySpec(c,f){const o={};FIELDS.forEach(([k])=>{if(k in f)o[k]=String(f[k]).trim()});
  if("size" in o)Object.assign(o,normSize(o.size));
  if("knots" in o)Object.assign(o,normKnots(o.knots));
  if("age" in o&&typeof ageLabel==="function")o.age=ageLabel(o.age);
  Object.assign(c,o);return o}

/* ---------- public overrides: edits and newly approved carpets ---------- */
/* take a piece off the public site; the object is kept in GONE so it can be put back */
function dropId(id){let o=null,i=C.findIndex(x=>x.id===id);
  if(i>-1){o=C.splice(i,1)[0];delete byId[id]}
  else{i=N.findIndex(x=>x.id===id);if(i>-1){o=N.splice(i,1)[0];delete nById[id]}}
  if(!o)return null;GONE[id]=o;
  IDXOLD=true;
  try{const key=(o.kind?"n":"c")+":"+id,j=SEL.indexOf(key);if(j>-1){SEL.splice(j,1);saveSel()}}catch(_){}
  return o}
function undropId(id){const o=GONE[id];if(!o)return;delete GONE[id];
  if(o.kind){N.push(o);nById[id]=o}else{C.push(o);byId[id]=o}IDXOLD=true}
function applyOverrides(o){let n=0;
  Object.keys(o.edit||{}).forEach(id=>{const t=byId[id]||nById[id]||GONE[id];if(t){Object.assign(t,o.edit[id]);if(t.size)t.size=cmSize(t.size);n++}});
  (o.add||[]).forEach(c=>{if(!c||!c.id)return;c.size=cmSize(c.size);if(typeof GAL!=="undefined"&&GAL[c.id])Object.assign(c,GAL[c.id]);if(GONE[c.id]){GONE[c.id]=c;return}const i=C.findIndex(x=>x.id===c.id);if(i>-1){C[i]=c}else C.push(c);byId[c.id]=c;n++});
  (o.remove||[]).forEach(id=>{if(dropId(id))n++});
  IDXOLD=true;   // the site search rebuilds its index
  return n}
const curHash=()=>(location.hash||"#home").slice(1);
/* OVRBASE = fingerprint of the overrides.json this page is holding. A save is refused when the file on GitHub is no longer that one
   (7 Dec 2026: a page left open since the night before signed in again and its save took 7 carpets and a day of edits off the site). */
let OVRBASE="";
const ovrApi=async t=>{const r=await fetch("https://api.github.com/repos/"+REPO+"/contents/data/overrides.json?ref="+BR+"&t="+Date.now(),{headers:{Authorization:"Bearer "+t,Accept:"application/vnd.github.raw"},cache:"no-store"});return r.ok?await r.text():null};
const ovrFp=t=>fp(String(t).replace(/\s+$/,""));
async function loadOverrides(){
  try{let tx=null;const tk=LS.get(TKEY);
    if(tk){try{tx=await ovrApi(tk)}catch(_){}}   // a staff device reads GitHub itself; the public copy lags about a minute
    if(tx===null){const r=await fetch("data/overrides.json?t="+Date.now(),{cache:"no-store"});if(!r.ok)return;tx=await r.text()}
    OVRBASE=ovrFp(tx);const o=JSON.parse(tx);OVR={v:1,edit:o.edit||{},add:o.add||[],remove:o.remove||[]};
    const h=curHash(),was=app.innerHTML;
    if(applyOverrides(OVR)&&(h==="home"||h==="carpets"||h==="collection"||h.startsWith("carpet-")||h.startsWith("item-")||h.startsWith("search-")||OVR.remove.some(id=>h==="item-"+id||was.includes("carpet-"+id+'"')||was.includes("item-"+id+'"'))))route()}catch(_){}}

/* ---------- session ---------- */
/* one-time fix of hidden carpets: ages become periods ("c. 1940s"), saved on the next login with a key */
const NUMW={twenty:20,thirty:30,forty:40,fifty:50,sixty:60,seventy:70,eighty:80,ninety:90,"a hundred":100,"one hundred":100,"a hundred and twenty":120,"one hundred and twenty":120,"a hundred and fifty":150};
let MIG=0;
function migrateAges(){let n=0;
  const fixStory=o=>{if(!o||!Array.isArray(o.story))return;o.story=o.story.map(p=>{let q=p.replace(/\bAge:\s*([^.]*)\./gi,(m,x)=>{const l=ageLabel(x);return l!==x.trim()?"Period: "+l+".":m});
      q=q.replace(/\b(?:about|around|some|nearly|over|~)?\s*(\d+|a hundred and twenty|one hundred and twenty|a hundred and fifty|a hundred|one hundred|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+years\s+(old|ago)\b/gi,(m,num,k)=>{
        const y=/^\d+$/.test(num)?+num:NUMW[num.toLowerCase()];if(!y)return m;const l=ageLabel(String(y)).replace("Antique · ","");return k.toLowerCase()==="ago"?"in the "+l.replace("c. ",""):"from around the "+l.replace("c. ","")});
      if(q!==p)n++;return q})};
  const fix=o=>{if(o&&o.age){const v=ageLabel(o.age);if(v!==o.age){o.age=v;n++}}};
  (ADM.check||[]).forEach(e=>{fix(e.c);fixStory(e.c)});(ADM.nospec||[]).forEach(e=>{fix(e.spec);fixStory(e.meta)});
  return n}
/* ---------- Dad's words about each carpet (from his voice notes) ----------
   Kept in their own encrypted file, data/dad.enc ({id: text}, same key as admin.enc), so that saving
   other staff data from an old open tab can never wipe them. One line per voice note
   ("ویس ۱: …", "ویس ۲: …", "ویس ۳: …"), then anything typed by hand. Saving merges with the latest
   copy on GitHub: only the carpets changed in this session are written over it. */
const DADENC="data/dad.enc",DADFILE="data/dad-words.json";
let DAD={},DAD0={},DADOK=false,DADIMP=false,DRAFTDAD=null;
/* photos Dad first read in voice note 2: an unlabelled first line there is voice 2, not voice 1 */
const V2FIRST=["0202","1069","1070","1073","1074","1075","1079","1082","1083","1085","1087","1088","1091","1093","1094","1101","1107","1108","1119","1120","1208","1211"];
const dkey=s=>String(s||"").replace(/[^\p{L}\p{N}]+/gu,"");
const dsplit=t=>String(t||"").split(/\n+|\s+\|\s+/).map(x=>x.trim()).filter(Boolean);
const dbody=l=>l.replace(/^ویس\s*[۰-۹0-9]+[^:]*:\s*/,"");
function dadOf(id){if(DAD[id]!==undefined)return DAD[id];if(!ADM)return"";
  const e=(ADM.pubcheck||[]).find(x=>x.id===id)||(ADM.check||[]).find(x=>x.id===id)||(ADM.nospec||[]).find(x=>x.id===id);return e&&e.fa||""}
/* what this session changed: {id: text} ("" = cleared) */
const dadDiff=()=>{const d={};new Set(Object.keys(DAD0).concat(Object.keys(DAD))).forEach(id=>{if(DAD[id]!==DAD0[id])d[id]=DAD[id]===undefined?"":DAD[id]});return d};
function seedDad(){(ADM.pubcheck||[]).concat(ADM.check||[]).forEach(e=>{if(e.fa&&DAD[e.id]===undefined)DAD[e.id]=e.fa})}
/* old "first reading | ویس ۳: …" strings become one labelled line per voice */
function tidyDad(){Object.keys(DAD).forEach(id=>{const cur=String(DAD[id]||"");if(!/\s\|\s/.test(cur))return;
    DAD[id]=dsplit(cur).map((l,k)=>k||/^ویس/.test(l)?l:(V2FIRST.includes(id)?"ویس ۲: ":"ویس ۱: ")+l).join("\n")})}
/* put the voice lines from an import first, in order, and keep any other line already there (typed by hand) */
function mergeDad(id,lines,rep){const cur=String(DAD[id]||""),known=lines.map(l=>dkey(l[1]));
  const extra=dsplit(cur).filter(l=>{if(rep&&lines.some(n=>l.startsWith(n[0]+":")))return false;const k=dkey(dbody(l));return k&&!known.some(x=>x===k||(Math.min(x.length,k.length)>15&&(x.includes(k)||k.includes(x))))});
  DAD[id]=lines.map(l=>l[0]+": "+l[1]).concat(extra).join("\n")}
/* data/dad-words.json is how new voice notes arrive: it is merged in at sign-in and deleted once saved.
   "replace":true in it drops older lines that carry the same voice label. */
async function importDad(){try{const r=await fetch(DADFILE+"?t="+Date.now(),{cache:"no-store"});if(!r.ok)return;
    const j=await r.json();if(!j||j.v!==2||!j.items)return;DADIMP=true;
    Object.entries(j.items).forEach(([id,lines])=>{if(Array.isArray(lines)&&lines.length)mergeDad(id,lines,j.replace===true)})}catch(_){}}
/* once per sign-in: load the words, bring over anything still kept the old way (inside admin.enc), tidy, take in a waiting import.
   Returns how many carpets' words now differ from the saved file. */
async function syncDad(){DAD={};DAD0={};DADOK=false;
  try{const r=await fetch(DADENC+"?t="+Date.now(),{cache:"no-store"});
    if(r.ok){DAD=await decrypt(KEY,await r.text())||{};DADOK=true}else if(r.status===404)DADOK=true}catch(_){}
  if(!DADOK){DAD={};return 0}
  DAD0=Object.assign({},DAD);
  if(DRAFTDAD){Object.assign(DAD,DRAFTDAD);DRAFTDAD=null}
  if(ADM.dad){Object.keys(ADM.dad).forEach(id=>{if(DAD[id]===undefined)DAD[id]=ADM.dad[id]});delete ADM.dad;MIG++}
  seedDad();tidyDad();await importDad();return Object.keys(dadDiff()).length}
/* data/spec-inbox.json is how new photos reach Needs spec: {"v":1,"items":[{"id":"s0651","file":"IMG_0651.HEIC","src":"…"}]}.
   At sign-in each item whose id is not already a staff or public carpet joins Needs spec; the file is deleted once admin.enc is saved.
   Its photo must already be in img/<id>-list.webp. */
const SPECFILE="data/spec-inbox.json";let SPECIMP=false;
async function importSpec(){try{const r=await fetch(SPECFILE+"?t="+Date.now(),{cache:"no-store"});if(!r.ok)return 0;
    const j=await r.json();if(!j||j.v!==1||!Array.isArray(j.items))return 0;SPECIMP=true;ADM.nospec=ADM.nospec||[];
    const have=new Set(ADM.nospec.concat(ADM.check||[],ADM.pubcheck||[]).map(e=>e.id).concat(C.map(c=>c.id),Object.keys(GONE)));let n=0;
    j.items.forEach(x=>{if(!x||!x.id||have.has(x.id))return;have.add(x.id);ADM.nospec.push({id:x.id,file:x.file||x.id,src:x.src||"",meta:{},spec:{}});n++});return n}catch(_){return 0}}
/* data/spec-fill.json is how specs taken from Dad's voice notes reach the panel:
   {"v":1,"items":[{"id":"s0652","to":"one"|"check","spec":{type,size,knots,…},"meta":{en,nq,mean},"fa":"Dad's words","flags":["…"]}]}.
   At sign-in each item still in Needs spec becomes a carpet: "one" is published (it then shows under One picture),
   "check" goes to Needs check with its flags. An item whose carpet already left Needs spec is a correction: its spec fields
   (and flags, names, story) are written over the Needs check entry or the live carpet, and "to":"one" publishes a Needs check entry.
   The file is deleted once admin.enc is saved. Origin is never set here; Pile and Warp only when Dad said them in a voice note,
   and a correction never writes over a Pile or Warp that is already filled in. */
const FILLFILE="data/spec-fill.json";let FILLIMP=false;
async function importFill(){try{const r=await fetch(FILLFILE+"?t="+Date.now(),{cache:"no-store"});if(!r.ok)return 0;
    const j=await r.json();if(!j||j.v!==1||!Array.isArray(j.items))return 0;FILLIMP=true;ADM.nospec=ADM.nospec||[];ADM.check=ADM.check||[];let n=0;
    for(const x of j.items){if(!x)continue;const e=ADM.nospec.find(y=>y.id===x.id);
      if(!e){ /* a correction to a carpet that already left Needs spec: it is in Needs check, or live */
        const fx=Object.assign({},x.spec||{}),mt=x.meta||{};delete fx.origin;
        const he=ADM.check.find(y=>y.id===x.id),pub=he?null:C.find(y=>y.id===x.id),tg=he?he.c:pub;
        ["pile","warp"].forEach(k=>{if(k in fx&&tg&&String(tg[k]||"").trim())delete fx[k]});   /* Dad's pile and warp only fill an empty box, never over what was typed */
        if(he){applySpec(he.c,fx);["en","nq","mean"].forEach(k=>{if(mt[k])he.c[k]=mt[k]});if(mt.story)he.c.story=[mt.story];if(Array.isArray(x.flags))he.flags=x.flags;
          if(x.to==="one"){he.c.notes=he.c.notes||"";OVR.add=(OVR.add||[]).filter(y=>y.id!==x.id);OVR.add.push(he.c);ADM.check=ADM.check.filter(y=>y!==he);applyOverrides({add:[he.c]})}
          n++}
        else if(pub&&(Object.keys(fx).length||mt.story)){const o=applySpec(pub,fx);if(mt.story){o.story=[mt.story];pub.story=o.story}OVR.edit[x.id]=Object.assign(OVR.edit[x.id]||{},o);n++}
        continue}
      const vals=Object.assign({},x.spec||{},x.meta||{});delete vals.origin;if(!String(vals.en||"").trim())continue;
      const c=await specToCarpet(e,vals);if(pdfNo(e.id))c.ref=pdfNo(e.id);
      ADM.nospec=ADM.nospec.filter(y=>y!==e);
      if(x.to==="one"){if(!(OVR.add||[]).some(y=>y.id===c.id)){OVR.add=OVR.add||[];OVR.add.push(c);applyOverrides({add:[c]})}}   // already live: only leaves Needs spec
      else{ADM.check.push({id:e.id,file:e.file,c,flags:Array.isArray(x.flags)?x.flags:[],fa:x.fa||e.fa||""});if(!C.some(y=>y.id===e.id))byId[e.id]=c}
      if(x.fa&&DADOK&&DAD[e.id]===undefined)DAD[e.id]=x.fa;
      n++}
    return n}catch(_){return 0}}
async function ghGet(path,token){
  const g=await fetch("https://api.github.com/repos/"+REPO+"/contents/"+path+"?ref="+BR+"&t="+Date.now(),{headers:{Authorization:"Bearer "+token,Accept:"application/vnd.github+json"},cache:"no-store"});
  if(g.status===404)return{sha:undefined,text:null};if(g.status===401||g.status===403)throw new Error("auth");if(!g.ok)throw new Error("load "+g.status);
  const j=await g.json();return{sha:j.sha,text:j.content?new TextDecoder().decode(unb64(j.content)):null}}
async function saveDad(token){for(let k=0;;k++){
    const r=await ghGet(DADENC,token),R=r.text?await decrypt(KEY,r.text):{},M=Object.assign({},R,dadDiff());
    const p=await fetch("https://api.github.com/repos/"+REPO+"/contents/"+DADENC,{method:"PUT",headers:{Authorization:"Bearer "+token,Accept:"application/vnd.github+json"},
      body:JSON.stringify({message:"Staff area: update "+DADENC,content:b64(utf8(await encrypt(KEY,M))),branch:BR,sha:r.sha})});
    if(p.ok){DAD=M;DAD0=Object.assign({},M);return}
    if(p.status===401||p.status===403||p.status===404)throw new Error("auth");
    if(!((p.status===409||p.status===422)&&!k))throw new Error("save "+p.status)}}   // 409/422: someone saved in between, so merge again once
async function ghDel(path,token,msg){const u="https://api.github.com/repos/"+REPO+"/contents/"+path,H={Authorization:"Bearer "+token,Accept:"application/vnd.github+json"};
  const g=await fetch(u+"?ref="+BR+"&t="+Date.now(),{headers:H,cache:"no-store"});if(!g.ok)return;
  await fetch(u,{method:"DELETE",headers:H,body:JSON.stringify({message:msg||"Staff area: Dad's notes moved into the encrypted staff file",sha:(await g.json()).sha,branch:BR})})}
/* BASE = fingerprint of the admin.enc this page loaded. A draft kept on the device is only used if it was made from
   that same copy, and a save is refused if someone else saved since: an old tab or an old device can no longer
   overwrite newer work (on 2 Dec 2026 a months-old draft wiped 14 public carpets and 45 Needs spec photos). */
let BASE="";const fp=t=>{let h=5381;for(let i=0;i<t.length;i++)h=(h*33^t.charCodeAt(i))>>>0;return t.length+"."+h.toString(36)};
async function encText(){const t=LS.get(TKEY);   // with a key, read straight from GitHub: the public copy can lag a minute after a save
  if(t){try{const r=await fetch("https://api.github.com/repos/"+REPO+"/contents/data/admin.enc?ref="+BR+"&t="+Date.now(),{headers:{Authorization:"Bearer "+t,Accept:"application/vnd.github.raw"},cache:"no-store"});if(r.ok)return (await r.text()).replace(/\s+$/,"")}catch(_){}}
  const r=await fetch("data/admin.enc?t="+Date.now(),{cache:"no-store"});if(!r.ok)throw new Error("net");return (await r.text()).replace(/\s+$/,"")}
/* 14 Dec 2026, Shayan: "Fuzz" is written "Wool" everywhere, and a silk-field (kaf-abrisham) pile is written "Wool & silk". Fixes the hidden carpets at sign-in. */
function woolWord(s){s=String(s||"");if(!s.trim())return s;if(/kaf.?abrisham|silk field/i.test(s))return "Wool & silk";if(!/fuzz/i.test(s))return s;
  let t=s.replace(/Fuzz/g,"Wool").replace(/fuzz/gi,"wool");if(t.includes("%"))return t;
  const p=t.split(/\s*(?:,|&|\band\b)\s*/i).filter(Boolean),o=[];p.forEach(x=>{if(!o.some(y=>y.toLowerCase()===x.toLowerCase()))o.push(x)});
  return o.length===p.length?t:o.length===1?o[0]:o.slice(0,-1).join(", ")+" & "+o[o.length-1]}
function migrateWool(){let n=0;const fix=c=>{if(!c)return;["pile","warp"].forEach(k=>{if(typeof c[k]==="string"){const v=woolWord(c[k]);if(v!==c[k]){c[k]=v;n++}}})};
  (ADM.check||[]).forEach(e=>fix(e.c));(ADM.pubcheck||[]).forEach(e=>fix(e.c));(ADM.nospec||[]).forEach(e=>fix(e.spec));return n}
function setAdm(a){ADM=a;MIG+=migrateAges();MIG+=migrateWool();(ADM.check||[]).forEach(e=>{if(e.c){e.c.size=cmSize(e.c.size);if(!C.some(x=>x.id===e.id))byId[e.id]=e.c}})}
/* the two of us, pinned to the top right of the admin panel for as long as it is open; slides in after a fresh sign-in */
let HIANIM=false;
function nkHiOff(){const i=$("#nkHi");if(i)i.remove();document.documentElement.style.removeProperty("--nkhi")}
function nkHiPlace(i){const hd=$("header.site"),top=hd?hd.offsetTop+hd.offsetHeight:0;i.style.top=top+"px";
  document.documentElement.style.setProperty("--nkhi",Math.round(i.getBoundingClientRect().width+10)+"px")}
function nkHi(){if(curHash()!=="admin"||!ADM){nkHiOff();return}
  let i=$("#nkHi");if(i){nkHiPlace(i);return}
  const slide=HIANIM;HIANIM=false;i=new Image();i.id="nkHi";i.alt="";
  i.onload=()=>{if(curHash()!=="admin"||$("#nkHi"))return;
    i.style.cssText="position:absolute;right:0;height:min(170px,28vw);width:auto;z-index:40;pointer-events:none;-webkit-mask-image:linear-gradient(#000 80%,transparent);mask-image:linear-gradient(#000 80%,transparent)"+(slide?";transform:translateX(105%);transition:transform .65s cubic-bezier(.2,.8,.2,1)":"");
    document.body.appendChild(i);nkHiPlace(i);
    if(slide)requestAnimationFrame(()=>requestAnimationFrame(()=>{i.style.transform="translateX(0)"}))};
  i.src="img/staff-hi.webp?v=1"}
addEventListener("hashchange",()=>{if(curHash()!=="admin")nkHiOff()});
addEventListener("resize",()=>{const i=$("#nkHi");if(i)nkHiPlace(i)});
async function login(u,p){const raw=await deriveKey(u,p);
  const tx=await encText();const a=await decrypt(raw,tx);BASE=fp(tx);LS.del(DKEY);KEY=raw;USER=u;setAdm(a);LS.set(SKEY,JSON.stringify({u,k:b64(raw)}));HIANIM=true;onIn()}
async function resume(){const s=LS.get(SKEY);if(!s)return;
  try{const o=JSON.parse(s);const raw=unb64(o.k);
    const tx=await encText();const a=await decrypt(raw,tx);
    KEY=raw;USER=o.u;setAdm(a);BASE=fp(tx);
    const d=LS.get(DKEY);if(d){try{const j=JSON.parse(d);if(j.base!==BASE||(j.obase||"")!==OVRBASE){LS.del(DKEY);MSG="تغییرات قدیمیِ ذخیره‌شده روی این دستگاه کنار گذاشته شد، چون سایت بعد از آن به‌روز شده است."}else if(j.adm&&j.ovr){setAdm(j.adm);DRAFTDAD=j.dad||null;OVR=j.ovr;OVR.remove=OVR.remove||[];Object.keys(GONE).forEach(id=>{if(!OVR.remove.includes(id))undropId(id)});applyOverrides(OVR);DIRTY=true}}catch(_){}}
    onIn()}catch(_){LS.del(SKEY)}}
function logout(){LS.del(SKEY);location.hash="home";location.reload()}
async function onIn(){farsiOn();
  { /* this page may be holding an old overrides.json (opened long ago, signed in again): load the page afresh before anything is saved */
    const tk0=LS.get(TKEY);if(tk0&&OVRBASE){try{const oc=await ovrApi(tk0);
      if(oc!==null&&ovrFp(oc)!==OVRBASE){if(!sessionStorage.getItem("nk_ovr_reload")){sessionStorage.setItem("nk_ovr_reload","1");location.reload();return}}
      else sessionStorage.removeItem("nk_ovr_reload")}catch(_){}}}
  let dn=0;try{dn=await syncDad()}catch(_){}
  const sn=await importSpec();const fn=await importFill();
  const tk=LS.get(TKEY);
  if(MIG||dn||sn||fn){MIG=0;DIRTY=true;if(tk)publish().then(ok=>{if(ok)MSG=fn?fn+" فرش با مشخصاتِ ویس بابا از «نیاز به مشخصات» منتقل و ذخیره شد.":sn?sn+" عکس تازه به «نیاز به مشخصات» اضافه و ذخیره شد.":"اطلاعات پنهان (از جمله صحبت‌های بابا) به‌روز و ذخیره شد.";if(curHash()==="admin")rerender()})}
  else if(DADIMP&&tk){DADIMP=false;try{await ghDel(DADFILE,tk)}catch(_){}}
  if(FILLIMP&&tk&&!(MIG||dn||sn||fn)){FILLIMP=false;try{await ghDel(FILLFILE,tk,"Staff area: specs from Dad's voice note taken in")}catch(_){}}
  if(SPECIMP&&tk&&!(MIG||dn||sn||fn)){SPECIMP=false;try{await ghDel(SPECFILE,tk,"Staff area: new photos taken into Needs spec")}catch(_){}}
  if(!DADOK)MSG="صحبت‌های بابا بارگذاری نشد. صفحه را دوباره باز کنید.";
  const nav=$("#nav");if(nav&&!$("#nkPanel")){nav.insertAdjacentHTML("beforeend",'<a href="#admin" data-r="admin" id="nkPanel">پنل مدیریت</a><a href="#home" id="nkOut">خروج</a>');$("#nkOut").onclick=e=>{e.preventDefault();logout()}}
  const hr=$("#hdr .hright");if(hr&&!$("#nkOutH")){hr.insertAdjacentHTML("afterbegin",'<a href="#home" id="nkOutH" class="nk-out">خروج</a>');$("#nkOutH").onclick=e=>{e.preventDefault();logout()}}
  const sl=$("#nkStaff");if(sl)sl.textContent="پنل مدیریت",sl.href="#admin";
  READY=true;IDXOLD=true;const h=curHash();if(h==="login")location.hash="admin";else route()}

/* ---------- publish ---------- */
async function gh(path,token,body){
  const u="https://api.github.com/repos/"+REPO+"/contents/"+path;
  const H={Authorization:"Bearer "+token,Accept:"application/vnd.github+json"};
  let sha;const g=await fetch(u+"?ref="+BR+"&t="+Date.now(),{headers:H,cache:"no-store"});
  if(g.status===401||g.status===403)throw new Error("auth");
  if(g.ok)sha=(await g.json()).sha;
  const p=await fetch(u,{method:"PUT",headers:H,body:JSON.stringify({message:"Staff area: update "+path,content:body,branch:BR,sha})});
  if(p.status===401||p.status===403||p.status===404)throw new Error("auth");
  if(!p.ok)throw new Error("save "+p.status)}
/* one save at a time: a second one waits, otherwise it would take the first for someone else's save and be refused */
let PUBQ=Promise.resolve();
const publish=()=>PUBQ=PUBQ.then(publishNow,publishNow);
async function publishNow(){
  LS.set(DKEY,JSON.stringify({base:BASE,obase:OVRBASE,adm:ADM,ovr:OVR,dad:dadDiff()}));DIRTY=true;
  const t=LS.get(TKEY);
  if(!t){MSG="روی همین دستگاه ذخیره شد. برای انتشار روی سایت، کلید GitHub را در بالای همین صفحه وارد کنید.";return false}
  try{MSG="در حال انتشار…";paintMsg();
    const cur=await fetch("https://api.github.com/repos/"+REPO+"/contents/data/admin.enc?ref="+BR+"&t="+Date.now(),{headers:{Authorization:"Bearer "+t,Accept:"application/vnd.github.raw"},cache:"no-store"});
    if(cur.ok&&fp((await cur.text()).replace(/\s+$/,""))!==BASE){LS.del(DKEY);DIRTY=false;MSG="کس دیگری در این فاصله ذخیره کرده است. صفحه را دوباره باز کنید (Reload) و آخرین تغییر را دوباره انجام دهید. چیزی روی سایت عوض نشد.";return false}
    const oc=await ovrApi(t);
    if(oc!==null&&ovrFp(oc)!==OVRBASE){LS.del(DKEY);DIRTY=false;MSG="فهرست فرش‌های سایت بعد از باز شدن این صفحه عوض شده است. صفحه را دوباره باز کنید (Reload) و آخرین تغییر را دوباره انجام دهید. چیزی روی سایت عوض نشد.";return false}
    const os=JSON.stringify(OVR);await gh("data/overrides.json",t,b64(utf8(os)));OVRBASE=ovrFp(os);
    if(DADOK&&Object.keys(dadDiff()).length)await saveDad(t);        // before admin.enc: the old copy inside it is only dropped once this is saved
    const enc=await encrypt(KEY,ADM);await gh("data/admin.enc",t,b64(utf8(enc)));BASE=fp(enc);
    if(DADIMP){DADIMP=false;try{await ghDel(DADFILE,t)}catch(_){}}
    if(SPECIMP){SPECIMP=false;try{await ghDel(SPECFILE,t,"Staff area: new photos taken into Needs spec")}catch(_){}}
    if(FILLIMP){FILLIMP=false;try{await ghDel(FILLFILE,t,"Staff area: specs from Dad's voice note taken in")}catch(_){}}
    LS.del(DKEY);DIRTY=false;MSG="منتشر شد. تا حدود یک دقیقهٔ دیگر روی سایت دیده می‌شود.";return true}
  catch(e){MSG=e.message==="auth"?"کلید GitHub پذیرفته نشد. کلید را دوباره وارد کنید. تغییرات روی این دستگاه نگه داشته شده است.":"انتشار انجام نشد ("+e.message+"). تغییرات روی این دستگاه نگه داشته شده؛ دوباره «انتشار» را بزنید.";return false}}
function paintMsg(){const m=$("#nkMsg");if(m){m.textContent=MSG;m.hidden=!MSG}}

/* ---------- turn a Needs spec entry into a public carpet ---------- */
const SHOPS=["Seirafian","Hekmatnejad","Habib","Haghighi","Dardashti","Mirzaei","Khajeh","Shahabpour","Sarraf","Daei","Mahdiee"];
function colourOf(t,cat){t=String(t||"").toLowerCase();if(cat==="Pictorials")return"Pictorial";
  const R=[["Red",/red|laki|lacquer|crimson|lāki|قرمز|لاکی/],["Navy",/navy|sorme|سرمه/],["Ivory",/ivory|cream|beige|kerem|کرم|شیری/],["Green",/green|سبز/],["Blue",/blue|آبی/],["Gold",/gold|طلایی/],["Black",/black|مشکی/]];
  let best=null,at=1e9;R.forEach(([c,re])=>{const m=t.search(re);if(m>-1&&m<at){at=m;best=c}});return best||"Other"}
function catOf(c){const t=(c.type+" "+c.design).toLowerCase(),n=(String(c.size).match(/\d+/g)||[]).map(Number);
  if(/pictorial|tableau|تابلو/.test(t))return"Pictorials";
  if(n.length===2&&c.area>=4&&Math.abs(n[0]-n[1])/Math.max(n[0],n[1])<.1)return"Square";
  return c.area>=4?"Carpets":"Rugs"}
function autoStory(c){const k=String(c.knots||"").match(/^(\d+)\s*×\s*(\d+)/),a=[];
  a.push(`${c.en} is a hand-knotted ${String(c.type||"carpet").toLowerCase()} from Isfahan${c.size?", "+c.size:""}.`);
  if(c.design)a.push(`The design is ${c.design}.`);
  if(c.weaver)a.push(`It was woven by ${c.weaver}.`);
  if(k)a.push(`It carries ${k[1]} by ${k[2]} knots in every square centimetre.`);
  if(c.material)a.push(`Material: ${c.material}.`);
  return[a.join(" ")]}
function picSize(src){return new Promise(r=>{const i=new Image();i.onload=()=>r([i.naturalWidth,i.naturalHeight]);i.onerror=()=>r([428,760]);i.src=src})}
async function specToCarpet(e,vals){const c={id:e.id,ref:e.id.replace(/^s(?=\d)/,"").toUpperCase(),lo:1,antique:false,featured:0,details:null};
  FIELDS.forEach(([k])=>c[k]="");applySpec(c,vals);
  PUBF.forEach(([k])=>c[k]=String(vals[k]||"").trim());
  const st=String(vals.story||"").trim();c.story=st?st.split(/\n\s*\n/).map(x=>x.replace(/\s+/g," ").trim()).filter(Boolean):autoStory(c);
  c.cat=catOf(c);c.colour=colourOf(c.colors,c.cat);
  const w=(c.weaver+" "+c.designer).toLowerCase();c.shop=SHOPS.find(x=>w.includes(x.toLowerCase()))||"Unrecorded";
  if(/antique|عتیقه|قدیمی/i.test(c.age))c.antique=true;
  [c.w,c.h]=await picSize("img/"+e.id+"-list.webp");delete c.details;return c}

/* ---------- pages ---------- */
const CSS=`
.nk-ed{position:absolute;z-index:3;top:8px;inset-inline-start:8px;font:600 .82rem/1 "Vazirmatn",Tahoma,sans-serif;padding:9px 14px;border:0;border-radius:4px;background:#0D593E;color:#fff;cursor:pointer;box-shadow:0 1px 6px rgba(0,0,0,.25)}
@media(max-width:560px){#nkOutH{display:none}.nk-ed{padding:7px 10px;font-size:.75rem}}
.nka-form select{font:16px inherit;padding:7px 9px;border:1px solid rgba(0,0,0,.25);border-radius:4px;background:#fff;width:100%;min-width:0;color:inherit}.nka-form .nk-sold{order:-1}
.nk-ed:hover{background:#0a4630}.nk-ed.big{position:static;justify-self:start;font-size:.95rem;padding:11px 20px;box-shadow:none}
#nkEd{width:min(860px,calc(100vw - 20px));max-width:none;max-height:calc(100dvh - 24px);overflow:auto;overscroll-behavior:contain;border:0;border-radius:8px;padding:0 18px 18px;background:#fbf8f3;color:#1a1714;box-sizing:border-box}
#nkEd::backdrop{background:rgba(20,17,15,.55)}
.nk-edh{position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:12px;background:#fbf8f3;padding:12px 0;margin-bottom:12px;border-bottom:1px solid rgba(0,0,0,.14)}
.nk-edh>div{flex:1 1 auto;min-width:0}.nk-edh img{width:46px;height:58px;object-fit:cover;flex:none}.nk-edh h3{margin:0;font-size:1.1rem}.nk-edh code{font-size:.8rem;opacity:.7}
.nk-edm{background:#fbefd4;padding:10px 14px;border-radius:6px;margin:0 0 12px}
#nkEd .nka-act{position:sticky;bottom:-18px;background:#fbf8f3;padding:10px 0 14px}
#nkToast{position:fixed;z-index:90;bottom:18px;left:50%;transform:translateX(-50%);margin:0;max-width:calc(100vw - 32px);background:#0D593E;color:#fff;padding:12px 18px;border-radius:6px;font:500 .95rem/1.6 "Vazirmatn",Tahoma,sans-serif;box-shadow:0 4px 20px rgba(0,0,0,.3)}
.nka{padding:clamp(28px,5vw,64px) 0}.nka h1{margin:0 0 6px}.nka .sub{color:var(--muted,#766);margin:0 0 22px}
.nka-tabs{display:flex;flex-wrap:wrap;gap:8px;border-bottom:1px solid rgba(0,0,0,.14);margin-bottom:22px}
.nka-tabs button{font:inherit;background:none;border:0;border-bottom:2px solid transparent;padding:10px 14px;cursor:pointer;color:inherit;opacity:.65}
.nka-tabs button[aria-selected=true]{opacity:1;border-bottom-color:currentColor;font-weight:600}
.nka-tabs b{font-weight:600;margin-inline-start:6px;opacity:.7}.nka-tabs small{display:block;font-size:.72rem;opacity:.7;letter-spacing:.04em}
.nka-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:rgba(0,0,0,.04);padding:12px 14px;border-radius:6px;margin-bottom:18px;font-size:.92rem}
.nka-bar input{font:inherit;padding:7px 10px;border:1px solid rgba(0,0,0,.25);border-radius:4px;min-width:0;flex:1 1 220px;background:#fff;direction:ltr}
.nka-btn{font:inherit;font-weight:600;padding:8px 16px;border:1px solid #1a1714;background:#1a1714;color:#fff;border-radius:4px;cursor:pointer}
.nka-btn.g{background:none;color:inherit}.nka-btn.nk-ok{background:#2e6b45;border-color:#2e6b45;color:#fff}
.nka-act>.nka-btn{flex:none;white-space:nowrap}.nka-act>.nka-hint{flex:1 1 100%}.nka-btn:disabled{opacity:.5}
#nkMsg{background:#fbefd4;padding:10px 14px;border-radius:6px;margin-bottom:18px}
.nka-one{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:18px}
.nka-one a{display:grid;gap:6px;text-decoration:none;color:inherit;font-size:.9rem}.nka-one img{width:100%;height:210px;object-fit:contain;background:#fff}
.nka-top h3.nka-no{font-size:1.5rem;font-weight:700;color:#0D593E;font-family:inherit;letter-spacing:.02em}
.nka-badge{display:inline-block;font-size:.72rem;font-weight:600;background:#fbefd4;color:#8a5a00;padding:2px 8px;border-radius:3px}
.nka-badge.nk-ok{background:#e3efe6;color:#2e6b45}.nka-badge.pub{background:#e6e9f1;color:#2f3a63}
.nka-row{display:grid;grid-template-columns:150px minmax(0,1fr);gap:18px;border:1px solid rgba(0,0,0,.14);border-inline-start:4px solid #c8962d;border-radius:6px;padding:14px;margin-bottom:14px;background:rgba(255,255,255,.5)}
.nka-row.nka-done{border-inline-start-color:#2e6b45}.nka-row>img{width:150px;height:auto;max-height:230px;object-fit:contain;background:#fff}
.nka-top{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:baseline;margin-bottom:8px}.nka-top h3{margin:0;font-size:1.15rem}.nka-top code{font-size:.82rem;opacity:.7;direction:ltr}
.nka-flags{background:#fbefd4;border-radius:4px;padding:8px 12px;margin:0 0 10px;list-style:none;display:grid;gap:4px;font-size:.9rem;direction:ltr;text-align:left}
.nka-fa{background:rgba(0,0,0,.04);border-radius:4px;padding:8px 12px;margin:0 0 10px;line-height:1.9;font-size:.92rem;white-space:pre-line}.nka-fa.dad{margin:10px 0 0}.nka-fa.none{opacity:.55}
.nka-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px 12px}
.nka-form label{display:grid;gap:3px;font-size:.8rem;opacity:.85}.nka-form input{font:16px inherit;padding:7px 9px;border:1px solid rgba(0,0,0,.25);border-radius:4px;background:#fff;min-width:0;width:100%;direction:ltr;text-align:left}
.nka-wide{grid-column:1/-1}.nka-form textarea{font:16px inherit;padding:7px 9px;border:1px solid rgba(0,0,0,.25);border-radius:4px;background:#fff;width:100%;min-width:0;direction:ltr;text-align:left;resize:vertical}.nka-hint{font-size:.78rem;opacity:.7}
.nka-act{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:4px}
.nk-out{font-size:.8rem;font-weight:600;padding:5px 12px;border:1px solid currentColor;border-radius:4px;text-decoration:none;color:inherit;white-space:nowrap}
.nka-srch{display:flex;gap:10px;align-items:center;margin:0 0 16px}.nka-srch input{font:16px inherit;flex:1 1 auto;min-width:0;padding:10px 12px;border:1px solid rgba(0,0,0,.3);border-radius:4px;background:#fff}
.nka-srch span{font-size:.85rem;opacity:.7;white-space:nowrap}
.nka-qx{display:flex;flex-wrap:wrap;gap:8px;margin:-8px 0 16px}.nka-qx:empty{display:none}.nka-qx button{font:inherit;font-size:.9rem;padding:7px 12px;border:1px solid #0D593E;border-radius:4px;background:#fff;color:#0D593E;cursor:pointer}.nka-qx span{font-size:.9rem;opacity:.75}
.nka-item{display:grid;grid-template-columns:64px minmax(0,1fr);gap:14px;align-items:start;border:1px solid rgba(0,0,0,.14);border-radius:6px;padding:10px 12px;margin-bottom:8px;background:rgba(255,255,255,.5)}
.nka-item>img{width:64px;height:86px;object-fit:contain;background:#fff}.nka-item .nka-top{margin:0;align-items:center}.nka-item .nka-top h3{font-size:1.02rem}
.nka-item .sp{flex:1 1 auto}.nka-item .nka-edit{margin-top:10px}.nka-item.gone{opacity:.75;border-style:dashed}
.nka-btn.sm{padding:5px 12px;font-size:.85rem}.nka-btn.rm{background:none;color:#9a2f22;border-color:#9a2f22}.nka-btn.rm.sure{background:#9a2f22;color:#fff}
.nka-h2{margin:28px 0 10px;font-size:1.1rem}
.nks-win{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 6px}.nks-win button{font:inherit;padding:7px 14px;border:1px solid #0D593E;border-radius:4px;background:#fff;color:#0D593E;cursor:pointer}.nks-win button[aria-pressed=true]{background:#0D593E;color:#fff}
.nks .nka-h2{margin-top:34px;font-size:1.25rem}.nks .nka-h2 small{font-size:.75rem;font-weight:400;opacity:.6;margin-inline-start:8px}.nks,.nks .sub,.nks li,.nks p{text-align:left}
.nks-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:14px 0 18px}
.nks-cards>div{border:1px solid rgba(0,0,0,.14);border-radius:6px;padding:14px 16px;background:rgba(255,255,255,.6);display:grid;gap:2px}
.nks-cards b{font-size:1.9rem;font-weight:600;color:#0D593E;line-height:1.3}.nks-cards span{font-size:.95rem}
.nks-bars{display:flex;align-items:flex-end;gap:2px;height:120px;border-bottom:1px solid rgba(0,0,0,.2);padding-top:6px}
.nks-bars i{flex:1 1 0;min-width:1px;background:#0D593E;border-radius:2px 2px 0 0;opacity:.85}.nks-bars i:hover{opacity:1}
.nks-axis{display:flex;justify-content:space-between;gap:10px;font-size:.78rem;opacity:.7;margin:4px 0 20px}
.nks-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:16px;align-items:start}
.nks-box{border:1px solid rgba(0,0,0,.14);border-radius:6px;padding:12px 14px;background:rgba(255,255,255,.6);min-width:0;overflow-x:auto}.nks-box h4{margin:0 0 8px;font-size:1rem}
.nks-t{width:100%;border-collapse:collapse;font-size:.9rem}.nks-t th{font-weight:600;font-size:.76rem;opacity:.65;text-align:start;padding:4px 6px;border-bottom:1px solid rgba(0,0,0,.14);white-space:nowrap}
.nks-t td{padding:6px;border-bottom:1px solid rgba(0,0,0,.07);white-space:nowrap}.nks-t td.k{white-space:normal;word-break:break-word;width:99%}.nks-t tr:last-child td{border-bottom:0}.nks-t a{color:#0D593E}
.nks-none{opacity:.65;margin:6px 0;font-size:.9rem}.nks-warn{background:#fbefd4;padding:10px 14px;border-radius:6px;margin:8px 0 14px;font-size:.92rem}
.nks-notes{margin:28px 0 0;padding-inline-start:20px;font-size:.85rem;opacity:.75;line-height:1.9}
.nkl{max-width:420px;margin:0 auto;padding:clamp(40px,8vw,96px) 0;display:grid;gap:14px}.nkl label{display:grid;gap:4px;font-size:.85rem}
.nkl input{font:16px inherit;padding:10px 12px;border:1px solid rgba(0,0,0,.3);border-radius:4px;background:#fff}.nkl .err{color:#9a2f22;margin:0}
@media(max-width:560px){.nka-row{grid-template-columns:96px minmax(0,1fr);gap:12px}.nka-row>img{width:96px}}
html.fa body,html.fa button,html.fa input,html.fa select,html.fa textarea,html.fa h1,html.fa h2,html.fa h3,html.fa h4,html.fa .cap,html.fa .btn,html.fa nav.main a{font-family:"Vazirmatn",Tahoma,sans-serif!important;letter-spacing:0!important;font-style:normal!important}
html.fa .cap,html.fa nav.main a,html.fa .btn{text-transform:none!important}
html.fa .name:has(+ .nq){display:none}html.fa .nq{text-align:start!important;font-size:1.25em!important;margin-top:0!important}
html.fa .frieze,html.fa .hunt,html.fa .anat,html.fa .stage,html.fa .vhead video,html.fa .hero{direction:ltr}
html.fa .frieze .cap-line{direction:rtl}
html.fa p,html.fa dd,html.fa li,html.fa .ref,html.fa .sz,html.fa .count,html.fa .crumb{unicode-bidi:plaintext}
html.fa .specs dd,html.fa .ref,html.fa .sz{text-align:right}
html.fa .story .text p,html.fa .prose p{direction:ltr;unicode-bidi:isolate;text-align:left}
html.fa .ref span,html.fa .sz span,html.fa .contact-line b{unicode-bidi:isolate;direction:ltr;display:inline-block}
`;
function loginPage(){return `<div class="in"><form class="nkl" id="nkLogin"><div><span class="cap muted">Staff</span><h1 style="margin:6px 0 0">Sign in</h1><p class="muted" style="margin:6px 0 0">ورود همکاران</p></div>
  <label>Username<input name="u" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>
  <label>Password<input name="p" type="password" autocomplete="current-password" required></label>
  <p class="err" id="nkErr" hidden>Wrong username or password.</p>
  <button class="nka-btn" type="submit">Sign in</button></form></div>`}
const NAMEF=[["en","نام (انگلیسی)","Name"],["nq","نام (فارسی)","Farsi name"]],DESCF=[["desc","توضیح کوتاه","Short description"]],XF=[["pile","پرز","Pile"],["warp","چله","Warp"],["origin","محل بافت","Origin"],["sold","وضعیت","Available or sold"]];
function formHTML(vals,id,fl){return `<form class="nka-form" data-id="${esc(id)}">${(fl||FIELDS).map(([k,fa,en])=>k==="sold"?`<label class="nk-sold">${fa} · ${en}<select name="sold"><option value="">موجود · Available</option><option value="sold"${isSold(vals)?" selected":""}>فروخته شد · Sold</option></select></label>`:`<label>${fa} · ${en}<input name="${k}" value="${esc(k==="knots"?knShort(vals[k]):vals[k]||"")}"${k==="size"?' placeholder="150 × 230"':k==="knots"?' placeholder="10 × 10"':""}></label>`).join("")}<div class="nka-act"></div></form>`}
/* the edit form of a piece that is on the site: same one in the panel and on the site itself */
const editHTML=(o,id)=>formHTML(o,id,o.kind?NAMEF.concat(DESCF,XF):NAMEF.concat(FIELDS)).replace('<div class="nka-act"></div>',()=>(o.kind||!DADOK?"":`<label class="nka-wide">صحبت بابا دربارهٔ این فرش<textarea name="dad" rows="${Math.max(4,dadOf(id).split("\n").length+2)}" dir="rtl" style="direction:rtl;text-align:right">${esc(dadOf(id))}</textarea></label>`)+'<div class="nka-act"><button class="nka-btn" type="submit" data-a="all">ذخیره و انتشار</button></div>');
function rowCheck(e,pub){const c=pub?byId[e.id]:e.c;if(!c)return"";
  return `<div class="nka-row" data-row="${esc(e.id)}" data-txt="${esc(dig(allTxt(c)+" "+norm(dadOf(e.id)))+" "+noTxt(e.id,e.file))}"><img src="img/${esc(e.id)}-list.webp?r=2" alt="" loading="lazy">
  <div><div class="nka-top">${pdfNo(e.id)?`<h3 class="nka-no" dir="ltr">${esc(pdfNo(e.id))}</h3>`:""}<h3>${esc(c.nq||"")} · ${esc(c.en)}</h3><code>${esc(e.file)}</code><span class="nka-badge ${pub?"pub":""}">${pub?"روی سایت هست":"هنوز روی سایت نیست"}</span><a class="link" href="#carpet-${esc(e.id)}">${pub?"صفحهٔ فرش":"پیش‌نمایش"}</a></div>
  ${e.flags&&e.flags.length?`<ul class="nka-flags">${e.flags.map(f=>`<li>? ${esc(f)}</li>`).join("")}</ul>`:""}
  ${dadOf(e.id)?`<div class="nka-fa" lang="fa"><b>صحبت بابا:</b> ${esc(dadOf(e.id))}</div>`:""}
  ${formHTML(c,e.id).replace('<div class="nka-act"></div>',`<div class="nka-act"><button class="nka-btn g" type="submit" data-a="save">ذخیره</button><button class="nka-btn nk-ok" type="submit" data-a="${pub?"resolve":"approve"}">${pub?"ذخیره و بستن پرونده":"تأیید و انتشار روی سایت"}</button></div>`)}</div></div>`}
const PUBF=[["en","نام (انگلیسی) *","Name"],["nq","نام (فارسی)","Farsi name"],["mean","معنی نام (انگلیسی)","Name meaning"],["desc","توضیح کوتاه (انگلیسی)","Short description"]];
/* The number printed under each photo in the Needs spec PDFs sent to Dad (he reads specs by this number).
   s1234 -> 1234, s1088b -> 1088b, sw03 -> 3, snek6 -> Nekoei 6, sfNN -> the five digits of its studio file name. */
const SFNO="60685 60688 60722 60723 60729 60735 60737 60738 60740 60901 60902 60903 60907 60909 60911 60918 60919 60922 60924 60928 60935 60936 60937 60943 60954 60955 60962 60963 60967 60968 60970 60971 60987 60643 60654 60657 60669 60671 60673 60773 60816 60821 60825 60827 60836 60839 60843 60844 60846 60850 60853".split(" ");
function pdfNo(id){let m;id=String(id||"");if((m=/^sf(\d\d)$/.exec(id))&&SFNO[+m[1]-1])return SFNO[+m[1]-1];if((m=/^sw(\d+)$/.exec(id)))return String(+m[1]);if(id==="snek6")return "Nekoei 6";if((m=/^s(\d{4}[a-z]?)$/.exec(id)))return m[1];return ""}
function rowSpec(e){const filled=Object.values(e.spec||{}).some(Boolean),m=e.meta||{};
  const story=Array.isArray(m.story)?m.story.join("\n\n"):(m.story||"");
  return `<div class="nka-row${filled?" nka-done":""}" data-row="${esc(e.id)}" data-txt="${esc(dig(norm([e.src].concat(Object.values(m).map(v=>Array.isArray(v)?"":v),Object.values(e.spec||{}),[dadOf(e.id)]).join(" ")))+" "+noTxt(e.id,e.file))}"><img src="img/${esc(e.id)}-list.webp?r=2" alt="" loading="lazy">
  <div><div class="nka-top">${pdfNo(e.id)?`<h3 class="nka-no" dir="ltr">${esc(pdfNo(e.id))}</h3>`:""}<code>${esc(e.file)}</code><span class="nka-badge">${esc(e.src||"")}</span>${filled?'<span class="nka-badge nk-ok">مشخصات وارد شده</span>':""}</div>
  ${dadOf(e.id)?`<div class="nka-fa" lang="fa"><b>صحبت بابا:</b> ${esc(dadOf(e.id))}</div>`:""}
  ${formHTML(Object.assign({},e.spec||{},m),e.id,PUBF.concat(FIELDS)).replace('<div class="nka-act"></div>',`<label class="nka-wide">داستان فرش (انگلیسی، اختیاری؛ پاراگراف‌ها را با یک خط خالی جدا کنید) · Story<textarea name="story" rows="5">${esc(story)}</textarea></label>
  <div class="nka-act"><button class="nka-btn g" type="submit" data-a="spec">ذخیره</button><button class="nka-btn nk-ok" type="submit" data-a="specpub">انتشار روی سایت</button><span class="nka-hint">برای انتشار، نام انگلیسی لازم است. اگر داستان خالی بماند، یک متن کوتاه از روی مشخصات ساخته می‌شود.</span></div>`)}</div></div>`}
const kindFa=o=>o.kind?(o.kind==="Kilim"?"گلیم":"قالیچه"):"فرش نفیس";
/* search text: Farsi/Arabic digits become Latin, and every row also carries its photo number (the number in the PDFs sent to Dad), id and file name */
const dig=t=>String(t||"").replace(/[۰-۹]/g,d=>"۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g,d=>"٠١٢٣٤٥٦٧٨٩".indexOf(d));
const noTxt=(id,file)=>dig(norm([pdfNo(id),id,String(id||"").replace(/^s[fw]?/,""),file].join(" ")));
const SRCH=()=>`<div class="nka-srch"><input id="nkQ" type="search" placeholder="جست‌وجو: شمارهٔ عکس، نام، کد، بافنده، نقشه، رنگ…" value="${esc(Q)}" autocomplete="off"><span id="nkQn"></span></div><div id="nkQx" class="nka-qx"></div>`;
/* the same search text for carpets on the other tabs, so a search can say where else a number is */
const txtAll=o=>dig(allTxt(o)+" "+norm(o.kind?"":dadOf(o.id)))+" "+noTxt(o.id,"");
const txtCheck=e=>dig(allTxt(e.c||{})+" "+norm(dadOf(e.id)))+" "+noTxt(e.id,e.file);
const txtSpec=e=>dig(norm([e.src].concat(Object.values(e.meta||{}).map(v=>Array.isArray(v)?"":v),Object.values(e.spec||{}),[dadOf(e.id)]).join(" ")))+" "+noTxt(e.id,e.file);
const allTxt=o=>norm([o.en,o.nq,o.mean,o.desc,o.ref,o.id,o.kind,o.type,o.cat,o.colour,o.colors,o.design,o.designer,o.weaver,o.shop,o.material,o.size,kindFa(o)].join(" "));
function rowAll(o,gone){const id=o.id;
  return `<div class="nka-item${gone?" gone":""}" data-row="${esc(id)}" data-txt="${esc(dig(allTxt(o)+" "+norm(o.kind?"":dadOf(id)))+" "+noTxt(id,""))}"><img src="${o.gal&&o.gal.length?o.gal[0].l:img(o,"list")}" alt="" loading="lazy">
  <div><div class="nka-top"><h3>${esc(o.nq||"")} · ${esc(o.en)}</h3><code>${esc(o.ref||id)}</code><span class="nka-badge ${gone?"":"pub"}">${gone?"از سایت حذف شده":kindFa(o)}</span>${!gone&&!o.kind&&!(o.gal&&o.gal.length)?`<span class="nka-badge">تک‌عکس · One picture</span>`:""}${o.size?`<code>${esc(o.size)}</code>`:""}<span class="sp"></span>
  ${gone?`<button class="nka-btn nk-ok sm" type="button" data-back="${esc(id)}">برگرداندن به سایت</button>`
    :`<a class="link" href="${o.kind?"#item-":"#carpet-"}${esc(id)}">صفحهٔ فرش</a><button class="nka-btn g sm" type="button" data-edit="${esc(id)}">ویرایش</button><button class="nka-btn rm sm" type="button" data-rm="${esc(id)}">حذف از سایت</button>`}</div>
  ${o.kind?"":(()=>{const t=dadOf(id);return t?`<div class="nka-fa dad" lang="fa"><b>صحبت بابا:</b> ${esc(t)}</div>`:`<div class="nka-fa dad none" lang="fa"><b>صحبت بابا:</b> ${/^s/.test(id)?"برای این فرش ویسی نیست؛ مشخصاتش مستقیم در پنل وارد شده است.":"هنوز چیزی ثبت نشده. از «ویرایش» اضافه کنید."}</div>`})()}
  <div class="nka-edit" hidden></div></div></div>`}
/* ---------- visitor stats (data/stats.enc, written once a day by tools/fetch_stats.py) ---------- */
let STATS=null,STATSST="",SWIN="28";   // STATSST: "" not asked yet, "load", "ok", "none" (no file yet), "err"
async function loadStats(){STATSST="load";
  try{const r=await fetch("data/stats.enc?t="+Date.now(),{cache:"no-store"});
    if(r.status===404){STATSST="none";return}
    if(!r.ok)throw 0;STATS=await decrypt(KEY,await r.text());STATSST="ok"}catch(_){STATSST="err"}}
const fnum=n=>Number(n||0).toLocaleString("en-US");
const fdec=n=>Number(n||0).toLocaleString("en-US",{maximumFractionDigits:1});
let RGN=null;
const cname=c=>{c=String(c||"");if(!/^[A-Z]{2}$/.test(c))return c||"Unknown";
  try{RGN=RGN||new Intl.DisplayNames(["en"],{type:"region"});return RGN.of(c)||c}catch(_){return c}};
const dname=d=>{d=String(d||"").toLowerCase();return d?d[0].toUpperCase()+d.slice(1):"Unknown"};
const dayAdd=(d,n)=>{const t=new Date(d+"T00:00:00Z");t.setUTCDate(t.getUTCDate()+n);return t.toISOString().slice(0,10)};
const dayFa=d=>new Date(d+"T12:00:00Z").toLocaleDateString("en-GB",{month:"short",day:"numeric"});
function statDays(days,win){const ks=Object.keys(days||{}).sort();if(!ks.length||win==="all")return ks;
  const from=dayAdd(new Date().toISOString().slice(0,10),-(+win));return ks.filter(k=>k>from)}
/* bars: one per day, tallest = busiest day */
const hourFa=k=>new Date(k+":00:00Z").toLocaleString("en-GB",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
function statBars(ks,val,unit,lab,busy){if(!ks.length)return"";lab=lab||dayFa;const mx=Math.max(1,...ks.map(val));
  return `<div class="nks-bars">${ks.map(k=>`<i style="height:${Math.max(2,Math.round(val(k)/mx*100))}%" title="${esc(lab(k))}: ${fnum(val(k))} ${unit}"></i>`).join("")}</div>
  <div class="nks-axis"><span>${esc(lab(ks[0]))}</span><span>${busy||"Busiest day"}: ${fnum(mx)} ${unit}</span><span>${esc(lab(ks[ks.length-1]))}</span></div>`}
function statTable(title,head,rows,empty){
  return `<div class="nks-box"><h4>${title}</h4>${rows.length?`<table class="nks-t"><thead><tr>${head.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map((c,i)=>`<td${i?"":' class="k"'}>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`:`<p class="nks-none">${empty||"Nothing recorded yet."}</p>`}</div>`}
const statErr=(o,what)=>!o||o.err==="not connected"?`<p class="nks-warn">${what} is not connected yet.</p>`:o.err?`<p class="nks-warn">The last ${what} update failed, so these are the previous numbers. ${esc(o.err)}</p>`:"";
const ltr=t=>`<span dir="auto">${esc(t)}</span>`;
const pageLink=p=>`<a href="${esc(p)}" target="_blank" rel="noopener">${esc(decodeURI(p).length>46?decodeURI(p).slice(0,45)+"…":decodeURI(p))}</a>`;
function statsCf(cf){const H24=SWIN==="24",h=(cf&&cf.h24)||null;
  if(H24&&(!h||h.err||!h.from))return `<p class="nks-none">${h&&h.err?"The last 24 hours could not be read at the last update. "+esc(h.err):"The last 24 hours arrive with the next daily update."}</p>`;
  const ks=H24?Array.from({length:24},(_,i)=>new Date(Date.parse(h.from)+i*36e5).toISOString().slice(0,13)):statDays(cf&&cf.days,SWIN),days=(cf&&cf.days)||{};
  if(!ks.length)return"";
  const sum={c:{},p:{},r:{},d:{}};let v=0,n=0;
  if(H24){v=h.v||0;n=h.n||0;Object.keys(sum).forEach(g=>sum[g]=h[g]||{})}
  else ks.forEach(k=>{const d=days[k];v+=d.v||0;n+=d.n||0;
    Object.keys(sum).forEach(g=>Object.entries(d[g]||{}).forEach(([name,x])=>{const s=sum[g][name]=sum[g][name]||[0,0];s[0]+=x[0];s[1]+=x[1]}))});
  const top=(g,m)=>Object.entries(sum[g]).sort((a,b)=>b[1][1]-a[1][1]||b[1][0]-a[1][0]).slice(0,m);
  const H=["Visits","Page views"];
  return `<div class="nks-cards"><div><b>${fnum(v)}</b><span>Visits</span></div><div><b>${fnum(n)}</b><span>Page views</span></div><div><b>${fnum(Object.keys(sum.c).length)}</b><span>Countries</span></div></div>
  ${H24?statBars(ks,k=>((h.h||{})[k]||[0])[0],"visits",hourFa,"Busiest hour")+`<p class="nks-none">The 24 hours before the last update: ${esc(hourFa(h.from.slice(0,13)))} to ${esc(hourFa(h.to.slice(0,13)))}, your local time. One bar per hour.</p>`:statBars(ks,k=>days[k].v||0,"visits")}
  <div class="nks-grid">
  ${statTable("Countries",["Country"].concat(H),top("c",15).map(([k,x])=>[esc(cname(k)),fnum(x[0]),fnum(x[1])]))}
  ${statTable("Where they came from",["Source"].concat(H),top("r",12).map(([k,x])=>[k?ltr(k):"Direct (link, WhatsApp, typed address)",fnum(x[0]),fnum(x[1])]))}
  ${statTable("Pages they opened",["Page"].concat(H),top("p",20).map(([k,x])=>[pageLink(k||"/"),fnum(x[0]),fnum(x[1])]))}
  ${statTable("Devices",["Device"].concat(H),top("d",5).map(([k,x])=>[esc(dname(k)),fnum(x[0]),fnum(x[1])]))}
  </div>`}
function statsGsc(g){if(SWIN==="24")return g&&!g.err?`<p class="nks-none">Google does not report the last 24 hours: its numbers arrive two or three days late. Pick "Last 7 days" for the newest ones.</p>`:"";
  const ks=statDays(g&&g.days,SWIN==="7"?"9":SWIN==="28"?"30":"all"),days=(g&&g.days)||{},w=((g&&g.win)||{})[SWIN]||{};
  if(!ks.length&&!(w.q||[]).length)return g&&!g.err?`<p class="nks-none">Google has no numbers for this period yet. Google's numbers arrive two or three days late.</p>`:"";
  let cl=0,im=0,ps=0;ks.forEach(k=>{const d=days[k];cl+=d[0];im+=d[1];ps+=d[2]*d[1]});
  const H=["Clicks","Shown","Position"],row=f=>r=>[f(r[0]),fnum(r[1]),fnum(r[2]),fdec(r[3])];
  return `<div class="nks-cards"><div><b>${fnum(cl)}</b><span>Clicks</span></div><div><b>${fnum(im)}</b><span>Times shown on Google</span></div><div><b>${im?fdec(cl/im*100):"0"}%</b><span>Click rate</span></div><div><b>${im?fdec(ps/im):"–"}</b><span>Average position</span></div></div>
  ${statBars(ks,k=>days[k][1]||0,"times shown")}
  <div class="nks-grid">
  ${statTable("What people searched",["Search"].concat(H),(w.q||[]).slice(0,40).map(row(ltr)),"Google shows no searches yet (it hides very rare ones).")}
  ${statTable("Pages shown on Google",["Page"].concat(H),(w.p||[]).slice(0,25).map(row(pageLink)))}
  ${statTable("Search by country",["Country"].concat(H),(w.c||[]).slice(0,15).map(row(c=>esc(cname(c)))))}
  ${statTable("Devices",["Device"].concat(H),(w.d||[]).map(row(c=>esc(dname(c)))))}
  </div>`}
function statsPage(){const wrap=t=>`<div lang="en" dir="ltr" class="nks"><p class="sub">${t}</p></div>`;
  if(STATSST===""||STATSST==="load")return wrap("Loading the numbers…");
  if(STATSST==="none")return wrap("No numbers yet. Once Cloudflare and Google are connected, this page updates every 24 hours.");
  if(STATSST==="err"||!STATS)return wrap("The numbers could not be opened. Reload the page.");
  const up=STATS.updated?new Date(STATS.updated).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short"}):"";
  const wb=(k,t)=>`<button type="button" data-sw="${k}" aria-pressed="${SWIN===k}">${t}</button>`;
  return `<div lang="en" dir="ltr" class="nks"><p class="sub">How many people visited the site, where from, and what they searched on Google. Updated every 24 hours.${up?" Last update: "+esc(up)+".":""}</p>
  <div class="nks-win">${wb("24","Last 24 hours")}${wb("7","Last 7 days")}${wb("28","Last 28 days")}${wb("all","Since the start")}</div>
  <h3 class="nka-h2">Site visits <small>Cloudflare</small></h3>${statErr(STATS.cf,"Cloudflare")}${statsCf(STATS.cf)}
  <h3 class="nka-h2">Google search <small>Google Search Console</small></h3>${statErr(STATS.gsc,"Google")}${statsGsc(STATS.gsc)}
  <ul class="nks-notes"><li>Counting started on ${esc(dayFa(STATS.start||"2026-12-03"))} 2026. Nothing exists before that.</li><li>Our own visits (staff area) are counted too.</li><li>On the main site, opening several carpets in a row counts as one page view. The separate pages (such as /isfahan-carpets/) are counted one by one.</li><li>Google's numbers arrive two or three days late. Position is the site's place in Google's results: lower is better.</li></ul></div>`}
function adminPage(){if(!ADM)return loginPage();
  const all=C.concat(N),gone=Object.values(GONE);
  const one=C.filter(c=>!(c.gal&&c.gal.length));const nc=(ADM.check||[]).length+(ADM.pubcheck||[]).filter(e=>byId[e.id]).length;const ns=(ADM.nospec||[]);
  const tab=(k,fa,en,n)=>`<button type="button" role="tab" data-tab="${k}" aria-selected="${TAB===k}"><span>${fa}<b>${n}</b></span><small>${en}</small></button>`;
  let body="";
  if(TAB==="all")body=`<p class="sub">همهٔ فرش‌های روی سایت. جست‌وجو کنید، «ویرایش» را بزنید تا مشخصات عوض شود، یا فرش را از سایت بردارید. فرش حذف‌شده پایین همین صفحه می‌ماند و می‌شود آن را برگرداند.</p>
  ${SRCH()}
  <div id="nkAll">${all.map(o=>rowAll(o,false)).join("")}</div>
  ${gone.length?`<h3 class="nka-h2">حذف‌شده از سایت (${gone.length})</h3><div id="nkGone">${gone.map(o=>rowAll(o,true)).join("")}</div>`:""}`;
  if(TAB==="live"){const addIds=(OVR.add||[]).map(x=>x.id).filter(id=>(byId[id]||nById[id])&&!GONE[id]).reverse(),aset=new Set(addIds);
    const nw=addIds.map(id=>byId[id]||nById[id]),pc=C.filter(c=>!aset.has(c.id)),kn=N.filter(n=>!aset.has(n.id));
    const sec=(t,arr)=>arr.length?`<h3 class="nka-h2">${t} (${arr.length})</h3>${arr.map(o=>rowAll(o,false)).join("")}`:"";
    body=`<p class="sub">فقط فرش‌هایی که همین حالا روی سایت دیده می‌شوند. بالای صفحه: فرش‌هایی که از همین پنل منتشر شده‌اند، جدیدترین اول.</p>
  ${SRCH()}
  <div id="nkAll">${sec("تازه منتشرشده از پنل",nw)}${sec("فرش‌های نفیس",pc)}${sec("گلیم و قالیچه",kn)}</div>`}
  if(TAB==="one")body=`<p class="sub">این فرش‌ها روی سایت فقط یک عکس دارند و هنوز عکس‌های استودیویی و جزئیات برایشان ساخته نشده است.</p>${SRCH()}<div class="nka-one">${one.map(c=>`<a href="#carpet-${c.id}" data-txt="${esc(dig(allTxt(c))+" "+noTxt(c.id,""))}"><img src="${img(c,"list")}" alt="" loading="lazy"><span><b>${esc(c.nq)}</b> · ${esc(c.en)}</span><span><code>${esc(c.ref)}</code> <span class="nka-badge">نیاز به توجه</span></span></a>`).join("")}</div>`;
  if(TAB==="check")body=`<p class="sub">مشخصات این فرش‌ها باید با بابا چک شود. فرش‌هایی که هنوز روی سایت نیستند تا وقتی «تأیید و انتشار» نخورند فقط همین‌جا دیده می‌شوند.</p>${SRCH()}${(ADM.check||[]).map(e=>rowCheck(e,false)).join("")}${(ADM.pubcheck||[]).map(e=>rowCheck(e,true)).join("")}`;
  if(TAB==="stats")body=statsPage();
  if(TAB==="spec")body=`<p class="sub">برای این عکس‌ها هنوز مشخصاتی ثبت نشده است. هر چه می‌دانید در خانه‌ها بنویسید و ذخیره کنید.</p>${SRCH()}${ns.map(rowSpec).join("")}`;
  return `<div class="in nka"><span class="cap muted">${esc(USER)}</span><h1>پنل مدیریت</h1>
  <div class="nka-bar"><span>${LS.get(TKEY)?"کلید GitHub روی این دستگاه ذخیره است.":"کلید GitHub (برای انتشار تغییرات):"}</span>${LS.get(TKEY)?'<button class="nka-btn g" type="button" id="nkTokDel">حذف کلید</button>':'<input id="nkTok" type="password" placeholder="github_pat_…" autocomplete="off"><button class="nka-btn" type="button" id="nkTokSet">ذخیرهٔ کلید</button>'}${DIRTY?'<button class="nka-btn nk-ok" type="button" id="nkPub">انتشار تغییرات منتشرنشده</button>':""}<button class="nka-btn g" type="button" id="nkOut2">خروج</button></div>
  <p id="nkMsg"${MSG?"":" hidden"}>${esc(MSG)}</p>
  <div class="nka-tabs" role="tablist">${tab("all","همهٔ فرش‌ها","All carpets",all.length)}${tab("live","روی سایت","Live now",all.length)}${tab("one","تک‌عکس","One picture",one.length)}${tab("check","نیاز به بررسی","Needs check",nc)}${tab("spec","نیاز به مشخصات","Needs spec",ns.length)}${tab("stats","آمار بازدید","Visitors","")}</div>${body}</div>`}
/* rebuild the panel but keep every open edit box open, with whatever was typed in it
   (skip = the form just saved: it stays open but shows the saved values) */
const qid=s=>String(s).replace(/["\\]/g,"\\$&");
function rerender(skip){const y=scrollY,keep={},open=[];
  app.querySelectorAll("form.nka-form[data-id]").forEach(f=>{const id=f.dataset.id,box=f.closest(".nka-edit");
    if(box&&!box.hidden)open.push(id);if(id!==skip)keep[id]=Object.fromEntries(new FormData(f))});
  app.innerHTML=adminPage();bind();
  open.forEach(id=>{const b=app.querySelector(`[data-edit="${qid(id)}"]`);if(b)b.click()});
  Object.keys(keep).forEach(id=>{const f=app.querySelector(`form.nka-form[data-id="${qid(id)}"]`);if(!f)return;
    Object.entries(keep[id]).forEach(([k,v])=>{const i=f.elements[k];if(i&&"value" in i)i.value=v})});
  translate(app);scrollTo(0,y)}
function bind(){
  const lf=$("#nkLogin");if(lf)lf.onsubmit=async e=>{e.preventDefault();const d=new FormData(lf),b=$("button",lf);b.disabled=true;$("#nkErr").hidden=true;
    try{await login(String(d.get("u")).trim(),String(d.get("p")))}catch(_){$("#nkErr").hidden=false;b.disabled=false}};
  app.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{TAB=b.dataset.tab;MSG="";rerender();scrollTo(0,0)});
  app.querySelectorAll("[data-sw]").forEach(b=>b.onclick=()=>{SWIN=b.dataset.sw;rerender()});
  if(TAB==="stats"&&STATSST==="")loadStats().then(()=>{if(TAB==="stats"&&curHash()==="admin")rerender()});
  const ts=$("#nkTokSet");if(ts)ts.onclick=()=>{const v=$("#nkTok").value.trim();if(v){LS.set(TKEY,v);MSG="کلید ذخیره شد.";rerender()}};
  const td=$("#nkTokDel");if(td)td.onclick=()=>{LS.del(TKEY);rerender()};
  const o2=$("#nkOut2");if(o2)o2.onclick=logout;
  const pb=$("#nkPub");if(pb)pb.onclick=async()=>{pb.disabled=true;await publish();rerender()};
  const qi=$("#nkQ");if(qi){const flt=()=>{Q=qi.value;const ts=dig(norm(Q)).split(/\s+/).filter(Boolean);let n=0,t=0;
      app.querySelectorAll("#nkAll .nka-item,.nka-row[data-txt],.nka-one>a[data-txt]").forEach(r=>{t++;const ok=ts.every(x=>(r.dataset.txt||"").includes(x));r.hidden=!ok;r.style.display=ok?"":"none";if(ok)n++});
      $("#nkQn").textContent=n+" / "+t;
      const qx=$("#nkQx");if(qx){let h="";if(ts.length){const hit=x=>ts.every(y=>x.includes(y));
        const g=[["all","همهٔ فرش‌ها",C.concat(typeof N!=="undefined"?N:[]).filter(o=>hit(txtAll(o))).length],["check","نیاز به بررسی",(ADM.check||[]).filter(e=>hit(txtCheck(e))).length],["spec","نیاز به مشخصات",(ADM.nospec||[]).filter(e=>hit(txtSpec(e))).length]].filter(x=>x[0]!==TAB&&x[2]);
        h=g.map(x=>`<button type="button" data-go="${x[0]}">در «${x[1]}» هم هست: ${x[2]} ←</button>`).join("");if(!n&&!g.length)h="<span>در هیچ بخشی پیدا نشد.</span>"}
        qx.innerHTML=h;qx.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>{TAB=b.dataset.go;MSG="";rerender();scrollTo(0,0)})}};qi.oninput=flt;flt()}
  app.querySelectorAll("[data-edit]").forEach(b=>b.onclick=()=>{const id=b.dataset.edit,o=byId[id]||nById[id],box=b.closest(".nka-item").querySelector(".nka-edit");if(!o)return;
    if(!box.firstChild){box.innerHTML=editHTML(o,id);bindForms(box)}
    box.hidden=!box.hidden});
  app.querySelectorAll("[data-rm]").forEach(b=>b.onclick=async()=>{
    if(!b.classList.contains("sure")){b.classList.add("sure");b.textContent="مطمئنید؟ دوباره بزنید";setTimeout(()=>{if(b.isConnected){b.classList.remove("sure");b.textContent="حذف از سایت"}},4000);return}
    const id=b.dataset.rm;b.disabled=true;if(!dropId(id))return;OVR.remove=(OVR.remove||[]).filter(x=>x!==id);OVR.remove.push(id);await publish();rerender()});
  app.querySelectorAll("[data-back]").forEach(b=>b.onclick=async()=>{const id=b.dataset.back;b.disabled=true;OVR.remove=(OVR.remove||[]).filter(x=>x!==id);undropId(id);await publish();rerender()});
  bindForms(app)}
function bindForms(root){
  root.querySelectorAll("form.nka-form").forEach(f=>f.onsubmit=async ev=>{ev.preventDefault();
    const a=(ev.submitter&&ev.submitter.dataset.a)||"save",id=f.dataset.id,vals=Object.fromEntries(new FormData(f));
    f.querySelectorAll("button").forEach(b=>b.disabled=true);
    if(a==="all"){const t=byId[id]||nById[id];if(t){const o=t.kind?{}:applySpec(t,vals);
        ["en","nq","desc"].forEach(k=>{if(k in vals){const v=String(vals[k]).trim();if(v||k==="desc"){o[k]=v;t[k]=v}}});
        if(t.kind)XF.forEach(([k])=>{if(k in vals){const v=String(vals[k]).trim();o[k]=v;t[k]=v}});
        OVR.edit[id]=Object.assign(OVR.edit[id]||{},o);
        if("dad" in vals){const v=String(vals.dad).replace(/\r\n?/g,"\n").trim();if(v!==dadOf(id))DAD[id]=v}
        IDXOLD=true}}
    else if(a==="spec"||a==="specpub"){const e=ADM.nospec.find(x=>x.id===id);e.spec={};FIELDS.forEach(([k])=>{if(String(vals[k]||"").trim())e.spec[k]=String(vals[k]).trim()});
      e.meta={};PUBF.concat([["story"]]).forEach(([k])=>{if(String(vals[k]||"").trim())e.meta[k]=String(vals[k]).trim()});
      if(a==="specpub"){if(!e.meta.en){MSG="برای انتشار، نام انگلیسی فرش را بنویسید.";f.querySelectorAll("button").forEach(b=>b.disabled=false);paintMsg();const i=f.elements.en;if(i){i.focus();i.scrollIntoView({block:"center"})}return}
        const c=await specToCarpet(e,vals);OVR.add=(OVR.add||[]).filter(x=>x.id!==id);OVR.add.push(c);ADM.nospec=ADM.nospec.filter(x=>x!==e);applyOverrides({add:[c]})}}
    else{const pe=(ADM.pubcheck||[]).find(x=>x.id===id),he=(ADM.check||[]).find(x=>x.id===id);
      [pe,he].forEach(e=>{if(e&&e.fa&&DAD[id]===undefined)DAD[id]=e.fa});
      if(pe){OVR.edit[id]=Object.assign(OVR.edit[id]||{},applySpec(byId[id],vals));if(a==="resolve")ADM.pubcheck=ADM.pubcheck.filter(x=>x!==pe)}
      else if(he){applySpec(he.c,vals);
        if(a==="approve"){he.c.notes=he.c.notes||"";[he.c.w,he.c.h]=await picSize("img/"+id+"-list.webp?r=2");OVR.add=(OVR.add||[]).filter(x=>x.id!==id);OVR.add.push(he.c);ADM.check=ADM.check.filter(x=>x!==he);applyOverrides({add:[he.c]})}}}
    const ok=await publish();if(f.closest("#nkEd"))edDone(f,ok);else if(curHash()==="admin")rerender(id)})}

/* ---------- editing on the site itself: signed-in staff get an edit button on every piece, on every page of the site ---------- */
let READY=false,EDBUSY=false;   // READY: sign-in has finished checking that this page holds the newest data
const onSite=id=>byId[id]&&C.includes(byId[id])?byId[id]:nById[id]||null;
const edButton=(id,big)=>ADM&&READY&&onSite(id)?`<button class="nk-ed${big?" big":""}" type="button" data-ed="${esc(id)}">ویرایش</button>`:"";
document.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("[data-ed]");if(!b)return;e.preventDefault();e.stopPropagation();edOpen(b.dataset.ed)},true);
const edVals=f=>JSON.stringify([...new FormData(f)]);
function edOpen(id){const o=onSite(id);if(!o||$("#nkEd"))return;
  const d=document.createElement("dialog");d.id="nkEd";d.dir="rtl";d.lang="fa";
  d.innerHTML=`<div class="nk-edh"><img src="${o.gal&&o.gal.length?o.gal[0].l:img(o,"list")}" alt=""><div><h3>${esc(o.nq||"")} · <bdi>${esc(o.en)}</bdi></h3><code>${esc(o.ref||id)}</code></div><button class="nka-btn g sm" type="button" data-x>بستن</button></div>
  ${LS.get(TKEY)?"":'<p class="nk-edm">کلید GitHub روی این دستگاه نیست؛ تغییرات فقط همین‌جا می‌ماند. اول کلید را در <a href="#admin">پنل مدیریت</a> وارد کنید.</p>'}
  <p class="nk-edm" data-m hidden></p>${editHTML(o,id)}`;
  document.body.appendChild(d);bindForms(d);
  const f=$("form",d),x=$("[data-x]",d);let was=edVals(f);
  const shut=()=>{if(EDBUSY)return;if(edVals(f)!==was&&!x.classList.contains("rm")){x.classList.add("rm");x.textContent="ذخیره نشده؛ بستن بدون ذخیره؟";return}d.close()};
  x.onclick=shut;d.addEventListener("cancel",e=>{e.preventDefault();shut()});d.addEventListener("close",()=>d.remove());
  f.addEventListener("submit",()=>{EDBUSY=true;was="";const b=$("[data-a]",f);b.textContent="در حال ذخیره…"},true);
  d.showModal();d.scrollTop=0}
addEventListener("hashchange",()=>{const d=$("#nkEd");if(d)d.close()});
/* redraw the page behind the form with the new values, without losing the place */
function edRefresh(){const h=curHash();if(h==="admin"||h==="login"||h==="request")return;const y=scrollY;navDepth--;route();scrollTo(0,y)}
function edDone(f,ok){EDBUSY=false;const d=f.closest("#nkEd"),open=d.isConnected;edRefresh();
  if(ok||!open){if(open)d.close();toast(MSG);return}
  f.querySelectorAll("button").forEach(b=>b.disabled=false);$("[data-a]",f).textContent="ذخیره و انتشار";
  const m=$("[data-m]",d);m.textContent=LS.get(TKEY)?MSG:"روی همین دستگاه ذخیره شد، ولی هنوز روی سایت نرفته است.";m.hidden=false;d.scrollTop=0}
function toast(t){const o=$("#nkToast");if(o)o.remove();const p=document.createElement("p");p.id="nkToast";p.dir="rtl";p.setAttribute("role","status");p.textContent=t;document.body.appendChild(p);setTimeout(()=>p.remove(),5000)}

/* ---------- Farsi mode (only when signed in) ---------- */
const D={"Search results":"نتیجهٔ جست‌وجو","See the result":"دیدن نتیجه","No carpets match. Try a weaver, a design, a colour or a reference number.":"فرشی پیدا نشد. نام بافنده، نقشه، رنگ یا کد را امتحان کنید.","Premium Carpets":"فرش‌های نفیس","Modern Rugs & Others":"فرش‌های مدرن و سایر","The Rug":"شناخت فرش","Heritage":"پیشینه","Trade":"همکاران","Contact":"تماس","Contact & Trade":"تماس و همکاری","Seirafian & Other Workshops":"صیرفیان و سایر کارگاه‌ها","Phone, Canada":"تلفن کانادا","Phone, Iran":"تلفن ایران","Home":"خانه","Back":"بازگشت","Collection":"مجموعه","House":"خانهٔ نیکویی","Reach us":"راه‌های تماس","Phone":"تلفن","Email":"ایمیل","WhatsApp":"واتس‌اپ","Instagram":"اینستاگرام",
"Period":"قدمت","← Previous":"→ قبلی","Next →":"بعدی ←","Previous":"قبلی","Next":"بعدی","Size":"اندازه","Type":"نوع","Colours":"رنگ‌ها","Colour":"رنگ","Design":"نقشه","Designer":"طراح","Weaver":"بافنده","Knots":"رج‌شمار","Materials":"جنس","Pile":"پرز","Warp":"چله","Origin":"محل بافت","Age":"قدمت","Condition":"توضیحات","Reference":"کد","Workshop":"کارگاه","Sort":"ترتیب","Clear":"پاک کردن","Clear filters":"پاک کردن فیلترها",
"Featured":"منتخب","Finest knot count":"ریزبافت‌ترین","Largest first":"بزرگ‌ترین","Smallest first":"کوچک‌ترین","Price on request":"قیمت با استعلام","Size on request":"اندازه با استعلام","On request":"با استعلام","Details and price on request":"جزئیات و قیمت با استعلام",
"Enquire on WhatsApp":"پرسش در واتس‌اپ","Add to selection":"افزودن به انتخاب‌ها","Remove from selection":"حذف از انتخاب‌ها","In your selection":"در انتخاب‌های شما","The collection":"مجموعه","ALL":"همه","All":"همه","Inspect full resolution":"دیدن با کیفیت کامل","Loading full resolution…":"در حال بارگذاری…","The story":"داستان فرش","About this piece":"دربارهٔ این فرش","Up close":"از نزدیک","Details":"جزئیات","Back to the collection":"بازگشت به مجموعه","More pieces":"فرش‌های دیگر","You may also like":"شاید بپسندید","Same workshop":"از همین کارگاه",
"View the collection":"دیدن مجموعه","See the premium carpets":"دیدن فرش‌های نفیس","Explore the premium carpets":"دیدن فرش‌های نفیس","Explore premium carpets":"دیدن فرش‌های نفیس","Browse the premium carpets":"دیدن فرش‌های نفیس","Your selection":"انتخاب‌های شما","Your selection is empty.":"هنوز فرشی انتخاب نکرده‌اید.","Add more pieces":"افزودن فرش دیگر","Continue browsing":"ادامهٔ گشت‌وگذار",
"Isfahan carpets, from the source":"فرش اصفهان، از سرچشمه","Stocking Persian carpets?":"فروشندهٔ فرش ایرانی هستید؟","For retailers and designers":"برای فروشندگان و طراحان","Trade enquiry":"درخواست همکاری","Trade enquiry form":"فرم درخواست همکاری","Three generations in the Isfahan carpet trade":"سه نسل در تجارت فرش اصفهان","The anatomy of a Persian rug":"کالبدشناسی فرش ایرانی","The workshops behind the collection":"کارگاه‌های این مجموعه",
"Name":"نام","Name *":"نام *","First name *":"نام *","Last name *":"نام خانوادگی *","Email *":"ایمیل *","Phone or WhatsApp *":"تلفن یا واتس‌اپ *","WhatsApp or phone":"واتس‌اپ یا تلفن","Store or company *":"فروشگاه یا شرکت *","City *":"شهر *","City and country *":"شهر و کشور *","Country *":"کشور *","Postal code *":"کد پستی *","Province / State":"استان","Street address *":"نشانی *","Delivery address":"نشانی تحویل","Message":"پیام","Note":"یادداشت","Interested in":"علاقه‌مند به","About you":"دربارهٔ شما","Deliver to":"تحویل به",
"Send on WhatsApp":"ارسال در واتس‌اپ","Send by email":"ارسال با ایمیل","Open WhatsApp":"باز کردن واتس‌اپ","Copy text":"کپی متن","Copy request":"کپی درخواست","Prepare my enquiry":"آماده‌سازی درخواست","WhatsApp us":"پیام در واتس‌اپ","Our WhatsApp:":"واتس‌اپ ما:","Close":"بستن","Kilims":"گلیم‌ها","Pieces":"فرش‌ها","Selected pieces":"فرش‌های منتخب","Modern":"امروزی","Oldest":"کهن‌ترین","Finest":"ریزبافت‌ترین",
"Every piece hand-knotted. Photographs show the actual carpet.":"همهٔ فرش‌ها دستباف‌اند. عکس‌ها خودِ فرش را نشان می‌دهند.","© Nikouie Fine Rugs · Isfahan, Iran · Toronto, Canada":"© فرش نیکویی · اصفهان، ایران · تورنتو، کانادا","No payment is taken on the site.":"روی سایت هیچ پرداختی انجام نمی‌شود.","Knots per cm²":"گره در سانتی‌متر مربع","The signature":"امضای فرش","Direct from Isfahan":"مستقیم از اصفهان","Signed in Isfahan":"امضاشده در اصفهان",
"Carpet":"قالی","Carpets":"قالی","Rug":"قالیچه","Rugs":"قالیچه","Square":"مربع","Square carpet":"قالی مربع","Pictorial":"تابلو فرش","Pictorials":"تابلو فرش","Carpet (Ghali)":"قالی","Rug (Ghalicheh)":"قالیچه","Isfahan carpet":"قالی اصفهان","Pictorial (Tableau)":"تابلو فرش","Zar-o-nim":"ذرع‌ونیم","Zar-o-nim, one of a pair":"ذرع‌ونیم، جفت","Rug (Ghalicheh), pair":"قالیچه، جفت","Antique rug (Ghalicheh)":"قالیچهٔ آنتیک","Pardeh-i (curtain format)":"پرده‌ای","Isfahan":"اصفهان",
"Seirafian":"صیرفیان","Dardashti":"دردشتی","Haghighi":"حقیقی","Shahabpour":"شهاب‌پور","Hekmatnejad":"حکمت‌نژاد","Khajeh":"خواجه","Habib":"حبیب","Mirzaei":"میرزایی","Sarraf":"صراف","Mahdiee":"مهدیی","Mohaghegh":"محقق","Daei":"دایی","Zojaji":"زجاجی","Moayedi":"مؤیدی","Tavakoli":"توکلی",
"Ivory":"کرم","Navy":"سرمه‌ای","Green":"سبز","Red":"لاکی","Blue":"آبی","Gold":"طلایی","Black":"مشکی","Other":"سایر","All type":"همهٔ انواع","All colour":"همهٔ رنگ‌ها","All workshop":"همهٔ کارگاه‌ها","All size":"همهٔ اندازه‌ها","All types":"همهٔ انواع","All colours":"همهٔ رنگ‌ها","All workshops":"همهٔ کارگاه‌ها","All sizes":"همهٔ اندازه‌ها","Up to 2 m²":"تا ۲ متر مربع","2–5 m²":"۲ تا ۵ متر مربع","5–9 m²":"۵ تا ۹ متر مربع","9 m² and over":"۹ متر مربع و بیشتر"};
const RX=[[/^(\d+) pieces? found$/,(m,a)=>a+" فرش پیدا شد"],[/^See all (\d+) results$/,(m,a)=>"دیدن همهٔ "+a+" نتیجه"],[/^(\d+) of (\d+) pieces$/,(m,a,b)=>a+" از "+b+" فرش"],
  [/^(\d+) × (\d+) knots per cm²$/,(m,a,b)=>a+" × "+b+" گره در سانتی‌متر مربع"],
  [/^about ([\d,]+) per cm², ([\d,]+) per in²$/,(m,a,b)=>"حدود "+a+" گره در سانتی‌متر مربع"],
  [/^More from (.+)$/,(m,a)=>"بیشتر از کارگاه "+(D[a]||a)],
  [/^(.+) \((\d+)\)$/,(m,a,b)=>D[a]?D[a]+" ("+b+")":m],
  [/^(.+) · (Carpet|Rug|Square carpet|Pictorial)$/,(m,a,b)=>(D[a]||a)+" · "+D[b]],
  [/^About (\d+) years$/,(m,a)=>"حدود "+a+" سال"]];
function tr(t){const k=t.trim();if(!k||k.length>90)return null;let r=D[k];
  if(!r)for(const [re,fn] of RX){const m=k.match(re);if(m){r=fn.apply(null,m);if(r===k)r=null;break}}
  return r?t.replace(k,r):null}
function translate(root){if(!FA||!root)return;
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:n=>{const p=n.parentElement;return !p||/^(SCRIPT|STYLE|TEXTAREA|CODE)$/.test(p.tagName)||p.closest(".nka-flags,.nks,:not(html)[lang=fa]")?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT}});
  const L=[];while(w.nextNode())L.push(w.currentNode);
  L.forEach(n=>{const r=tr(n.nodeValue);if(r)n.nodeValue=r})}
let FA=false,mo=null;
function farsiOn(){if(FA)return;FA=true;const de=document.documentElement;de.lang="fa";de.dir="rtl";de.classList.add("fa");
  const l=document.createElement("link");l.rel="stylesheet";l.href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600&display=swap";document.head.appendChild(l);
  translate(document.body);
  let q=false;mo=new MutationObserver(()=>{if(q)return;q=true;requestAnimationFrame(()=>{q=false;translate(document.body)})});
  mo.observe(document.body,{childList:true,subtree:true})}

/* ---------- hooks used by route() ---------- */
window.NKA={
  is:h=>h==="login"||h==="admin",
  edit:edButton,
  srch:id=>ADM?noTxt(id,""):"",   // signed in, the site search also knows the photo numbers
  page:h=>ADM?adminPage():loginPage(),
  after:(h,key)=>{if(h==="login"||h==="admin")bind();if(FA)translate(document.body);nkHi()}
};
const st=document.createElement("style");st.textContent=CSS+".nka>.cap{display:block}.nka>.cap,.nka>h1{padding-right:var(--nkhi,0px)}";document.head.appendChild(st);
(async()=>{await loadOverrides();await resume();if(!ADM&&NKA.is(curHash()))route()})();
})();
