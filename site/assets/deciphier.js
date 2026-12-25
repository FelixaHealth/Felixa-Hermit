/* The Decipher flow, same steps as the Hermit app: "Download Decipher", then "Set up Decipher" (I have a code, ask for access).
   It talks to the Felixa Master (signup, deciphier code check, request and poll) The Mac app itself asks for the code and checks it with the Master. */
(function(){
  var meta=document.querySelector('meta[name="hermit-master"]'), M=(meta&&meta.content||'').replace(/\/+$/,''), KEY='dc-req', box=null, lastFocus=null, poll=null, cfg=null;
  var ICON={trial:'<path d="M12 3l2.5 5.5L20 9.3l-4 4 1 5.7-5-2.8-5 2.8 1-5.7-4-4 5.5-.8z"/>',code:'<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',ask:'<path d="M4 5h16v11H8l-4 4z"/><path d="M8 9h8M8 12h5"/>'};
  function el(t,c,x){ var e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; }
    function api(method,path,body){ return fetch(M+'/api/license/'+path,{method:method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined}).then(function(r){ return r.json().catch(function(){return {};}).then(function(j){ return {status:r.status,ok:r.ok,json:j}; }); },function(){ return {status:0,ok:false,json:{}}; }); }
  function mailOk(v){ return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v); }
  function stop(){ if(poll){ clearInterval(poll); poll=null; } }
  function getReq(){ try{ return JSON.parse(localStorage.getItem(KEY)||'null'); }catch(e){ return null; } }
  function setReq(v){ try{ if(v) localStorage.setItem(KEY,JSON.stringify(v)); else localStorage.removeItem(KEY); }catch(e){} }
  function close(){ stop(); rn++; if(!box) return; box.remove(); box=null; document.body.style.overflow=''; if(lastFocus&&lastFocus.focus) lastFocus.focus(); }
  function open(){
    if(box) return box;
    lastFocus=document.activeElement; box=el('div','dcm'); box.setAttribute('role','dialog'); box.setAttribute('aria-modal','true');
    box.addEventListener('mousedown',function(e){ if(e.target===box) close(); });
    box.addEventListener('keydown',function(e){ if(e.key==='Escape'){ e.preventDefault(); close(); return; }
      if(e.key==='Tab'){ var f=[].slice.call(box.querySelectorAll('button:not([disabled]),input,select,a[href]')); if(!f.length) return; var a=f[0], z=f[f.length-1]; if(e.shiftKey&&document.activeElement===a){ e.preventDefault(); z.focus(); } else if(!e.shiftKey&&document.activeElement===z){ e.preventDefault(); a.focus(); } } });
    document.body.appendChild(box); document.body.style.overflow='hidden'; return box;
  }
  function screen(title){ stop(); var b=open(); b.textContent=''; var inn=el('div','dcm-in'), h=el('h2','',title); h.tabIndex=-1; inn.appendChild(h); b.setAttribute('aria-label',title); b.appendChild(inn); return {inn:inn,h:h}; }
  function btn(label,kind,fn){ var b=el('button','dcm-btn'+(kind?' '+kind:''),label); b.type='button'; b.addEventListener('click',fn); return b; }
  function big(kind,title,sub,fn){ var b=el('button','dcm-big'); b.type='button'; b.innerHTML='<svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'+ICON[kind]+'</svg>'; var t=el('span'); t.appendChild(el('b','',title)); t.appendChild(el('small','',sub)); b.appendChild(t); b.addEventListener('click',fn); return b; }
  var fid=0;
  function field(inn,label,type,val,o){ o=o||{}; var id='dcf'+(++fid), l=el('label','dcm-lab',label), i=o.tag==='select'?el('select','dcm-f'):el('input','dcm-f'); l.setAttribute('for',id); i.id=id;
    if(o.tag==='select'){ o.options.forEach(function(x){ var op=el('option','',x[1]); op.value=x[0]; i.appendChild(op); }); } else { i.type=type||'text'; if(o.max) i.maxLength=o.max; if(o.auto) i.setAttribute('autocomplete',o.auto); i.setAttribute('autocapitalize','off'); i.setAttribute('spellcheck','false'); if(o.cls) i.className+=' '+o.cls; }
    if(val) i.value=val; inn.appendChild(l); inn.appendChild(i); return i; }
  function msg(inn){ var m=el('div','dcm-msg'); m.setAttribute('role','alert'); inn.appendChild(m); return function(t,bad){ m.textContent=t||''; m.className='dcm-msg'+(bad?' bad':''); }; }
  function site(inn){ var a=el('button','dcm-link','← Back to the website'); a.type='button'; a.addEventListener('click',close); inn.appendChild(a); }
  function noMaster(inn){ if(M) return false; inn.appendChild(el('p','dcm-small','The download is not open yet. Please come back soon.')); return true; }

  var DMG='/assets/Felixa-Decipher.dmg?v=2.2.1';
  function fetchDmg(){ try{ localStorage.setItem('dc-dl',String(Date.now())); }catch(e){} var a=el('a'); a.href=DMG; a.download='Felixa-Decipher.dmg'; document.body.appendChild(a); a.click(); a.remove(); }
  /* 1. Download Decipher */
  function download(){
    var f=screen('Download Decipher'), inn=f.inn;
    inn.appendChild(el('p','','Felixa Decipher is a Mac app for Apple Silicon Macs (M1 or newer). It reads your Messages on your Mac and saves the chat you choose. $19.99 USD one time, or free with Hermit.'));
    var d=btn('Download for Mac','pri',function(){ fetchDmg(); done('Set up Decipher on your Mac','Felixa-Decipher.dmg goes to your Downloads folder. Follow these steps.',1); }); inn.appendChild(d);
    inn.appendChild(btn('I need a code','',function(){ ask(); }));
    site(inn); d.focus();
  }
  /* After the download: a short clickable guide for installing Decipher and the Mac settings it needs. */
  var SET='x-apple.systempreferences:com.apple.preference.security?Security', FDA='x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles';
  var STEPS=[
    {t:'Get your code and Decipher',b:'<p>Do both now. Decipher asks for the code the first time you open it, so keep it ready. $19.99 USD one time, or free with Hermit. Apple Silicon Macs (M1 or newer).</p><figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-site.png" alt="The Install button on the Decipher page" loading="lazy"><span class="rg" style="left:2%;top:5%;width:26%;height:44%"></span><svg class="cu" style="--x0:70%;--y0:85%;--x1:16%;--y1:30%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>On the Decipher page, press <b>Install</b>, then <b>Download for Mac</b>.</figcaption></figure><div class="dc-two"><div class="dc-card"><span class="dc-num">1</span><h4>Get your code</h4><p data-code></p><p>Felixa sends it after the owner approves. Already have one? Skip this.</p><button type="button" class="dcm-btn pri big" data-ask>Ask for my code</button></div><div class="dc-card"><span class="dc-num">2</span><img class="dc-hero" src="/assets/deciphier-art.png" alt="Felixa Decipher" width="140" height="140"><h4>Download Decipher</h4><p><b>Felixa-Decipher.dmg</b> goes to your Downloads folder.</p><button type="button" class="dcm-btn pri big" data-again>Download Decipher</button></div></div>'},
    {t:'Install it',b:'<figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-installer.png" alt="The installer window with Felixa Decipher and the Applications folder" loading="lazy"><span class="rg" style="left:3%;top:6%;width:29%;height:64%"></span><svg class="cu" style="--x0:88%;--y0:60%;--x1:17%;--y1:36%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Drag the <b>Felixa Decipher</b> icon onto the <b>Applications</b> folder.</figcaption></figure><p>Double-click <b>Felixa-Decipher.dmg</b> in Downloads. Then drag <b>Felixa Decipher</b> onto <b>Applications</b>, like this:</p><p class="dcm-small">Open it from Applications, not from the installer window.</p><p><button type="button" class="dcm-btn" data-again>Download it again</button></p>'},
    {t:'Open Decipher',b:'<figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-notopened.png" alt="The macOS window that says Felixa Decipher was not opened" loading="lazy"><span class="rg" style="left:46%;top:74%;width:37%;height:12%"></span><svg class="cu" style="--x0:92%;--y0:55%;--x1:64%;--y1:82%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>macOS says <b>Not Opened</b>. Press <b>Done</b>.</figcaption></figure><ol><li>Open <b>Applications</b> and double-click <b>Felixa Decipher</b>.</li><li>macOS says <b>Not Opened</b>. Click <b>Done</b>. If you also see <b>Move to Trash</b>, do not click it. Nothing else opens by itself. That is normal: the next step is in Settings.</li></ol><p class="dcm-small">The installer window also holds two shortcuts. <b>Step 2 - Open Anyway</b> opens the Settings page for you.</p><p><a class="dcm-btn pri" data-next href="'+SET+'">I clicked Done: take me to Settings</a></p>'},
    {t:'Allow it in Settings',b:'<p><a class="dcm-btn pri" href="'+SET+'">Open Privacy &amp; Security</a></p><ol><li>Scroll all the way down to <b>Security</b>. Next to the line about Felixa Decipher, press <b>Open Anyway</b>.</li><li>Enter your Mac password and press <b>Open</b>.</li></ol><p class="dcm-small">Open Anyway shows for a while after you click Done. It is not there? Try opening Felixa Decipher again. Shortcut: double-click <b>Step 2 - Open Anyway</b> in the installer window to open this page.</p>'},
    {t:'Enter your code',b:'<figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-app-code.png" alt="The Decipher code screen" loading="lazy"><span class="rg" style="left:21.153846153846153%;top:69.67213114754098%;width:57.56410256410256%;height:6.229508196721312%"></span><span class="rg r2" style="left:37.820512820512825%;top:78.03278688524591%;width:10.64102564102564%;height:6.229508196721312%"></span><svg class="cu c3" style="--x0:85%;--y0:95%;--x1:50%;--y1:72%;--x2:50%;--y2:82%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Type your code in the <b>Code</b> box, then press <b>Continue</b>.</figcaption></figure><p data-code></p><p>Decipher asks for a code once and checks it with Felixa. It sends no messages. The window shows the logo and <b>Version 2.2.1 (build 23)</b> at the bottom. Not there? You are running an old copy: quit it, drag it from Applications to the Trash, empty the Trash, download Decipher again and install it again. Your code unlocks Decipher for $19.99 USD one time, or free while your Hermit is paid.</p><p>No code yet? <button type="button" class="dcm-btn" data-ask>Ask for my code</button></p>'},
    {t:'Allow Full Disk Access',b:'<p>Decipher shows a setup window. Press <b>Open Privacy Settings</b>.</p><ol><li>In <a href="'+FDA+'">Full Disk Access</a>, turn on <b>Felixa Decipher</b>. It is missing? Press <b>+</b> and choose it from Applications.</li><li>Quit Decipher and open it again.</li></ol><p><a class="dcm-btn pri" href="'+FDA+'">Open Full Disk Access</a></p><figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-denied.png" alt="The window that says macOS said no" loading="lazy"><span class="rg" style="left:66%;top:69%;width:26.5%;height:15%"></span><svg class="cu" style="--x0:92%;--y0:40%;--x1:79%;--y1:77%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>If macOS says no, press <b>Open Settings</b>.</figcaption></figure><figure class="dc-sa"><div class="w"><img src="/assets/guide/dc-fda.png" alt="The Full Disk Access list" loading="lazy"><span class="rg" style="left:0.8%;top:92%;width:8%;height:7%"></span><svg class="cu" style="--x0:40%;--y0:70%;--x1:4%;--y1:96.5%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Not in the list? Press <b>+</b>, choose Felixa Decipher from Applications, then switch it on.</figcaption></figure>'},
    {t:'Choose your chat',b:'<ol><li>In Decipher press <b>Check access</b>, then <b>Connect Messages</b>.</li><li>Pick the chat you want from the list on the left.</li><li>The messages load on the right. Decipher works with one chat at a time.</li></ol><p class="dcm-small">Decipher reads your Messages on your Mac only. Nothing is uploaded.</p><figure class="dc-sa n"><div class="w"><img src="/assets/guide/dc-app-connect.png" alt="The Start here list with Check access and Connect Messages" loading="lazy"><span class="rg" style="left:5%;top:51.5%;width:35%;height:8%"></span><span class="rg r2" style="left:41.5%;top:51.5%;width:44%;height:8%"></span><svg class="cu c3" style="--x0:90%;--y0:30%;--x1:24%;--y1:56%;--x2:63%;--y2:56%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Press <b>Check access</b>, then <b>Connect Messages</b>.</figcaption></figure><figure class="dc-sa n"><div class="w"><img src="/assets/guide/dc-app-connect.png" alt="The list of conversations" loading="lazy"><span class="rg" style="left:5.5%;top:87%;width:87%;height:11.5%"></span><svg class="cu" style="--x0:90%;--y0:70%;--x1:50%;--y1:93%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Click the chat you want in <b>Your conversations</b>. This picture shows the built-in sample chat.</figcaption></figure>'},
    {t:'Save and load into Hermit',b:'<ol><li>Keep <b>Hide common personal details</b> ticked. Press <b>Download JSON</b> (or <b>Download CSV</b>) and choose a folder, for example Downloads. In the saved file, names become Person-001, Person-002 and so on.</li><li>Open Hermit and add that file to your analysis.</li><li>Delete the file afterwards, because it is not encrypted.</li></ol><p><a class="dcm-btn pri big" href="/hermit/app/" target="_blank" rel="noopener">Open Hermit</a></p><figure class="dc-sa n"><div class="w"><img src="/assets/guide/dc-app-save.png" alt="The Save this conversation panel" loading="lazy"><span class="rg" style="left:3%;top:27%;width:50%;height:14%"></span><span class="rg r2" style="left:3%;top:64%;width:20%;height:21%"></span><svg class="cu c3" style="--x0:90%;--y0:10%;--x1:8%;--y1:36%;--x2:14%;--y2:78%" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3l14 8-6 2 4 7-3 1.5-4-7-5 4z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg></div><figcaption>Keep <b>Hide common personal details</b> ticked. Press <b>Download JSON</b>.</figcaption></figure>'}
  ];
  function done(title,text,start){
    var f=screen(title), inn=f.inn, cur=0, seen={};
    inn.appendChild(el('p','dcm-small',text));
    var dots=el('ol','dcm-st'), body=el('div','dcm-sb'), nav=el('div','dcm-row'); inn.appendChild(dots); inn.appendChild(body); inn.appendChild(nav);
    function show(n){
      cur=Math.max(0,Math.min(STEPS.length-1,n)); seen[cur]=1; var st=STEPS[cur];
      dots.textContent=''; STEPS.forEach(function(x,k){ var li=el('li'), b=el('button',(k===cur?'on':'')+(seen[k]&&k!==cur?' ok':'')); b.type='button'; b.textContent=(seen[k]&&k!==cur?'✓':(k+1)); b.title=x.t; b.setAttribute('aria-label','Step '+(k+1)+': '+x.t); if(k===cur) b.setAttribute('aria-current','step'); b.addEventListener('click',function(){ show(k); }); li.appendChild(b); dots.appendChild(li); });
      body.innerHTML='<h3>Step '+(cur+1)+' of '+STEPS.length+': '+st.t+'</h3>'+st.b;
      var cd=getCode(); body.querySelectorAll('[data-code]').forEach(function(p){ if(cd){ p.innerHTML='Your code: <b class="dcm-mycode"></b>'; p.querySelector('b').textContent=cd; } else p.remove(); });
      var ag=body.querySelector('[data-again]'); if(ag) ag.addEventListener('click',fetchDmg);
      var ak=body.querySelector('[data-ask]'); if(ak) ak.addEventListener('click',function(){ ask(); });
      body.querySelectorAll('[data-next]').forEach(function(a){ a.addEventListener('click',function(){ setTimeout(function(){ show(cur+1); },150); }); });
      nav.textContent=''; var back=btn('← Back','',function(){ show(cur-1); }); back.disabled=cur===0; nav.appendChild(back);
      if(cur<STEPS.length-1) nav.appendChild(btn('Next step →','pri',function(){ show(cur+1); })); else nav.appendChild(btn('Close','pri',close));
    }
    show(start||0);
  }
  function getCode(){ try{ return localStorage.getItem('dc-code')||''; }catch(e){ return ''; } }
  function gotCode(c){ try{ localStorage.setItem('dc-code',c); }catch(e){}
    var f=screen('Your code is ready'), inn=f.inn;
    inn.appendChild(el('p','','The master approved your request. Copy this code. Decipher asks for it the first time you open it.'));
    var ci=field(inn,'Your code','text',c,{max:40,cls:'dcm-code'}); ci.readOnly=true;
    var row=el('div','dcm-row'), cp=btn('Copy the code','pri',function(){ ci.select(); try{ navigator.clipboard.writeText(c); }catch(e){} });
    row.appendChild(cp); row.appendChild(btn('Download Decipher','',function(){ fetchDmg(); done('Set up Decipher on your Mac','Felixa-Decipher.dmg goes to your Downloads folder. Follow these steps.',1); })); inn.appendChild(row); site(inn); cp.focus();
  }
  function ask(o){
    o=o||{}; var f=screen('Ask for access'), inn=f.inn;
    inn.appendChild(el('p','','Tell the master who you are. You get a code once they approve. Your request is for Decipher ($19.99 USD one time, or free with Hermit).'));
    var an=field(inn,'Your name','text',o.name,{max:80,auto:'name'}), ae=field(inn,'Your e-mail','email',o.email,{max:120,auto:'email'}), ao=field(inn,'Organisation','text',o.org,{max:80}), at=field(inn,'Note (optional)','text',o.note2,{max:300});
    var m=msg(inn), row=el('div','dcm-row'), q=null;
    var go=btn('Continue','pri',function(){ var v={name:an.value.trim(),email:ae.value.trim(),org_name:ao.value.trim(),note:at.value.trim()};
      if(!v.name){ m('Write your name.',true); an.focus(); return; } if(!mailOk(v.email)){ m('Write a valid e-mail.',true); ae.focus(); return; } if(!v.org_name){ m('Write the organisation.',true); ao.focus(); return; }
      m(''); if(q) q.remove(); q=el('div','dcm-ask'); q.setAttribute('role','alert'); q.appendChild(el('span','','Send your request for "'+v.org_name+'" to the master?'));
      var r2=el('div','dcm-row'), y=btn('Yes, send it','pri',function(){ y.disabled=true; n2.disabled=true; m('Sending ...'); var body={name:v.name,email:v.email,org_name:v.org_name,app:'hermit',note:('Decipher request. '+v.note).trim()};
        api('POST','request',body).then(function(r){ if(r.status===201&&r.json&&r.json.request_id){ setReq({id:r.json.request_id,secret:r.json.poll_secret,email:v.email}); wait(); return; } y.disabled=false; n2.disabled=false; q.remove(); q=null; m(r.status===429?'Too many requests. Wait a little and try again.':r.status===400?'The master did not accept these details.':r.status===0?'Cannot reach the master. Check the connection.':'That did not work (error '+r.status+').',true); }); }), n2=btn('No, go back','',function(){ q.remove(); q=null; go.focus(); });
      r2.appendChild(y); r2.appendChild(n2); q.appendChild(r2); inn.insertBefore(q,row); y.focus(); });
    row.appendChild(go); row.appendChild(btn('Back','',function(){ download(); })); inn.appendChild(row); noMaster(inn); an.focus();
  }
  function wait(){
    var rq=getReq()||{}, f=screen('Your request was sent'), inn=f.inn;
    inn.appendChild(el('p','','Your request was sent'+(rq.email?' for '+rq.email:'')+'. Waiting for the master to approve it. You can leave this window open or come back later in this browser.'));
    var m=msg(inn), row=el('div','dcm-row'), chk=btn('Check now','pri',function(){ check(true); });
    row.appendChild(chk);
    row.appendChild(btn('Cancel the request','danger',function(){ var q=el('div','dcm-ask'); q.setAttribute('role','alert'); q.appendChild(el('span','','Cancel your request? You can send a new one later.')); var r2=el('div','dcm-row'), yy=btn('Yes, cancel it','danger',function(){ setReq(null); download(); }), nn=btn('No, keep waiting','',function(){ q.remove(); chk.focus(); }); r2.appendChild(yy); r2.appendChild(nn); q.appendChild(r2); inn.insertBefore(q,row); nn.focus(); }));
    inn.appendChild(row); site(inn);
    function check(manual){ var r0=getReq(); if(!r0) return; if(manual) m('Checking ...'); api('GET','request/'+encodeURIComponent(r0.id)+'?secret='+encodeURIComponent(r0.secret||'')).then(function(r){ if(!box) return; var j=r.json||{};
      if(r.ok&&j.status==='approved'&&j.code){ stop(); setReq(null); gotCode(String(j.code)); }
      else if(r.ok&&j.status==='denied'){ stop(); setReq(null); download(); }
      else if(r.status===404){ stop(); setReq(null); download(); }
      else m(manual?(r.status===0?'Cannot reach the master. Check the connection.':'Still waiting for the master.'):'',false); }); }
    chk.focus(); poll=setInterval(function(){ if(!document.hidden) check(false); },8000);
  }
  /* A request kept in this browser: ask for its answer first and open the right window at once, so the waiting window never flashes up before it.
     A slow answer shows "Checking ..." after a quarter of a second. */
  var rn=0;
  function resume(){
    var r0=getReq(); if(!r0){ ask(); return; }
    var n=++rn, t=setTimeout(function(){ if(n!==rn) return; var inn=screen('Checking your request').inn; inn.appendChild(el('p','dcm-small','Checking ...')); site(inn); },250);
    api('GET','request/'+encodeURIComponent(r0.id)+'?secret='+encodeURIComponent(r0.secret||'')).then(function(r){ clearTimeout(t); if(n!==rn) return; var j=r.json||{};
      if(r.ok&&j.status==='approved'&&j.code){ setReq(null); gotCode(String(j.code)); }
      else if((r.ok&&j.status==='denied')||r.status===404){ setReq(null); download(); }
      else wait(); });
  }
  function start(mode){ if(mode==='guide') done('Set up Decipher on your Mac','Follow these steps. Each one opens the right place for you.'); else if(mode==='setup'){ resume(); } else download(); }
  document.addEventListener('click',function(e){ var t=e.target.closest&&e.target.closest('[data-deciphier-install],[data-deciphier-setup],[data-deciphier-guide]'); if(!t) return; e.preventDefault(); start(t.hasAttribute('data-deciphier-guide')?'guide':t.hasAttribute('data-deciphier-setup')?'setup':'download'); });
  /* Downloaded within the last day: a banner on the page keeps the steps one click away. */
  (function(){ var t=0; try{ t=+localStorage.getItem('dc-dl')||0; }catch(e){} if(!t||Date.now()-t>864e5) return;
    var b=el('div','dcm-bar'); b.setAttribute('role','region'); b.setAttribute('aria-label','Decipher setup');
    b.appendChild(el('span','','Downloaded Decipher? Follow the setup steps.')); var go=btn('Show the steps','pri',function(){ start('guide'); }); b.appendChild(go);
    var x=btn('Hide','',function(){ b.remove(); try{ localStorage.removeItem('dc-dl'); }catch(e){} }); b.appendChild(x); document.body.appendChild(b); })();
  if('serviceWorker' in navigator) navigator.serviceWorker.register('/hermit/deciphier/sw.js',{scope:'/hermit/deciphier/'}).catch(function(){});
})();
