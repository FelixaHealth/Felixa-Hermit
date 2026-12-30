/* Felixa Hermit website: navigation, reveal on scroll, counters, the stage demo, tabs, library filters, the floating globe and the access request. No library. */
(function(){
  'use strict';
  var $=function(s,r){return (r||document).querySelector(s);}, $$=function(s,r){return [].slice.call((r||document).querySelectorAll(s));};
  var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* navigation */
  var burger=$('.burger'), links=$('.nav .links');
  if(burger) burger.addEventListener('click',function(){ var o=links.classList.toggle('open'); burger.setAttribute('aria-expanded',o); });
  $$('.nav .links a').forEach(function(a){ a.addEventListener('click',function(){ links.classList.remove('open'); }); });

  /* reading progress */
  var bar=$('.progress');
  function onScroll(){ var h=document.documentElement; var m=h.scrollHeight-h.clientHeight; if(bar) bar.style.width=(m>0?Math.min(100,h.scrollTop/m*100):0)+'%'; }
  addEventListener('scroll',onScroll,{passive:true}); onScroll();

  /* reveal on scroll and counters */
  function count(el){
    var to=+el.dataset.to, suf=el.dataset.suf||'', t0=null, d=1400;
    if(reduce){ el.textContent=to+suf; return; }
    function f(t){ if(!t0) t0=t; var p=Math.min(1,(t-t0)/d), e=1-Math.pow(1-p,3); el.textContent=Math.round(to*e)+suf; if(p<1) requestAnimationFrame(f); }
    requestAnimationFrame(f);
  }
  if('IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){ es.forEach(function(e){ if(!e.isIntersecting) return; e.target.classList.add('in'); $$('[data-to]',e.target).forEach(count); if(e.target.dataset&&e.target.dataset.to) count(e.target); io.unobserve(e.target); }); },{threshold:.15});
    $$('.rv').forEach(function(n){ io.observe(n); });
  } else { $$('.rv').forEach(function(n){ n.classList.add('in'); }); $$('[data-to]').forEach(count); }

  /* background: slow drifting embers */
  var cv=$('#bgfx');
  if(cv&&!reduce){
    var cx=cv.getContext('2d'), P=[], W=0, H=0, N=46;
    function size(){ W=cv.width=innerWidth; H=cv.height=innerHeight; }
    size(); addEventListener('resize',size);
    for(var i=0;i<N;i++) P.push({x:Math.random(),y:Math.random(),r:Math.random()*1.8+.4,s:Math.random()*.00022+.00006,a:Math.random()*.5+.15});
    (function tick(){
      cx.clearRect(0,0,W,H);
      P.forEach(function(p){ p.y-=p.s*16; if(p.y<-.02){ p.y=1.02; p.x=Math.random(); } cx.beginPath(); cx.fillStyle='rgba(255,'+(150+(p.r*40|0))+',40,'+p.a+')'; cx.arc(p.x*W,p.y*H,p.r,0,6.283); cx.fill(); });
      requestAnimationFrame(tick);
    })();
  }

  /* tabs */
  $$('[data-tabs]').forEach(function(box){
    var tabs=$$('.tab',box), panels=$$('.panel',box);
    function pick(i){ tabs.forEach(function(t,j){ t.setAttribute('aria-selected',j===i); }); panels.forEach(function(p,j){ p.classList.toggle('on',j===i); }); }
    tabs.forEach(function(t,i){ t.addEventListener('click',function(){ pick(i); }); t.addEventListener('keydown',function(e){ var k=e.key; if(k==='ArrowRight'||k==='ArrowLeft'){ var n=(i+(k==='ArrowRight'?1:tabs.length-1))%tabs.length; tabs[n].focus(); pick(n); e.preventDefault(); } }); });
    var h=location.hash.slice(1), at=tabs.findIndex?tabs.findIndex(function(t){return t.dataset.k===h;}):-1; pick(at>=0?at:0);
  });

  /* library and blog filters */
  $$('[data-filter]').forEach(function(box){
    var btns=$$('.tab',box), items=$$(box.dataset.filter);
    btns.forEach(function(b){ b.addEventListener('click',function(){ btns.forEach(function(x){ x.setAttribute('aria-selected',x===b); }); items.forEach(function(it){ it.classList.toggle('hide',b.dataset.k!=='all'&&it.dataset.k!==b.dataset.k); }); }); });
  });

  /* the stage demo: a short chat, and the stage Hermit reads after each message */
  var CHAT=[
    ['Rae','Pull starts at 8. Everyone buffed?',0,'Quiet. Nothing to read yet. This is the baseline.'],
    ['Mia','Buffed and ready.',0,'Still quiet. Short, friendly, on task.'],
    ['Dev','Wait, who changed the loot rules?',1,'Tension. A question with an edge. Nobody is hostile yet, and the mood has shifted.'],
    ['Rae','Same as last week. Check the pinned post.',1,'Tension holds. The answer sends Dev away to look for himself.'],
    ['Dev','Nobody told me. Typical.',2,'Incident. "Typical" is the first hostile message. The conversation now has a target.'],
    ['Mia','Maybe read the pinned post for once lol',2,'Hitting back. A second person joins in, and the tone matches.'],
    ['Dev','Says the person who wiped us twice yesterday.',3,'Escalation. The old grievance returns, and the hostility starts to feed itself.'],
    ['Rae','Both of you, stop.',3,'A third person steps in. The stage holds at Escalation. The order alone does not calm anyone.'],
    ['Dev','You always take her side. This guild is a joke.',4,'Breakdown. The attack widens from one person to the whole group.'],
    ['Rae','Fair. I should have said the rules in voice too. Can we reset before the pull?',3,'Calming. Rae names her part and offers a next step. The stage falls by one.'],
    ['Mia','Sorry, Dev. That was a cheap shot.',2,'Repair. An apology, and Dev can accept it or hit back.'],
    ['Dev','Yeah. Okay. Let’s pull.',1,'Calmed. The other side accepts, and the chat is back near the baseline.']
  ];
  var SN=['Quiet','Tension','Incident','Escalation','Breakdown'], SC=['#8E8A7A','#FFE08A','#FFB347','#FF7A3D','#F2402F'];
  $$('[data-demo]').forEach(function(box){
    var chat=$('.chat',box), range=$('.range',box), pill=$('.stage-pill',box), nm=$('.stage-name',box), note=$('.stage-note',box), sp=$('svg.spark',box), lad=$('.ladder',box), play=$('.play',box), n=0, timer=null;
    CHAT.forEach(function(m,i){ var d=document.createElement('div'); d.className='msg'+(i%2?' me':''); var s=document.createElement('small'); s.textContent=m[0]; d.appendChild(s); d.appendChild(document.createTextNode(m[1])); d.addEventListener('click',function(){ set(i+1); stop(); }); chat.appendChild(d); });
    SN.forEach(function(s,i){ var r=document.createElement('div'); r.className='rung s'+i; r.innerHTML='<b>S'+i+'</b><span>'+s+'</span>'; lad.appendChild(r); });
    function draw(){
      var pts=[]; for(var i=0;i<n;i++) pts.push((12+i*(296/11)).toFixed(1)+','+(104-CHAT[i][2]*22).toFixed(1));
      var base='<line x1="12" y1="104" x2="308" y2="104" stroke="#2C2735"/>';
      var area=n? '<polygon points="12,104 '+pts.join(' ')+' '+(12+(n-1)*(296/11)).toFixed(1)+',104" fill="rgba(255,154,31,.16)"/>':'';
      var line=n? '<polyline points="'+pts.join(' ')+'" fill="none" stroke="#FFC83A" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>':'';
      var dot=n? '<circle cx="'+pts[n-1].split(',')[0]+'" cy="'+pts[n-1].split(',')[1]+'" r="6" fill="'+SC[CHAT[n-1][2]]+'" stroke="#0B0A0E" stroke-width="2"/>':'';
      sp.setAttribute('viewBox','0 0 320 120'); sp.innerHTML=base+area+line+dot;
    }
    function set(k){
      n=Math.max(0,Math.min(CHAT.length,k)); range.value=n;
      $$('.msg',chat).forEach(function(m,i){ m.classList.toggle('on',i<n); m.classList.toggle('cur',i===n-1); });
      var s=n?CHAT[n-1][2]:0; pill.textContent='S'+s; pill.style.background=SC[s]; nm.textContent=SN[s];
      note.textContent=n?CHAT[n-1][3]:'Press play, or drag the slider. Hermit reads the chat message by message.';
      $$('.rung',lad).forEach(function(r,i){ r.classList.toggle('on',n>0&&i===s); }); draw();
      var cur=$('.msg.cur',chat); if(cur&&chat.scrollHeight>chat.clientHeight) chat.scrollTop=cur.offsetTop-chat.clientHeight/2;
    }
    function stop(){ if(timer){ clearInterval(timer); timer=null; } if(play) play.textContent='▶ Play'; }
    function go(){ if(timer){ stop(); return; } if(n>=CHAT.length) set(0); play.textContent='❚❚ Pause'; timer=setInterval(function(){ if(n>=CHAT.length){ stop(); return; } set(n+1); },1500); }
    range.addEventListener('input',function(){ stop(); set(+range.value); });
    if(play) play.addEventListener('click',go);
    set(0);
    if('IntersectionObserver' in window&&!reduce) new IntersectionObserver(function(es,o){ if(es[0].isIntersecting&&!n&&!timer){ go(); o.disconnect(); } },{threshold:.5}).observe(box);
  });

  /* access request: the floating globe opens it from every page */
  var meta=document.querySelector('meta[name="hermit-master"]'), M=(meta&&meta.content||'').replace(/\/+$/,''), KEY='hermit.site.request';
  var modal=$('#rqm'), globe=$('#globe'), f=$('#rq'), out=$('#rq-out'), go2=$('#f-go'), timer2=null, lastFocus=null;
  function say(kind,title,text,extra){
    out.textContent=''; var d=document.createElement('div'); d.className='m'+(kind?' '+kind:''); var b=document.createElement('b'); b.textContent=title; d.appendChild(b);
    if(text){ var p=document.createElement('span'); p.textContent=text; d.appendChild(p); } if(extra) d.appendChild(extra); out.appendChild(d);
  }
  function api(method,path,body){
    return fetch(M+path,{method:method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined}).then(function(r){ return r.json().catch(function(){return {};}).then(function(j){ return {status:r.status,json:j}; }); });
  }
  /* the request form is the same one the apps show (felixa-form.js); the small dialog below only shows the answer of a request that is already sent */
  var PHN=document.body.classList.contains('phantom');
  function pendingReq(){ try{ var o=JSON.parse(localStorage.getItem(KEY)||'null'); return (o&&o.id&&o.secret)?o:null; }catch(e){ return null; } }
  function loadForm(cb,bad){ if(window.FelixaForm){ cb(); return; } var s=document.createElement('script'); s.src=PHN?'/assets/felixa-form-phantom.js?v=3':'/assets/felixa-form.js?v=3'; s.onload=cb; s.onerror=bad; document.head.appendChild(s); }
  function openForm(note){
    var cfg={mode:'access',onSubmit:function(d){
      var body={name:d.name,email:d.email,org_name:d.org_name,profile:d.profile,options:d.options,plan:d.plan,dob:d.dob,disclaimer:d.disclaimer,product:PROD,app:PROD};
      return api('POST','/api/license/request',body).then(function(x){
        if(x.status===201&&x.json.request_id){ try{localStorage.setItem(KEY,JSON.stringify({id:x.json.request_id,secret:x.json.poll_secret}));}catch(e){} return {ok:true}; }
        return {error:x.status===429?'Too many requests. Wait a little and try again.':x.status===400?'The Felixa team did not accept these details.':x.status===0?'Cannot reach Felixa. Check the connection.':(x.json&&x.json.error)||'That did not work (error '+x.status+').'}; }); },
      onDone:function(){ var r=pendingReq(); if(r){ showWait(); poll(r); } }};
    if(PHN){ cfg.logo='/assets/felixa-infinity.mp4'; } else { cfg.logo='/assets/felixa-infinity-poster.webp'; cfg.video='/assets/felixa-infinity.mp4'; cfg.icons={hermit:'/assets/hermit-form-logo.png',phantom:'/assets/phantom-form-logo.png'}; }
    loadForm(function(){ window.FelixaForm.open(cfg); },function(){ openOld(note); });
  }
  function showWait(){ if(!modal) return; modal.classList.add('wait'); openOld(); }
  function openM(note){ if(!M||pendingReq()){ openOld(note); return; } openForm(note); }
  function openOld(note){ if(!modal) return; lastFocus=document.activeElement; modal.classList.add('open'); document.body.style.overflow='hidden'; if(note&&$('#f-note')&&!$('#f-note').value) $('#f-note').value=note; setTimeout(function(){ var i=$('#f-name'); if(i&&!i.disabled) i.focus(); },50); }
  function closeM(){ if(!modal) return; modal.classList.remove('open'); document.body.style.overflow=''; if(lastFocus) lastFocus.focus(); }
  $$('[data-request]').forEach(function(a){ a.addEventListener('click',function(e){ e.preventDefault(); openM(a.dataset.request); }); });
  if(globe) globe.addEventListener('click',function(){ openM(); });
  if(modal){
    $('.x',modal).addEventListener('click',closeM);
    modal.addEventListener('click',function(e){ if(e.target===modal) closeM(); });
    addEventListener('keydown',function(e){ if(e.key==='Escape') closeM(); });
  }
  if(globe&&!reduce){ setTimeout(function(){ globe.classList.add('hi'); setTimeout(function(){ globe.classList.remove('hi'); },4200); },3500); }
  function approved(code){
    var box=document.createElement('div'), c=document.createElement('div'); c.className='code'; c.textContent=code; box.appendChild(c);
    var a=document.createElement('a'); a.className='btn pri'; var ph=document.body.classList.contains('phantom'); a.href=ph?'/phantom/app/':'/hermit/app/'; a.textContent='Open the app and enter this code'; box.appendChild(a);
    say('ok','Approved','Keep this code. It works for up to five devices in your organisation, for 14 days.',box); try{ localStorage.removeItem(KEY); }catch(e){}
  }
  function poll(r){
    if(timer2) clearInterval(timer2);
    function once(){
      api('GET','/api/license/request/'+encodeURIComponent(r.id)+'?secret='+encodeURIComponent(r.secret)).then(function(x){
        if(x.status===404){ clearInterval(timer2); try{localStorage.removeItem(KEY);}catch(e){} if(modal) modal.classList.remove('wait'); say('bad','Request not found','This request is no longer known. You can send a new one.'); go2.disabled=false; return; }
        var s=x.json&&x.json.status;
        if(s==='approved'&&x.json.code){ clearInterval(timer2); approved(x.json.code); }
        else if(s==='denied'){ clearInterval(timer2); try{localStorage.removeItem(KEY);}catch(e){} if(modal) modal.classList.remove('wait'); say('bad','Not approved','The Felixa team did not approve this request. Write to us if you think this is a mistake.'); go2.disabled=false; }
        else say('','Waiting for the Felixa team','Your request is with us. We e-mail you the answer.');
      }).catch(function(){ say('bad','Cannot reach the Felixa team','Check your connection. This page tries again.'); });
    }
    once(); timer2=setInterval(once,15000);
  }
  if(f){
    /* the options list (docs/REQUEST_OPTIONS_API.md): read from the master and shown with the owner's prices. The form works without it. */
    var PROD=document.body.classList.contains('phantom')?'phantom':'hermit', PER={month:'per month',year:'per year',once:'one time'}, boxes=[], fs=$('#opts');
    function showOptions(j){
      if(!fs||!j||!Array.isArray(j.items)) return; var cur=/^[A-Z]{3}$/.test(String(j.currency||''))?j.currency:'USD', n=0; boxes=[]; fs.textContent='';
      var lg=document.createElement('legend'); lg.textContent='What would you like to use?'; fs.appendChild(lg);
      j.items.slice(0,20).forEach(function(i){
        if(!i||typeof i.key!=='string'||!/^[a-z]{2,20}$/.test(i.key)||typeof i.label!=='string'||!i.label) return;
        var pc=(typeof i.price_cents==='number'&&isFinite(i.price_cents)&&i.price_cents>0)?Math.round(i.price_cents):0;
        var lab=document.createElement('label'); lab.className='opt'; var cb=document.createElement('input'); cb.type='checkbox';
        var t=document.createElement('span'); t.className='ot'; var b=document.createElement('b'); b.textContent=i.label.slice(0,80); t.appendChild(b);
        if(typeof i.description==='string'&&i.description){ var sm=document.createElement('small'); sm.textContent=i.description.slice(0,160); t.appendChild(sm); }
        var pr=document.createElement('span'); pr.className='op';
        if(i.key==='analysis'){ cb.checked=true; cb.disabled=true; pr.textContent='Part of every plan'; }
        else pr.textContent=pc?((cur==='USD'?'$'+(pc/100).toFixed(2):(pc/100).toFixed(2)+' '+cur)+(PER[i.period]?' '+PER[i.period]:'')):'Included';
        lab.appendChild(cb); lab.appendChild(t); lab.appendChild(pr); fs.appendChild(lab); boxes.push({cb:cb,key:i.key,label:i.label}); n++;
      });
      if(!n) return;
      var p=document.createElement('p'); p.className='optnote'; p.id='opt-note'; p.textContent='The price shown is for the option on its own. We confirm everything before you pay.'; fs.appendChild(p);
      var sum=document.createElement('p'); sum.className='optnote'; sum.id='opt-sum'; fs.appendChild(sum);
      fs.addEventListener('change',function(){ var c=chosen(); sum.textContent=c.length?'You chose: '+c.map(function(x){ return x.label; }).join(', ')+'.':''; });
      fs.hidden=false;
    }
    function chosen(){ return boxes.filter(function(b){ return b.cb.checked&&!b.cb.disabled; }); }
    if(!M){ go2.disabled=true; say('bad','Requests are not open yet','Please come back soon, or write to the Felixa team.'); }
    else{
      api('GET','/api/license/config').then(function(x){ if(x.status!==200||!x.json.enabled){ go2.disabled=true; say('bad','Requests are not open yet','Please come back soon, or write to the Felixa team.'); } else api('GET','/api/license/options?product='+PROD).then(function(o){ if(o.status===200) showOptions(o.json); }).catch(function(){}); }).catch(function(){});
      try{ var old=JSON.parse(localStorage.getItem(KEY)||'null'); if(old&&old.id&&old.secret){ go2.disabled=true; if(modal) modal.classList.add('wait'); poll(old); if(globe) globe.classList.add('hi'); } }catch(e){}
    }
    f.addEventListener('submit',function(e){
      e.preventDefault(); if(!M||go2.disabled) return; if($('#f-web').value) return;
      var name=$('#f-name').value.trim(), mail=$('#f-mail').value.trim(), org=$('#f-org').value.trim(), note=$('#f-note').value.trim();
      if(!name||!org||!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(mail)){ say('bad','Please check the form','Your name, a valid e-mail and your organisation are needed.'); return; }
      go2.disabled=true; say('','Sending your request','');
      var body={name:name,email:mail,org_name:org,note:note,product:PROD,app:PROD}, ch=chosen(); if(ch.length) body.options=ch.map(function(b){ return b.key; });
      api('POST','/api/license/request',body).then(function(x){
        if(x.status===201&&x.json.request_id){ var r={id:x.json.request_id,secret:x.json.poll_secret}; try{localStorage.setItem(KEY,JSON.stringify(r));}catch(e){} poll(r); }
        else if(x.status===429){ say('bad','Too many requests','Please wait an hour and try again.'); go2.disabled=false; }
        else{ say('bad','Your request was not sent',(x.json&&x.json.error)||'Please check the form and try again.'); go2.disabled=false; }
      }).catch(function(){ say('bad','Cannot reach the Felixa team','Check your connection and try again.'); go2.disabled=false; });
    });
  }
  if(location.hash==='#access') openM();

  /* notify me (the Library): the sign-up for the newsletter. It is not an access request and shows no prices. */
  (function(){
    var nm=$('#ntm'), nf=$('#nt'), no=$('#nt-out'), ng=$('#n-go'), topic='', last=null;
    if(!nm||!nf) return;
    function nsay(kind,title,text){ no.textContent=''; var d=document.createElement('div'); d.className='m'+(kind?' '+kind:''); var b=document.createElement('b'); b.textContent=title; d.appendChild(b); if(text){ var p=document.createElement('span'); p.textContent=text; d.appendChild(p); } no.appendChild(d); }
    function nopen(t){ topic=t||''; last=document.activeElement; nm.classList.add('open'); document.body.style.overflow='hidden'; setTimeout(function(){ var i=$('#n-mail'); if(i) i.focus(); },50); }
    function nclose(){ nm.classList.remove('open'); document.body.style.overflow=''; if(last) last.focus(); }
    $$('[data-notify]').forEach(function(a){ a.addEventListener('click',function(e){ e.preventDefault(); nopen(a.dataset.notify); }); });
    $('.x',nm).addEventListener('click',nclose);
    nm.addEventListener('click',function(e){ if(e.target===nm) nclose(); });
    addEventListener('keydown',function(e){ if(e.key==='Escape') nclose(); });
    if(!M){ ng.disabled=true; nsay('bad','Not open yet','Please come back soon.'); }
    nf.addEventListener('submit',function(e){
      e.preventDefault(); if(!M||ng.disabled||$('#n-web').value) return;
      var mail=$('#n-mail').value.trim();
      if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(mail)){ nsay('bad','Please check the address','Give a valid e-mail address.'); return; }
      ng.disabled=true; nsay('','Sending','');
      api('POST','/api/license/notify',{email:mail,topic:topic}).then(function(x){
        if(x.status===200){ nsay('ok','Check your inbox','We sent you a link. Open it to confirm, and you are on the newsletter. If it does not arrive, look in your spam folder.'); $('#n-mail').value=''; }
        else if(x.status===429){ nsay('bad','Too many tries','Please wait an hour and try again.'); ng.disabled=false; }
        else{ nsay('bad','Not sent',(x.json&&x.json.error)||'Please check the address and try again.'); ng.disabled=false; }
      }).catch(function(){ nsay('bad','Cannot reach the Felixa team','Check your connection and try again.'); ng.disabled=false; });
    });
    if(location.hash==='#notify') nopen('');
  })();
})();

