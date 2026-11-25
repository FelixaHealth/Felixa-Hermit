"""Builds teach_screen.html: a separate, local-only screen to review the AI reader's answers and export clean teaching data for fine-tuning the local Ollama model.
One file, works offline, no server, nothing is sent anywhere. It loads the engine's teaching file (hermit_teacher.jsonl: layer, system, user, answer) or the made-up sample."""
import json
demo = [json.loads(l) for l in open("data/teach_sample.jsonl", encoding="utf-8")][:6]
HTML = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Teach the local AI</title>
<style>
:root{--bg:#f6f7f5;--panel:#fff;--ink:#1d2523;--mute:#5d6a66;--line:#d6dcd9;--acc:#1f6f6a;--ok:#2e7d4f;--bad:#b3392f;--warn:#b7791f;--chip:#e8efed;--f:system-ui,-apple-system,"Segoe UI",sans-serif}
@media(prefers-color-scheme:dark){:root{--bg:#121816;--panel:#1a2220;--ink:#e6ecea;--mute:#9aa8a3;--line:#2f3d39;--acc:#58b8b0;--ok:#5cc18a;--bad:#ef7d72;--warn:#e0b04f;--chip:#243230;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 var(--f)}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;z-index:3}
button,select,input[type=text]{height:28px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink);font:inherit;font-size:13px;padding:0 8px}
button{cursor:pointer}button.primary{background:var(--acc);color:#fff;border-color:var(--acc)}button.on-right{background:var(--ok);color:#fff;border-color:var(--ok)}button.on-wrong{background:var(--bad);color:#fff;border-color:var(--bad)}button.on-unsure{background:var(--warn);color:#fff;border-color:var(--warn)}
button:focus-visible,select:focus-visible,input:focus-visible,textarea:focus-visible{outline:2px solid var(--acc)}
.layout{display:grid;grid-template-columns:230px 1fr;gap:12px;max-width:1180px;margin:0 auto;padding:12px}
@media(max-width:820px){.layout{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:0 0 12px}
#list{max-height:78vh;overflow:auto}.item{display:flex;justify-content:space-between;gap:6px;padding:5px 6px;border-radius:6px;cursor:pointer;font-size:13px}.item:hover,.item.sel{background:var(--chip)}.done{color:var(--ok)}
.pill{display:inline-block;padding:0 8px;border-radius:10px;background:var(--chip);font-size:12px;line-height:20px}
.msg{padding:7px 0;border-top:1px solid var(--line)}.msg:first-child{border-top:0}.top{display:flex;gap:8px;align-items:flex-start}.n{color:var(--mute);width:34px;flex:none}.who{font-weight:600;width:44px;flex:none}.ctx{color:var(--mute)}
.verd{display:flex;gap:4px;margin-left:auto;flex:none}
.ent{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0 0 86px;padding:6px 8px;border:1px dashed var(--line);border-radius:6px}
.help{color:var(--mute);font-size:13px}textarea{width:100%;min-height:150px;font:12px/1.4 ui-monospace,Menlo,monospace;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:8px}
.warn{color:var(--warn)}details summary{cursor:pointer;height:28px;display:flex;align-items:center}
</style></head><body>
<header>
 <input type="file" id="file" accept=".jsonl,.json,.txt" aria-label="Load teaching file" style="max-width:230px">
 <button id="sample">Try the sample</button>
 <span id="stat" class="pill"></span>
 <button id="dlTrain" class="primary">Download training file</button><button id="dlFixed">Download corrected file</button><button id="dlLog">Download review log</button>
</header>
<div class="layout">
<aside class="card"><div class="help" style="margin-bottom:6px">Examples</div><div id="list"></div></aside>
<main>
<details><summary>How this works (read once)</summary><div class="card help">
The engine saves masked teaching examples while the AI reads a chat: the lines the AI saw and the answer it gave. Names are replaced by P1, P2 and so on. This screen is for you to check and correct that answer. Everything stays on this computer: the page sends nothing anywhere.<br><br>
For each message, look at what the AI found. Press <b>Right</b> if it is correct, <b>Wrong</b> if not, <b>Not sure</b> if you cannot tell. Fix the sign on the spot: change the code, the strength (0 none, 1 mild, 2 clear attack, 3 severe) or who it is aimed at, remove a sign, or add one the AI missed. A message with no sign is also an answer: press Right if the AI was correct to find nothing.<br>
When every message of an example has an answer, press <b>Save this example</b>. Only saved examples without any "Not sure" go into the <b>training file</b> (chat format, accepted by common fine-tuning tools for Ollama models). The <b>corrected file</b> keeps the engine's own format. The <b>review log</b> holds only numbers and codes (no text): how often the AI was right or wrong, by code.<br><br>
Check before you load: the file must be masked (P1, P2 instead of names). If you see a real name, an email or a phone number, do not use the example: the page warns you when it sees something that looks like one.
</div></details>
<div id="view"></div>
</main></div>
<script>
const CODES=["ESC-01","ESC-02","ESC-03","ESC-04","ESC-05","ESC-06","ESC-07","ESC-10","ESC-14","BND"];
const CODE_HELP={"ESC-01":"dismisses","ESC-02":"personal attack","ESC-03":"taunt","ESC-04":"demand after a no","ESC-05":"ridicule","ESC-06":"threat or coercion","ESC-07":"punishes disagreement","ESC-10":"asks to exclude","ESC-14":"apology or repair","BND":"refusal or stop"};
const STANCES=["endorsed","quoted","reported","rejected","negated","fiction","humour","unknown"];
const DEMO=__DEMO__;
let EX=[],cur=0;const $=id=>document.getElementById(id);
const KEY="teach_screen_v1";let SAVED={};try{SAVED=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
function hash(s){let h=5381;for(let i=0;i<s.length;i++)h=((h<<5)+h+s.charCodeAt(i))|0;return String(h>>>0)}
function persist(){try{localStorage.setItem(KEY,JSON.stringify(SAVED))}catch(e){}}
function parse(o){
 const e={layer:o.layer||"",system:o.system||"",user:o.user||"",answer:o.answer||"",id:hash((o.user||"")+(o.layer||""))};
 e.lines=[];const a=e.user.indexOf("\nCONVERSATION START\n"),b=e.user.indexOf("\nCONVERSATION END");   // the intro sentence also names the markers, so match them on their own lines
 if(a>=0&&b>a)for(const ln of e.user.slice(a+20,b).split("\n")){const m=ln.match(/^\[(-?\d+)\]\s+(\S+?):\s?(.*?)(?:\s+\(answers \[(-?\d+)\]\))?$/);if(m)e.lines.push({n:+m[1],who:m[2],text:m[3],reply:m[4]})}
 let j=null;try{j=JSON.parse(e.answer)}catch(x){}
 e.orig=j;e.struct=!!(j&&Array.isArray(j.r)&&e.lines.length);
 if(e.struct){e.read=j.r.map(r=>r.n);e.ents={};e.verdict={};for(const r of j.r){e.ents[r.n]=(r.e||[]).map(x=>({c:x.c,i:x.i,to:x.to||"",s:x.s||"unknown"}))}}
 else{e.raw=e.answer;e.rawVerdict=""}
 const s=SAVED[e.id];if(s){e.ents=s.ents||e.ents;e.verdict=s.verdict||e.verdict;e.saved=!!s.saved;e.raw=s.raw??e.raw;e.rawVerdict=s.rawVerdict||""}
 e.mask=/[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}[\s.-]?\d{3,4}[\s.-]?\d{3,4}\b/.test(e.user.replace(/\[\d+\]/g,""));
 return e}
function load(text){EX=text.split(/\r?\n/).filter(x=>x.trim()).map(l=>{try{return parse(JSON.parse(l))}catch(x){return null}}).filter(Boolean);cur=0;draw()}
function answerOf(e){if(!e.struct)return e.raw;return JSON.stringify({seen:Math.max(...e.read),r:e.read.map(n=>({n,e:(e.ents[n]||[]).map(x=>{const o={c:x.c,i:+x.i,s:x.s};if(x.to)o.to=x.to;return o})}))})}
function complete(e){const v=x=>x==="right"||x==="wrong"||x==="unsure";if(!e.struct)return v(e.rawVerdict);return e.read.every(n=>v(e.verdict[n]))}
function unsure(e){return e.struct?e.read.some(n=>e.verdict[n]==="unsure"):e.rawVerdict==="unsure"}
function changed(e){return e.struct&&answerOf(e)!==JSON.stringify({seen:e.orig.seen,r:e.orig.r.map(r=>({n:r.n,e:(r.e||[]).map(x=>{const o={c:x.c,i:+x.i,s:x.s||"unknown"};if(x.to)o.to=x.to;return o})}))})}
function store(e){SAVED[e.id]={ents:e.ents,verdict:e.verdict,saved:e.saved,raw:e.raw,rawVerdict:e.rawVerdict};persist()}
function mk(tag,props,...kids){const x=document.createElement(tag);Object.assign(x,props||{});for(const k of kids)x.append(k);return x}
function sel(opts,val,cb,label){const s=mk("select",{});s.setAttribute("aria-label",label);for(const o of opts){const t=Array.isArray(o)?o:[o,o];const p=mk("option",{value:t[0],textContent:t[1]});if(String(val)===String(t[0]))p.selected=true;s.append(p)}s.onchange=()=>cb(s.value);return s}
function draw(){
 const L=$("list");L.innerHTML="";EX.forEach((e,i)=>{const d=mk("div",{className:"item"+(i===cur?" sel":""),onclick:()=>{cur=i;draw()}});d.append(mk("span",{textContent:"#"+(i+1)+" "+e.layer+(e.struct?" · "+e.read.length+" msgs":"")}),mk("span",{className:e.saved?"done":"",textContent:e.saved?"✓":""}));L.append(d)});
 const saved=EX.filter(e=>e.saved),ok=saved.filter(e=>!unsure(e));
 $("stat").textContent=saved.length+" of "+EX.length+" saved · "+ok.length+" usable for training";
 const V=$("view");V.innerHTML="";if(!EX.length){V.append(mk("div",{className:"card help",textContent:"Load a teaching file (hermit_teacher.jsonl) with the button at the top, or press Try the sample."}));return}
 const e=EX[cur],card=mk("div",{className:"card"});
 card.append(mk("div",{className:"help",textContent:"Example #"+(cur+1)+" · layer: "+e.layer+(e.saved?" · saved":"")}));
 if(e.mask)card.append(mk("div",{className:"warn",textContent:"This example may contain an email or phone number. Do not use it unless it is masked."}));
 if(e.struct){
  const all=mk("button",{textContent:"Mark every message Right",onclick:()=>{e.read.forEach(n=>{if(!e.verdict[n])e.verdict[n]="right"});store(e);draw()}});const bar=mk("div",{style:"margin:6px 0"});bar.append(all);card.append(bar);
  const speakers=[...new Set(e.lines.map(l=>l.who))];
  for(const l of e.lines){
   const isRead=e.read.includes(l.n),row=mk("div",{className:"msg"}),top=mk("div",{className:"top"});
   top.append(mk("div",{className:"n",textContent:l.n}),mk("div",{className:"who",textContent:l.who}),mk("div",{className:isRead?"":"ctx",textContent:l.text+(isRead?"":"  (context)")}));
   if(isRead){const v=mk("div",{className:"verd"});for(const[k,t]of[["right","Right"],["wrong","Wrong"],["unsure","Not sure"]]){v.append(mk("button",{textContent:t,className:e.verdict[l.n]===k?"on-"+k:"",onclick:()=>{e.verdict[l.n]=e.verdict[l.n]===k?"":k;e.saved=false;store(e);draw()}}))}top.append(v)}
   row.append(top);
   if(isRead){
    (e.ents[l.n]||[]).forEach((x,idx)=>{const en=mk("div",{className:"ent"});
     en.append(sel(CODES.map(c=>[c,c+" "+CODE_HELP[c]]),x.c,v=>{x.c=v;e.saved=false;store(e)},"Code"),"strength",sel([0,1,2,3],x.i,v=>{x.i=+v;e.saved=false;store(e)},"Strength"),"aimed at",sel([["","nobody"],...speakers],x.to,v=>{x.to=v;e.saved=false;store(e)},"Aimed at"),sel(STANCES,x.s,v=>{x.s=v;e.saved=false;store(e)},"Stance"),mk("button",{textContent:"Remove",onclick:()=>{e.ents[l.n].splice(idx,1);e.saved=false;store(e);draw()}}));row.append(en)});
    row.append(mk("div",{style:"margin:6px 0 0 86px"},mk("button",{textContent:"Add a sign the AI missed",onclick:()=>{(e.ents[l.n]=e.ents[l.n]||[]).push({c:"ESC-01",i:1,to:"",s:"endorsed"});e.saved=false;store(e);draw()}})));
   }
   card.append(row)}
 }else{
  card.append(mk("div",{className:"help",textContent:"This layer is shown as raw text. Check and edit the answer, then mark it."}),mk("div",{className:"help",textContent:"Chat shown to the AI:"}),mk("textarea",{readOnly:true,value:e.user}),mk("div",{className:"help",textContent:"The AI's answer (editable JSON):"}));
  const t=mk("textarea",{value:e.raw,oninput:()=>{e.raw=t.value;e.saved=false;store(e)}});card.append(t);
  const v=mk("div",{className:"verd",style:"margin:6px 0"});for(const[k,tt]of[["right","Right"],["wrong","Wrong (corrected above)"],["unsure","Not sure"]])v.append(mk("button",{textContent:tt,className:e.rawVerdict===k?"on-"+k:"",onclick:()=>{e.rawVerdict=e.rawVerdict===k?"":k;e.saved=false;store(e);draw()}}));card.append(v)}
 const foot=mk("div",{className:"msg"});const need=!complete(e);
 foot.append(mk("button",{className:"primary",textContent:"Save this example",onclick:()=>{if(!complete(e)){alert("Give every message an answer first: Right, Wrong or Not sure. An example with Not sure stays out of the training file.");return}if(e.struct===false){try{JSON.parse(e.raw)}catch(x){alert("The answer is not valid JSON.");return}}e.saved=true;store(e);if(cur<EX.length-1)cur++;draw()}}),mk("span",{className:"help",textContent:need?"  Waiting for an answer on every message.":(unsure(e)?"  Contains Not sure: kept out of the training file.":"  Ready to save.")}));
 card.append(foot);V.append(card)}
function down(name,text){const b=new Blob([text],{type:"application/jsonl"}),a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=name;document.body.appendChild(a);a.click();a.remove()}
function ok(){return EX.filter(e=>e.saved&&!unsure(e)&&complete(e))}
$("dlTrain").onclick=()=>{const rows=ok().map(e=>JSON.stringify({messages:[{role:"system",content:e.system},{role:"user",content:e.user},{role:"assistant",content:answerOf(e)}]}));if(!rows.length){alert("No saved example is ready yet.");return}down("teach_training.jsonl",rows.join("\n")+"\n")};
$("dlFixed").onclick=()=>{const rows=ok().map(e=>JSON.stringify({layer:e.layer,system:e.system,user:e.user,answer:answerOf(e)}));if(!rows.length){alert("No saved example is ready yet.");return}down("teach_corrected.jsonl",rows.join("\n")+"\n")};
$("dlLog").onclick=()=>{const rows=EX.filter(e=>e.saved).map(e=>{const o={layer:e.layer,example:e.id,usable:!unsure(e),changed:changed(e)};if(e.struct){o.right=e.read.filter(n=>e.verdict[n]==="right").length;o.wrong=e.read.filter(n=>e.verdict[n]==="wrong").length;o.not_sure=e.read.filter(n=>e.verdict[n]==="unsure").length;o.codes_found={};for(const n of e.read)for(const x of e.ents[n]||[])o.codes_found[x.c]=(o.codes_found[x.c]||0)+1;o.wrong_messages=e.read.filter(n=>e.verdict[n]==="wrong")}else o.verdict=e.rawVerdict;return JSON.stringify(o)});if(!rows.length){alert("Nothing saved yet.");return}down("teach_review_log.jsonl",rows.join("\n")+"\n")};
$("file").onchange=async ev=>{const fs=[...ev.target.files];let t="";for(const f of fs)t+=(await f.text())+"\n";load(t)};
$("sample").onclick=()=>{EX=DEMO.map(parse);cur=0;draw()};
draw();
</script></body></html>'''
open("teach_screen.html", "w", encoding="utf-8").write(HTML.replace("__DEMO__", json.dumps(demo, ensure_ascii=False)))
print("teach_screen.html", round(len(HTML.replace("__DEMO__", json.dumps(demo))) / 1024), "KB")
