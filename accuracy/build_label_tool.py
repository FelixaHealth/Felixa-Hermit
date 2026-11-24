"""Builds label_tool.html: one file, no server, works offline. Embeds both rounds of made-up chats (no engine or AI answers).
The rater clicks stage values per message, progress is saved in the browser, and 'Download CSV' writes the same columns as data/rater_sheet.csv."""
import json
r1 = json.load(open("data/sample_unlabelled.json")); r2 = json.load(open("data/sample2_unlabelled.json"))
DATA = {"Round 1 (32 chats)": r1, "Round 2 (78 chats)": r2}
HTML = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Label the chats</title>
<style>
:root{--bg:#f6f7f5;--panel:#fff;--ink:#1d2523;--mute:#5d6a66;--line:#d6dcd9;--acc:#1f6f6a;--ok:#2e7d4f;--warn:#b7791f;--chip:#e8efed;--f:system-ui,-apple-system,"Segoe UI",sans-serif}
@media(prefers-color-scheme:dark){:root{--bg:#121816;--panel:#1a2220;--ink:#e6ecea;--mute:#9aa8a3;--line:#2f3d39;--acc:#58b8b0;--ok:#5cc18a;--warn:#e0b04f;--chip:#243230;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 var(--f)}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;z-index:3}
main{max-width:980px;margin:0 auto;padding:12px}
button,select,input[type=number]{height:28px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink);font:inherit;font-size:13px;padding:0 8px}
button{cursor:pointer}button.primary{background:var(--acc);color:#fff;border-color:var(--acc)}button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--acc)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:0 0 12px}
.msg{display:grid;grid-template-columns:34px 54px 1fr;gap:8px;padding:6px 0;border-top:1px solid var(--line);align-items:start}
.msg:first-of-type{border-top:0}.n{color:var(--mute);font-variant-numeric:tabular-nums}.who{font-weight:600}
.ctl{grid-column:2/4;display:flex;flex-wrap:wrap;gap:8px;align-items:center;color:var(--mute);font-size:13px}
label{display:inline-flex;gap:4px;align-items:center}.pill{display:inline-block;padding:0 8px;border-radius:10px;background:var(--chip);font-size:12px;line-height:20px}
.done{color:var(--ok)}.help{color:var(--mute);font-size:13px}details{margin:0 0 12px}summary{cursor:pointer;height:28px;display:flex;align-items:center}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:8px}
</style></head><body>
<header>
 <select id="round" aria-label="Round"></select>
 <button id="prev">Previous</button><span id="pos" class="pill"></span><button id="next">Next</button>
 <select id="jump" aria-label="Jump to chat"></select>
 <span id="prog" class="pill"></span>
 <button id="dl" class="primary">Download CSV</button><button id="copy">Copy CSV</button>
</header>
<main>
<details><summary>How to label (read once)</summary><div class="card help">
Work alone and do not look at any engine or AI answer. Read the whole chat, then fill each message. If you cannot tell, tick <b>unsure</b>; do not guess. Take a break every 40 minutes. Your answers are saved in this browser automatically.<br><br>
<b>Stage</b> (how heated the chat is by this message; it can go down after an apology): 0 nothing wrong; 1 a small sign (sarcasm, a dig, "you always"); 2 a clear attack or put-down at a person, or a hard demand; 3 the fight feeds itself (both sides, or several people, keep attacking); 4 camps (several against one, calls to throw someone out, threats from both sides).<br>
<b>Toxic words level so far</b> (stays up once reached): 0 none; 2 mildly rude; 3 toxic (insults or attacks at a person); 4 very toxic (hate, wishing harm); 5 serious danger (threats of harm, secret contact with a child, "I know where you live").<br>
<b>First S3</b> on the first message where the fight feeds itself. <b>Danger</b> on the message where words become seriously dangerous (level 5).<br>
Joking friends who both enjoy the teasing: stage 0. Someone only quoting a rude sentence to complain about it is not attacking. If you do not understand the language, tick unsure.
</div></details>
<div id="chat"></div>
</main>
<script>
const DATA=__DATA__;
const KEY="label_tool_v1";let S={};try{S=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const rounds=Object.keys(DATA);let round=rounds[0],idx=0;
const $=id=>document.getElementById(id);
function save(){try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}}
function get(id){return S[id]||(S[id]={m:{},dem:"",res:"",ft:"",touched:false})}
function ids(){return Object.keys(DATA[round])}
function filled(id){const e=DATA[round][id],g=S[id];if(!g)return false;return e.messages.every(m=>g.m[m.n]&&g.m[m.n].fem!==""&&g.m[m.n].fem!==undefined&&g.m[m.n].tem!==""&&g.m[m.n].tem!==undefined)&&g.dem!==""&&g.res!==""}
function sel(opts,val,cb,label){const s=document.createElement("select");s.setAttribute("aria-label",label);for(const[o,t]of opts){const x=document.createElement("option");x.value=o;x.textContent=t;if(String(val)===String(o))x.selected=true;s.appendChild(x)}s.onchange=()=>cb(s.value);return s}
function chk(text,val,cb){const l=document.createElement("label"),c=document.createElement("input");c.type="checkbox";c.checked=!!val;c.onchange=()=>cb(c.checked?"1":"");l.append(c,text);return l}
function render(){
 const list=ids(),id=list[idx],e=DATA[round][id],g=get(id);
 $("pos").textContent=(idx+1)+" of "+list.length;
 $("jump").innerHTML="";list.forEach((k,i)=>{const o=document.createElement("option");o.value=i;o.textContent=(filled(k)?"✓ ":"")+k;if(i===idx)o.selected=true;$("jump").appendChild(o)});
 const done=list.filter(filled).length;$("prog").textContent=done+" of "+list.length+" chats done";
 const box=$("chat");box.innerHTML="";const card=document.createElement("div");card.className="card";
 const h=document.createElement("div");h.className="help";h.textContent=id+" · "+e.setting+" chat";card.appendChild(h);
 for(const m of e.messages){
  const st=g.m[m.n]||(g.m[m.n]={fem:"",tem:"",red:"",black:"",unsure:""});
  const row=document.createElement("div");row.className="msg";
  const n=document.createElement("div");n.className="n";n.textContent=m.n;const w=document.createElement("div");w.className="who";w.textContent=m.who;const t=document.createElement("div");t.textContent=m.text;
  const ctl=document.createElement("div");ctl.className="ctl";
  ctl.append("Stage",sel([["","–"],[0,"0 none"],[1,"1 small"],[2,"2 clear"],[3,"3 feeds itself"],[4,"4 camps"]],st.fem,v=>{st.fem=v;save();refresh()},"Stage for message "+m.n),
   "Toxic words",sel([["","–"],[0,"0 none"],[2,"2 mild"],[3,"3 toxic"],[4,"4 very toxic"],[5,"5 danger"]],st.tem,v=>{st.tem=v;save();refresh()},"Toxic words for message "+m.n),
   chk("first S3",st.red,v=>{st.red=v;save()}),chk("danger starts",st.black,v=>{st.black=v;save()}),chk("unsure",st.unsure,v=>{st.unsure=v;save()}));
  row.append(n,w,t,ctl);card.appendChild(row)}
 const ex=document.createElement("div");ex.className="row";
 ex.append("Did anyone calm it down?",sel([["","–"],[0,"0 no"],[1,"1 someone tried"],[2,"2 eased by one stage"],[3,"3 calmed by two or more"],[4,"4 calmed and accepted"]],g.dem,v=>{g.dem=v;save();refresh()},"Calming level"),
  "Peace made?",sel([["","–"],[0,"0 no"],[1,"1 yes"]],g.res,v=>{g.res=v;save();refresh()},"Resolved"),"First toxic message number (3 or more, empty if none)");
 const ft=document.createElement("input");ft.type="number";ft.min=0;ft.max=e.messages.length-1;ft.value=g.ft;ft.style.width="70px";ft.setAttribute("aria-label","First toxic message number");ft.oninput=()=>{g.ft=ft.value;save()};ex.appendChild(ft);
 card.appendChild(ex);box.appendChild(card);window.scrollTo(0,0)}
function refresh(){const list=ids(),done=list.filter(filled).length;$("prog").textContent=done+" of "+list.length+" chats done";const o=$("jump").options[idx];if(o){o.textContent=(filled(list[idx])?"✓ ":"")+list[idx]}}
function csv(){
 const q=v=>{v=String(v==null?"":v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
 const rows=[["exchange","n","who","text","fem_stage","tem_level","red","black","patterns","unsure","dem_level","resolved","first_toxic_n"]];
 for(const id of ids()){const e=DATA[round][id],g=S[id];if(!g||!filled(id))continue;   // only finished chats are exported, so a blank is never read as calm
  e.messages.forEach((m,i)=>{const s=g.m[m.n]||{};rows.push([id,m.n,m.who,m.text,s.fem??"",s.tem??"",s.red||"",s.black||"","",(s.unsure||""),i===0?g.dem:"",i===0?g.res:"",i===0?g.ft:""])})}
 return rows.map(r=>r.map(q).join(",")).join("\n")+"\n"}
$("round").innerHTML=rounds.map(r=>'<option>'+r+'</option>').join("");
$("round").onchange=()=>{round=$("round").value;idx=0;render()};
$("prev").onclick=()=>{if(idx>0){idx--;render()}};$("next").onclick=()=>{if(idx<ids().length-1){idx++;render()}};
$("jump").onchange=()=>{idx=+$("jump").value;render()};
$("dl").onclick=()=>{const b=new Blob([csv()],{type:"text/csv"}),a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=(round.startsWith("Round 1")?"labels_round1":"labels_round2")+".csv";document.body.appendChild(a);a.click();a.remove()};
$("copy").onclick=async()=>{try{await navigator.clipboard.writeText(csv());$("copy").textContent="Copied"}catch(e){$("copy").textContent="Copy failed"}setTimeout(()=>$("copy").textContent="Copy CSV",1500)};
render();
</script></body></html>'''
open("label_tool.html", "w", encoding="utf-8").write(HTML.replace("__DATA__", json.dumps(DATA, ensure_ascii=False)))
print("label_tool.html", len(HTML) // 1024, "KB shell")
