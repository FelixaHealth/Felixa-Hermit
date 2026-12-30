/* The first screen of /phantom/: the Phantom app's own welcome animation, drawn live on a canvas at any size - the floating Felixa F, PHANTOM under it
   standing still, constellations and code beams. There is no Start control. The drawing is the app's static/welcome-parallel.js (Felixa-Phantom); change
   it there first, then copy it here. A still picture for people who ask for less motion or for saved data. The stars around it are phantom-stars.js. */
(function () {
'use strict';
var sec = document.getElementById('phx-intro'); if (!sec) return;
var box = sec.querySelector('.phx-stage'); if (!box) return;
var reduce = false;
try { reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches || !!(navigator.connection && navigator.connection.saveData); } catch (e) { /* no media queries */ }
function picked(name) { var i = new Image(); i.onload = function () { if (reduce) draw(0); }; i.src = '/assets/phantom-welcome-' + name; return i; }
var stage = document.createElement('canvas'); stage.className = 'phx-live'; stage.setAttribute('aria-hidden', 'true'); box.appendChild(stage);
var logo = document.createElement('video'); logo.muted = true; logo.loop = true; logo.playsInline = true; logo.setAttribute('muted', ''); logo.setAttribute('playsinline', ''); logo.preload = 'auto';
if (!reduce) logo.src = '/assets/phantom-welcome-logo.mp4?v=1';
var still = picked('logo-still.webp?v=1'), matte = picked('logo-matte.png?v=1'), copyImg = picked('copy.png?v=2');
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
const W=m?540:1280,H=m?906:800,C=W/2,Y=m?326:327,S=180*(1+Math.sin(Math.min(1,t/5.25)*Math.PI/2)),locations=state(m)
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

/* the words decipher: gold code stands where each letter will be, and the letters turn real one after another, left to right.
   welcome-copy.png holds the heading and the two lines; BAND gives the rows of each (in that picture), CUTS the columns of each letter, so a real letter is the picture itself and nothing is drawn twice. */
var BAND = [[98, 158], [217, 249], [272, 305]], WHEN = [[.5, 1.1], [.9, 1.9], [1.2, 2.0]], CODE = '7402#9*6+8=5%31@4<>7?0&2/8:3{}5';
var CUTS = [[[523,573],[578,632],[637,684],[689,744],[749,790],[795,842],[847,917]],[[484,499],[502,519],[523,526],[531,535],[538,555],[557,572],[587,603],[608,623],[628,643],[648,663],[666,675],[678,695],[699,723],[738,763],[768,785],[788,803],[808,811],[815,825],[827,844],[848,858],[860,875],[887,904],[906,923],[927,942],[947,956]],[[411,427],[430,447],[452,476],[482,506],[511,526],[531,546],[551,555],[558,567],[570,587],[598,608],[610,627],[641,656],[658,675],[678,694],[698,715],[729,745],[749,765],[769,786],[790,806],[810,813],[818,835],[848,862],[865,880],[882,894],[896,913],[926,943],[946,961],[967,970],[974,978],[983,998],[1002,1019],[1023,1027]]];
function decipher(t, left, top) {
  if (!copyImg.complete || !copyImg.naturalWidth) return;
  var sc = copyImg.naturalWidth / 1440;
  for (var b = 0; b < 3; b++) {
    var cuts = CUTS[b], n = cuts.length, y0 = BAND[b][0] - 3, y1 = BAND[b][1] + 4, dy = top + y0 / 2, dh = (y1 - y0) / 2, st = WHEN[b][0], du = WHEN[b][1];
    if (t < st) continue;
    for (var i = 0; i < n; i++) {
      var x0 = cuts[i][0] - 2, x1 = cuts[i][1] + 3, at = st + du * ((i / (n - 1 || 1)) * .8 + ((i * 37 + b * 11) % 10) / 10 * .2);
      if (t >= at) { g.drawImage(copyImg, x0 * sc, y0 * sc, (x1 - x0) * sc, (y1 - y0) * sc, left + x0 / 2, dy, (x1 - x0) / 2, dh); continue; }
      g.save(); g.globalAlpha = Math.min(1, (t - st) * 4); g.fillStyle = '#ffcf69'; g.textAlign = 'center'; g.textBaseline = 'middle';
      g.font = b ? '13px Arial' : '700 30px Arial';
      g.fillText(CODE[(Math.floor(t * 14) * 7 + i * 13 + b * 5) % CODE.length], left + (x0 + x1) / 4, dy + dh / 2); g.restore();
    }
  }
}
/* the logo picture: the moving one once it is playing, its still until then (and when the person asks for less motion) */
function picture() {
  var src = !reduce && logo.readyState >= 2 ? logo : (still.complete && still.naturalWidth ? still : null);
  if (!src || !matte.complete) return;
  ctx.globalCompositeOperation = 'source-over'; ctx.clearRect(0, 0, 960, 960); ctx.drawImage(src, 0, 0, 960, 960);
  if (src === logo) { ctx.globalCompositeOperation = 'destination-in'; ctx.drawImage(matte, 0, 0); }
}
var g = stage.getContext('2d'), v = document.createElement('canvas'), ctx = v.getContext('2d');
v.width = v.height = 960;
var pt = null, epoch = 0, raf = 0, seen = true;
/* an upright screen (or a narrow one) gets the animation's own portrait layout, nothing cropped */
function fit() {
  var p = window.matchMedia('(max-aspect-ratio: 1/1)').matches || window.innerWidth <= 760;
  sec.style.setProperty('--nav-h', Math.round(box.getBoundingClientRect().top + window.pageYOffset) + 'px');
  if (p !== pt) { pt = p; stage.width = pt ? 1080 : 2560; stage.height = pt ? 1812 : 1600; g.setTransform(2, 0, 0, 2, 0, 0); }
  var W = box.clientWidth, H = box.clientHeight, ratio = pt ? 540 / 906 : 1280 / 800, cw = Math.min(pt ? 1.35 * W : W, H * ratio), ch = cw / ratio;
  stage.style.cssText = 'position:absolute;width:' + cw + 'px;height:' + ch + 'px;left:' + (W - cw) / 2 + 'px;top:' + (H - ch) / 2 + 'px';
}
function draw(now) {
  var t = reduce ? 12 : (now - epoch) / 1000;
  picture();
  g.save(); paint(g, v, t, pt, true); g.restore();
  decipher(t, pt ? -90 : 280, pt ? 530 : 500);
}
function loop(now) { draw(now); raf = seen ? requestAnimationFrame(loop) : 0; }
function play() {
  if (reduce) { draw(0); return; }
  if (raf || !seen) return;
  var q = logo.play(); if (q && q.catch) q.catch(function () { /* the still stays */ });
  raf = requestAnimationFrame(loop);
}
function pause() { if (raf) cancelAnimationFrame(raf); raf = 0; logo.pause(); }
fit(); epoch = performance.now(); play();
window.addEventListener('resize', function () { fit(); if (reduce) draw(0); });
document.addEventListener('visibilitychange', function () { if (document.hidden) pause(); else play(); });
if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { seen = es[0].isIntersecting; if (seen) play(); else pause(); }).observe(box);
})();