/* card spotlight */
(function(){document.addEventListener('pointermove',function(e){var c=e.target.closest&&e.target.closest('.card');if(!c)return;var r=c.getBoundingClientRect();c.style.setProperty('--mx',(e.clientX-r.left)+'px');c.style.setProperty('--my',(e.clientY-r.top)+'px');},{passive:true});})();

/* 3D tilt for the feature cards and the crab */
(function(){
  if(window.matchMedia&&matchMedia('(pointer:coarse)').matches) return;
  document.addEventListener('pointermove',function(e){
    var c=e.target.closest&&e.target.closest('.v3'); if(!c) return;
    var r=c.getBoundingClientRect(), x=(e.clientX-r.left)/r.width-.5, y=(e.clientY-r.top)/r.height-.5;
    c.style.setProperty('--ry',(x*14).toFixed(1)+'deg'); c.style.setProperty('--rx',(-y*12).toFixed(1)+'deg');
  },{passive:true});
  document.addEventListener('pointerout',function(e){ var c=e.target.closest&&e.target.closest('.v3'); if(c&&!c.contains(e.relatedTarget)){ c.style.removeProperty('--rx'); c.style.removeProperty('--ry'); } });
  var cr=document.querySelector('.crab'); if(cr){ document.addEventListener('pointermove',function(e){ var x=e.clientX/innerWidth-.5,y=e.clientY/innerHeight-.5; cr.style.setProperty('--ry',(x*16).toFixed(1)+'deg'); cr.style.setProperty('--rx',(-y*12).toFixed(1)+'deg'); },{passive:true}); }
})();

/* Felixa VIP is shown only when it can be bought (GET /api/license/vip on the master); its button goes on to Stripe's page. */
(function(){
  var box=document.querySelector('[data-vip]'), meta=document.querySelector('meta[name="hermit-master"]'), M=(meta&&meta.content||'').replace(/\/+$/,'');
  if(!box||!M) return;
  fetch(M+'/api/license/vip').then(function(r){ return r.ok?r.json():null; }).then(function(j){
    if(!j||!j.on_sale) return;
    box.querySelector('[data-vip-price]').textContent=j.price; box.querySelector('a').href=M+'/api/stripe/vip'; box.hidden=false;
  },function(){});
})();
