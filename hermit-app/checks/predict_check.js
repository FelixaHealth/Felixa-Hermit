// Checks the page's predictive analytics model on made-up stage sequences. It pulls the model out of hermit-app/index.html, so it tests the code the page runs.
// Run: node hermit-app/checks/predict_check.js   (prints one JSON line)
const fs=require('fs'), path=require('path');
const src=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const a=src.indexOf(" let seed=12345; const rng=()=>"), b=src.indexOf(" /* tested on this chat: cut after every window");
if(a<0||b<0) throw new Error('model block not found in index.html');
let core=src.slice(a,b);
const consts=src.match(/HOR=4,MINW=4,DISC=([\d.]+),PRI_S=([\d.]+),PRI_STAY=([\d.]+),PRI_CA=([\d.]+),PRI_CB=([\d.]+),/);
if(!consts) throw new Error('constants not found');
core=core.slice(core.indexOf(' const nrm='));
core=core.replace(/ const stage=new Array[^\n]*\n/,'').replace(/ EXS\.forEach\(x=>\{ x\.pts[^\n]*\n/,'').replace(/ const lvl=\[\],inc=\[\],em=\[\];[^\n]*\n/,'').replace(/ const calm=w=>lvl\[w\]===0&&!inc\[w\];\n/,'');
const make=new Function('lvlIn','empIn','empOK',`
 const WIN=5,HOR=4,MINW=4,DISC=${consts[1]},PRI_S=${consts[2]},PRI_STAY=${consts[3]},PRI_CA=${consts[4]},PRI_CB=${consts[5]},nW=lvlIn.length;
 const lvl=lvlIn.slice(), inc=lvl.map(v=>v>=2?1:0), em=empIn||lvl.map(()=>0); const calm=w=>lvl[w]===0&&!inc[w];
 let seed=12345; const rng=()=>{ seed|=0; seed=seed+0x6D2B79F5|0; let t=Math.imul(seed^seed>>>15,1|seed); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; };
 ${core}
 return F;`);
const run=lvl=>{ const F=make(lvl,null,false), k=lvl.length; return {escalation:+F.escalation[k].p.toFixed(3),conflict:+F.conflict[k].p.toFixed(3),healthy:+F.healthy[k].p.toFixed(3)}; };
const out={
 calm6:run([0,0,0,0,0,0]), calm10:run(Array(10).fill(0)), calm20:run(Array(20).fill(0)),
 incident_now:run([0,0,0,0,0,0,0,0,0,2]), ladder:run([0,0,1,1,2,2,3,3]), conflict_half:run([0,2,0,2,2,0,2,2,3,2,2,3]), conflict_then_calm:run([0,2,3,2,0,0,0,0,0,0])
};
console.log(JSON.stringify(out));
