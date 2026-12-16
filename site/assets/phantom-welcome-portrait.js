/* Phantom welcome for upright phones: the Phantom app's own portrait layout (540 x 906), drawn live on a canvas, so nothing is cut. The drawing code is the app's (static/welcome-parallel.js). */
(function () {
"use strict";
var reduce = false; try { reduce = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (e) {}
var offset=0;var queue=[2,3,0,1,3,2],step=1.95
function watch(t,k){
 const slot=Math.floor((t-3.5)/step)
 while(queue.length+offset<=slot){
 const opts=[0,1,2,3].filter(i=>!queue.slice(-2).includes(i))
 queue.push(opts.find(i=>!queue.slice(-5).includes(i))??opts[Math.floor(Math.random()*2)])
 }
 if(queue.length>30){offset+=queue.length-20;queue.splice(0,queue.length-20)} 
 const smooth=x=>.5-.5*Math.cos(Math.PI*Math.min(1,Math.max(0,x)))
 for(let j=slot;j>=Math.max(0,slot-2);j--){
 if(queue[j-offset]===k){
 let a=t-3.5-j*step
 return [smooth(a/.83)*(1-smooth((a-4.1)/1.32)),a]
 }}
 return [0,0]
}
const tau=2*Math.PI, gold='#ffcf69', ivory='#fff2cb',base='#242e22'
let seed=777
function rnd(){seed=seed*16807%2147483647;return seed/2147483647}
const stars=Array.from({length:870},()=>[rnd(),rnd(),rnd(),rnd()*tau])

const maps=[
[[0,0],[-48,-40],[-106,-18],[-126,27],[-65,34],[21,-62],[73,-43],[108,7],[53,27]],
[[0,0],[-49,-18],[-105,4],[-86,-54],[-25,-78],[55,-51],[95,-13],[126,-36],[60,33]],
[[0,0],[-54,-51],[-91,-27],[-122,16],[-67,35],[19,-66],[94,-56],[113,-6],[49,32]],
[[0,0],[-57,-63],[-113,-47],[-87,2],[-42,29],[26,-45],[68,-72],[115,-26],[75,20]]]
function state(m){return m?[[119,124],[421,124],[421,560],[119,560]]:[[248,206],[1032,206],[1032,493],[248,493]]}
function paint(g,vid,t,m,ui){
const W=m?540:1280,H=m?906:800,C=W/2,Y=m?326:327,S=287*(1+Math.sin(Math.min(1,t/5.25)*Math.PI/2)),locations=state(m)
function circle(x,y,r,color){g.beginPath();g.arc(x,y,r,0,tau);g.fillStyle=color;g.fill()}
function halo(x,y,r,strength){let gr=g.createRadialGradient(x,y,0,x,y,r);gr.addColorStop(0,'rgba(255,191,70,'+strength+')');gr.addColorStop(1,'rgba(255,165,15,0)');circle(x,y,r,gr)}
function line(points,color,w){g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.strokeStyle=color;g.lineWidth=w;g.stroke()}
function spark(x,y,r){halo(x,y,r*5,.27);g.beginPath();for(let i=0;i<8;i++){let a=i*tau/8,b=i%2?r*.35:r*2.7;g.lineTo(x+b*Math.cos(a),y+b*Math.sin(a))}g.closePath();g.fillStyle=gold;g.fill();circle(x,y,.59*r,'#fffcea')}
function label(txt,x,y,font,color){g.font=font;g.textAlign='center';g.textBaseline='middle';g.fillStyle=color;g.fillText(txt,x,y)}
g.fillStyle=base;g.fillRect(0,0,W,H)

for(let [a,b,r,p] of stars){
let x=a*W,y=b*H
if(y>H-250&&Math.abs(x-C)<335||m&&r<.5)continue
g.globalAlpha=Math.max(0,(.5+.45*Math.sin(t*tau/3.4*(1+Math.floor(r*3))+p))*(.4+.6*r))
if(r>.965)spark(x,y,1.3+r);else circle(x,y,.3+.91*r,ivory)
}g.globalAlpha=1
g.drawImage(vid,C-S/2,Y-S/2,S,S);g.save();let at=((t-3.5)/2.3+2)%4;
const clamp=x=>Math.min(1,Math.max(0,x)),ease=x=>clamp(x)**2*(3-2*clamp(x))
for(let k=0;k<4;k++){
let [zoom,phase]=watch(t,k);if(!zoom)continue;g.save();g.globalAlpha=zoom*zoom;let [x,y]=locations[k],sign=x<C?-1:1,up=k<2?-1:1
let progress=phase/5.5,reach=.12+.88*ease(phase/.65),power=.52+.32*Math.sin(phase*2.24)
let [fx,fy]=[[273,503],[713,537],[654,559],[263,539]][k]
let ax=C+(fx/960-.5)*S,ay=Y+(fy/960-.5)*S
function curve(f){let q=1-f;if(m)return [ax+(x-ax)*f-sign*4*q*f*(up<0?-81:-65),ay+(y-ay)*f*f*(3-2*f)];return [ax+(x-ax)*(f*.83+.17*f*f),ay+(y-ay)*f*f*(3-2*f)+up*4*q*f*(up>0?-9:19)]}
if(reach>.001){
const glyphs="7402#9*6+8=5%31@4<>7?0&2/8:3{}5",path=[curve(0)],dist=[0]
for(let n=1;n<=90;n++){let [a,b]=curve(n/90),[c,d]=path[n-1];path.push([a,b]);dist.push(dist[n-1]+Math.hypot(a-c,b-d))}
let length=dist[90]-28,step=m?11.6:10.8,travel=progress*6*26
for(let n=-17;n<44;n++){
let d=n*step+travel
if(d<4||d>length*reach)continue
let h=dist.findIndex(l=>l>=d),u=(h-1+(d-dist[h-1])/(dist[h]-dist[h-1]))/90
let [px,py]=curve(u),[vx,vy]=curve(u+.001)
let seed=Math.sin(71*n+41*k+Math.floor(progress*15+Math.sin(n*42))*137)*45971.324
let symbol=glyphs[Math.floor((seed-Math.floor(seed))*glyphs.length)]
let pulse=Math.pow(.5+.5*Math.cos(tau*(d/length-progress*1.85)),4)
g.save();g.globalAlpha=zoom*clamp((d-3)/7)*clamp((length*reach-d)/13)*(.78+.22*pulse)
g.translate(px,py)
g.rotate(.46*Math.atan2((vy-py)*sign,(vx-px)*sign))
if(pulse>.4)halo(0,0,13,pulse*.16)
label(symbol,0,0,m?'11px Arial':'10px Arial',pulse>.57?'#fff4c2':'#ffcf65')
g.restore()
}
g.globalAlpha=zoom*ease(reach*3);halo(ax,ay,11,.43);spark(ax,ay,1.45);g.globalAlpha=zoom*1}
g.globalAlpha=zoom;g.save();g.translate(x,y);let scale=m?.76:1;g.scale(scale,scale)
halo(0,0,132,.04+.17*power)
let pts=maps[k]
g.globalAlpha=zoom*(.49+.48*power)
for(let path of [[0,1,2,3,4,0,5,6,7,8,0],[1,5],[2,4],[6,8]])line(path.map(i=>pts[i]),gold,.74)
g.globalAlpha=zoom*1
pts.slice(1).forEach(([a,b],i)=>{let f=.5+.5*Math.cos((i+1)*4+t*tau/3);let pulse=power*Math.exp(-(((progress-.32)*16-i)**2)/1.7)
spark(a,b,1.65+f+power*.6+pulse*2.2);if(power>0)halo(a,b,21,power*.18+pulse*.48)})
circle(0,0,29,base);halo(0,0,40,.12+.55*power)
g.lineWidth=1.35;g.strokeStyle=power>.3?ivory:gold;g.beginPath();g.arc(0,0,28,0,tau);g.stroke()
g.lineCap='round'
for(let side of [-1,1,0]){let a=side*10,b=side?-3:-8,r=side?3.3:4.4
circle(a,b,r,ivory);g.beginPath();g.arc(a,side?10:9,side?6:8,Math.PI,tau);g.fillStyle=ivory;g.fill()}
if(power>0){g.globalAlpha=zoom*power*.25;g.beginPath();g.arc(0,0,33+8*power,0,tau);g.stroke();g.globalAlpha=zoom*1}
g.restore();g.restore()}
g.restore()}

var cv = null, g = null, v = document.createElement("canvas"), ctx = v.getContext("2d"), frog = null, matte = null, copyImg = null, uiImg = null, startBtn = null;
var running = false, raf = 0, epoch = 0, ready = false, still = false, onStart = null, mobile = true;
v.width = v.height = 960;
/* Resolve symbols into the original text once; keep the final message stable. */
function decipherText(text,x,y,maxWidth,t,start,duration,finalColor) {
  if(reduce || still || t >= start+duration){g.fillStyle=finalColor;g.fillText(text,x,y,maxWidth);return;}
  if(t<start)return;
  const chars=Array.from(text), widths=chars.map(ch=>g.measureText(ch).width);
  const total=widths.reduce((a,b)=>a+b,0), scale=Math.min(1,maxWidth/Math.max(1,total));
  const glyphs="0123456789#%+<>?*∆∞";
  const phase=Math.max(0,Math.min(1,(t-start)/duration));
  let left=x-total*scale/2;
  g.save();
  g.translate(left,y);g.scale(scale,1);
  let dx=0;
  chars.forEach((ch,i)=>{
    if(ch!==" "){
      const resolved=phase >= (i+1)/chars.length;
      const seed=(Math.floor((t-start)*11)*17+i*13+Math.floor(i*i*3.7))%glyphs.length;
      g.fillStyle=resolved?finalColor:"#E6C782";
      g.fillText(resolved?ch:glyphs[seed],dx+widths[i]/2,0,Math.max(1,widths[i]));
    }
    dx+=widths[i];
  });
  g.restore();
}
function frame(t) {
  ctx.globalCompositeOperation = "source-over"; ctx.drawImage(frog, 0, 0);
  ctx.globalCompositeOperation = "destination-in"; ctx.drawImage(matte, 0, 0);
  g.setTransform(2, 0, 0, 2, 0, 0); g.clearRect(0, 0, mobile ? 540 : 1280, mobile ? 906 : 800);
  var k = Math.min(1, Math.max(0, (t - 3.2) / 1));
  g.save(); paint(g, v, t, mobile, false); g.restore();
  g.globalAlpha = k;
  var cx = mobile ? 270 : 640, y = mobile ? 635 : 590;
  g.save(); g.textAlign = "center"; g.textBaseline = "middle";
  g.font = mobile ? "800 52px Arial, sans-serif" : "800 72px Arial, sans-serif";
  var grad = g.createLinearGradient(0,y-35,0,y+35); grad.addColorStop(0,"#ffffff"); grad.addColorStop(1,"#e7efdc");
  g.fillStyle = grad; g.shadowColor = "rgba(0,0,0,.28)"; g.shadowBlur = 9;
  decipherText("WELCOME",cx,y,mobile ? 365 : 880,t,3.2,1.7,grad);
  g.shadowBlur = 0;
  g.font = mobile ? "500 23px Arial, sans-serif" : "500 30px Arial, sans-serif";
  g.fillStyle = "#eef2e8";
  var lines = mobile ? ["Felixa Phantom monitors","your community to keep","people safe online."] : ["Felixa Phantom monitors your community","to keep people safe online."];
  lines.forEach(function(line,i){decipherText(line,cx,y+(mobile?54:66)+i*(mobile?32:39),mobile?365:980,t,4.1+i*.7,2.1,"#eef2e8")});
  g.restore(); g.globalAlpha = 1;
  if (startBtn) startBtn.hidden = t < 3.5;
}
function tick(now) {
  if (!running) return;
  if (frog.readyState >= 2 && matte.complete && copyImg.complete) { frame(reduce || still ? 12 : (now - epoch) / 1000); if (still) { running = false; return; } }
  raf = requestAnimationFrame(tick);
}
window.PhantomPortrait = {
  /* parts: {canvas, frog, matte, copy, ui, start}; draws until stop() */
  start: function (p, opts) {
    cv = p.canvas; g = cv.getContext("2d"); frog = p.frog; matte = p.matte; copyImg = p.copy; uiImg = p.ui; startBtn = p.start; still = !!(opts && opts.still);
    mobile = !(opts && opts.mobile === false); cv.width = mobile ? 1080 : 2560; cv.height = mobile ? 1812 : 1600;
    if (raf) cancelAnimationFrame(raf); running = true; epoch = performance.now();
    try { frog.currentTime = 0; var q = frog.play(); if (q && q.catch) q.catch(function () {}); } catch (e) {}
    raf = requestAnimationFrame(tick);
  },
  stop: function () { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; try { frog.pause(); } catch (e) {} }
};
})();
