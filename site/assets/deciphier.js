/* Decipher download: a small Mac app (Decipher.app inside Decipher.zip) so it shows by its own name and icon in Full Disk Access. Its main file is a shell script, and it talks through Mac dialogs, so no Terminal window opens. */
  const Decipher=(()=>{
    const SCRIPT=[
      '#!/bin/bash',
      '# Decipher: makes a copy of your Messages database on the Desktop so Felixa Hermit can read it.',
      '# It only copies your Messages file. It sends none of your messages anywhere. It asks Felixa whether you may use Decipher.',
      'APP="$(cd "$(dirname "$0")/../.." && pwd)"',
      'say(){ osascript -e "display dialog \\"$1\\" with title \\"Decipher\\" buttons {\\"OK\\"} default button 1" >/dev/null 2>&1; }',
      '@CHECK@',
      'SRC="$HOME/Library/Messages/chat.db"',
      'DST="$HOME/Desktop/chat.db"',
      'rm -f "$DST"',
      '# sqlite3 is part of macOS; its backup also includes the newest messages',
      'if sqlite3 -readonly "$SRC" ".backup \'$DST\'" 2>/dev/null || cp "$SRC" "$DST" 2>/dev/null; then',
      '  open -R "$DST"',
      '  say "Done. chat.db is on your Desktop. Now drag it into Felixa Hermit."',
      'else',
      '  rm -f "$DST"',
      '  if osascript -e "display dialog \\"macOS said no. Allow Decipher to read your Messages: in the window that opens, press the + button, choose Decipher (it is shown for you) and turn it on. Then open Decipher again.\\" with title \\"Decipher\\" buttons {\\"Cancel\\", \\"Open Settings\\"} default button 2" 2>/dev/null | grep -q "Open Settings"; then',
      '    open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"',
      '    sleep 1; open -R "$APP"',
      '  fi',
      'fi',
      ''
    ].join('\n');
    const PLIST='<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>\n<key>CFBundleName</key><string>Decipher</string>\n<key>CFBundleDisplayName</key><string>Decipher</string>\n<key>CFBundleIdentifier</key><string>com.felixa.decipher</string>\n<key>CFBundleExecutable</key><string>Decipher</string>\n<key>CFBundlePackageType</key><string>APPL</string>\n<key>CFBundleVersion</key><string>1</string>\n<key>CFBundleShortVersionString</key><string>1.0</string>\n<key>CFBundleIconFile</key><string>decipher</string>\n<key>LSMinimumSystemVersion</key><string>11.0</string>\n</dict></plist>\n';
    let T=null;
    function crc32(b){ if(!T){ T=[]; for(let n=0;n<256;n++){ let c=n; for(let k=0;k<8;k++) c=c&1?0xEDB88320^(c>>>1):c>>>1; T.push(c>>>0); } }
      let c=0xFFFFFFFF; for(let i=0;i<b.length;i++) c=T[(c^b[i])&255]^(c>>>8); return (c^0xFFFFFFFF)>>>0; }
    /* a zip of stored files; each file keeps its Unix mode (so the main file stays runnable after it is unzipped). files: [{name, data: Uint8Array, mode}] */
    function zip(files){
      const enc=new TextEncoder(), es=files.map(f=>({nm:enc.encode(f.name),d:f.data,c:crc32(f.data),mode:f.mode}));
      let size=22; es.forEach(e=>{ size+=30+e.nm.length+e.d.length+46+e.nm.length; });
      const out=new Uint8Array(size), v=new DataView(out.buffer); let p=0; const cen=[];
      es.forEach(e=>{ e.off=p; v.setUint32(p,0x04034b50,true); v.setUint16(p+4,20,true); v.setUint16(p+12,0x21,true); v.setUint32(p+14,e.c,true); v.setUint32(p+18,e.d.length,true); v.setUint32(p+22,e.d.length,true); v.setUint16(p+26,e.nm.length,true); out.set(e.nm,p+30); out.set(e.d,p+30+e.nm.length); p+=30+e.nm.length+e.d.length; });
      const cs=p;
      es.forEach(e=>{ v.setUint32(p,0x02014b50,true); v.setUint16(p+4,0x031e,true); v.setUint16(p+6,20,true); v.setUint16(p+14,0x21,true); v.setUint32(p+16,e.c,true); v.setUint32(p+20,e.d.length,true); v.setUint32(p+24,e.d.length,true); v.setUint16(p+28,e.nm.length,true); v.setUint32(p+38,((e.mode<<16)>>>0),true); v.setUint32(p+42,e.off,true); out.set(e.nm,p+46); p+=46+e.nm.length; });
      v.setUint32(p,0x06054b50,true); v.setUint16(p+8,es.length,true); v.setUint16(p+10,es.length,true); v.setUint32(p+12,p-cs,true); v.setUint32(p+16,cs,true);
      return out;
    }
    /* an icns file that holds one 512 px PNG (type ic09) */
    function icns(png){ const o=new Uint8Array(16+png.length), v=new DataView(o.buffer); o.set([0x69,0x63,0x6e,0x73],0); v.setUint32(4,o.length); o.set([0x69,0x63,0x30,0x39],8); v.setUint32(12,png.length+8); o.set(png,16); return o; }
    /* the licence check: the app sends its token to the Hermit Master and runs only when the Master says allowed (a purchase, or a paid Hermit) */
    const check=(m,t)=>[
      'MASTER="'+m+'"',
      'TOKEN="'+t+'"',
      'ANSWER="$(curl -fsS -m 10 -H "Authorization: Bearer $TOKEN" "$MASTER/api/license/deciphier/status" 2>/dev/null)"',
      'if echo "$ANSWER" | grep -q \'"allowed": *true\'; then',
      '  :',
      'elif echo "$ANSWER" | grep -q \'"allowed": *false\'; then',
      '  say "Decipher is \\$19.99 USD one time, or free with Hermit. Your browser opens the page where you can get it."',
      '  open "https://www.felixahealth.com/hermit/buy/"',
      '  exit 1',
      'else',
      '  say "Decipher could not reach Felixa to check your licence. Connect to the internet and open Decipher again."',
      '  exit 1',
      'fi'
    ].join('\n');
    /* the whole zip. png = the 512 px icon (optional). */
    const file=(m,t,png)=>{ const e=new TextEncoder(), fs=[
      {name:'Decipher.app/Contents/Info.plist',data:e.encode(PLIST),mode:0o100644},
      {name:'Decipher.app/Contents/MacOS/Decipher',data:e.encode(SCRIPT.replace('@CHECK@',(m&&t)?check(m,t):':')),mode:0o100755}];
      if(png&&png.length) fs.push({name:'Decipher.app/Contents/Resources/decipher.icns',data:icns(png),mode:0o100644});
      return zip(fs); };
    return {SCRIPT,zip,file,icns,PLIST};
  })();

/* The Decipher flow, same steps as the Hermit app: "Download Decipher", then "Set up Decipher" (I have a code, ask for access).
   It talks to the Hermit Master (signup, deciphier code check, request and poll) and starts the Decipher.zip download once the licence step is done. */
(function(){
  var meta=document.querySelector('meta[name="hermit-master"]'), M=(meta&&meta.content||'').replace(/\/+$/,''), KEY='dc-req', box=null, lastFocus=null, poll=null, cfg=null;
  var ICON={trial:'<path d="M12 3l2.5 5.5L20 9.3l-4 4 1 5.7-5-2.8-5 2.8 1-5.7-4-4 5.5-.8z"/>',code:'<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',ask:'<path d="M4 5h16v11H8l-4 4z"/><path d="M8 9h8M8 12h5"/>'};
  function el(t,c,x){ var e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; }
  var TOKEN='';
  function save(){ if(!TOKEN){ download(); return; } var T0=TOKEN; fetch('/assets/deciphier-512.png').then(function(r){ return r.ok?r.arrayBuffer():new ArrayBuffer(0); }).catch(function(){ return new ArrayBuffer(0); }).then(function(ab){ var blob=new Blob([Decipher.file(M,T0,new Uint8Array(ab))],{type:'application/zip'}), u=URL.createObjectURL(blob), a=document.createElement('a'); a.href=u; a.download='Decipher.zip'; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function(){ URL.revokeObjectURL(u); },4000); }); }
  function api(method,path,body){ return fetch(M+'/api/license/'+path,{method:method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined}).then(function(r){ return r.json().catch(function(){return {};}).then(function(j){ return {status:r.status,ok:r.ok,json:j}; }); },function(){ return {status:0,ok:false,json:{}}; }); }
  function mailOk(v){ return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v); }
  function stop(){ if(poll){ clearInterval(poll); poll=null; } }
  function getReq(){ try{ return JSON.parse(localStorage.getItem(KEY)||'null'); }catch(e){ return null; } }
  function setReq(v){ try{ if(v) localStorage.setItem(KEY,JSON.stringify(v)); else localStorage.removeItem(KEY); }catch(e){} }
  function close(){ stop(); if(!box) return; box.remove(); box=null; document.body.style.overflow=''; if(lastFocus&&lastFocus.focus) lastFocus.focus(); }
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

  /* 1. Download Decipher */
  function download(){
    var f=screen('Download Decipher'), inn=f.inn;
    inn.appendChild(el('p','','Decipher is a small Mac app. It copies your Messages file to your Desktop. It downloads as a zip.'));
    var d=btn('Download the app','pri',function(){ setup(); }); inn.appendChild(d);
    var b=btn('Back to the website','',close); inn.appendChild(b); d.focus();
  }
  /* 2. Set up Decipher */
  function setup(o){
    o=o||{}; var req=getReq(); if(req&&!o.noWait){ return wait(); }
    var f=screen('Set up Decipher'), inn=f.inn;
    inn.appendChild(el('p','','Decipher costs $19.99 USD one time, and it is free with Hermit. Choose how you want to start.'));
    if(o.note){ var n=el('p','dcm-small',o.note); inn.appendChild(n); }
    var cb=big('code','I have a code','Your administrator gave you a code.',function(){ code(); }); inn.appendChild(cb);
    inn.appendChild(big('ask','Ask for access','The master reviews your request and sends you a code.',function(){ ask(); }));
    noMaster(inn); site(inn); cb.focus();
  }
  /* After the download: a short clickable guide for opening Decipher and the Mac settings it needs. */
  var STEPS=[
    {t:'Find the file',b:'<p><b>Decipher.zip</b> is in your <b>Downloads</b> folder. Open Downloads from the Dock, or from the download arrow in your browser.</p><p><button type="button" class="dcm-btn" data-again>Download it again</button></p>'},
    {t:'Open Decipher',b:'<ol><li>Double-click <b>Decipher.zip</b>, then double-click the <b>Decipher</b> app. It has its own icon.</li><li>macOS says <b>Not Opened</b>. Click <b>Done</b>. Do not click Move to Trash.</li></ol><p><a class="dcm-btn pri" data-next href="x-apple.systempreferences:com.apple.preference.security?Security">I clicked Done: take me to Settings</a></p><p class="dcm-small">Downloaded it more than once? The file may be named Decipher 2, Decipher 3 and so on. Any of them works.</p>'},
    {t:'Allow it in Settings',b:'<p><a class="dcm-btn pri" href="x-apple.systempreferences:com.apple.preference.security?Security">Open Privacy &amp; Security</a></p><ol><li>Scroll down to <b>Security</b>. Next to the line about Decipher being blocked, press <b>Open Anyway</b>.</li><li>Enter your Mac password and press <b>Open</b>. A window says <b>Done</b>, and <b>chat.db</b> sits on your Desktop.</li><li>A window says <b>macOS said no</b>? Press <b>Open Settings</b>. In <a href="x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles">Full Disk Access</a> press the <b>+</b> button and choose <b>Decipher</b> (Finder shows it for you), or drag it into the list. Turn it on, then open Decipher again.</li></ol><p class="dcm-small">The buttons did not open Settings? Open <b>System Settings</b>, then <b>Privacy &amp; Security</b>. The Open Anyway button shows for a while after you click Done.</p>'},
    {t:'Use your Messages',b:'<ol><li>Open Hermit and choose <b>Sources</b>, then <b>Scrape</b>, then <b>Decipher Lab</b>.</li><li>Drag <b>chat.db</b> from your Desktop into the box and choose the chat you want.</li><li>When you finish, delete <b>chat.db</b> from your Desktop. It holds all your Messages.</li></ol><p><a class="dcm-btn pri" href="/hermit/app/" target="_blank" rel="noopener">Open Hermit</a></p>'}
  ];
  function done(title,text){
    var f=screen(title), inn=f.inn, cur=0, seen={};
    inn.appendChild(el('p','dcm-small',text));
    var dots=el('ol','dcm-st'), body=el('div','dcm-sb'), nav=el('div','dcm-row'); inn.appendChild(dots); inn.appendChild(body); inn.appendChild(nav);
    function show(n){
      cur=Math.max(0,Math.min(STEPS.length-1,n)); seen[cur]=1; var st=STEPS[cur];
      dots.textContent=''; STEPS.forEach(function(x,k){ var li=el('li'), b=el('button',(k===cur?'on':'')+(seen[k]&&k!==cur?' ok':'')); b.type='button'; b.textContent=(seen[k]&&k!==cur?'✓':(k+1)); b.title=x.t; b.setAttribute('aria-label','Step '+(k+1)+': '+x.t); if(k===cur) b.setAttribute('aria-current','step'); b.addEventListener('click',function(){ show(k); }); li.appendChild(b); dots.appendChild(li); });
      body.innerHTML='<h3>Step '+(cur+1)+' of '+STEPS.length+': '+st.t+'</h3>'+st.b;
      var ag=body.querySelector('[data-again]'); if(ag) ag.addEventListener('click',save);
      body.querySelectorAll('[data-next]').forEach(function(a){ a.addEventListener('click',function(){ setTimeout(function(){ show(cur+1); },150); }); });
      nav.textContent=''; var back=btn('← Back','',function(){ show(cur-1); }); back.disabled=cur===0; nav.appendChild(back);
      if(cur<STEPS.length-1) nav.appendChild(btn('Next step →','pri',function(){ show(cur+1); })); else nav.appendChild(btn('Close','pri',close));
    }
    show(0);
  }
  function code(o){
    o=o||{}; var f=screen('I have a code'), inn=f.inn;
    inn.appendChild(el('p','',o.msg||'Write the code your administrator gave you.'));
    var ci=field(inn,'Code','text',o.code,{max:40,cls:'dcm-code'}), m=msg(inn), row=el('div','dcm-row');
    var go=btn('Download','pri',function(){ var c=ci.value.replace(/\s+/g,''); if(!c){ m('Write the code.',true); ci.focus(); return; } if(!M){ m('The download is not open yet. Please come back soon.',true); return; } go.disabled=true; m('Checking ...');
      api('POST','deciphier',{code:c}).then(function(r){ if(r.ok&&r.json&&r.json.token){ TOKEN=r.json.token; save(); done('Decipher is downloading','Your code works. Decipher.zip is downloading.'+(r.json.owner?'':'')); return; } go.disabled=false; m(r.status===429?'Too many tries. Wait an hour, then try again.':r.status===0?'Cannot reach Felixa. Check your connection.':'That code is not valid, or it is used up.',true); }); });
    ci.addEventListener('keydown',function(e){ if(e.key==='Enter'){ e.preventDefault(); go.click(); } });
    row.appendChild(go); row.appendChild(btn('Back','',function(){ setup({noWait:true}); })); inn.appendChild(row); noMaster(inn); (o.code?go:ci).focus();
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
    row.appendChild(go); row.appendChild(btn('Back','',function(){ setup({noWait:true}); })); inn.appendChild(row); noMaster(inn); an.focus();
  }
  function wait(){
    var rq=getReq()||{}, f=screen('Your request was sent'), inn=f.inn;
    inn.appendChild(el('p','','Your request was sent'+(rq.email?' for '+rq.email:'')+'. Waiting for the master to approve it. You can leave this window open or come back later in this browser.'));
    var m=msg(inn), row=el('div','dcm-row'), chk=btn('Check now','pri',function(){ check(true); });
    row.appendChild(chk);
    row.appendChild(btn('Cancel the request','danger',function(){ var q=el('div','dcm-ask'); q.setAttribute('role','alert'); q.appendChild(el('span','','Cancel your request? You can send a new one later.')); var r2=el('div','dcm-row'), yy=btn('Yes, cancel it','danger',function(){ setReq(null); setup({noWait:true}); }), nn=btn('No, keep waiting','',function(){ q.remove(); chk.focus(); }); r2.appendChild(yy); r2.appendChild(nn); q.appendChild(r2); inn.insertBefore(q,row); nn.focus(); }));
    inn.appendChild(row); site(inn);
    function check(manual){ var r0=getReq(); if(!r0) return; if(manual) m('Checking ...'); api('GET','request/'+encodeURIComponent(r0.id)+'?secret='+encodeURIComponent(r0.secret||'')).then(function(r){ if(!box) return; var j=r.json||{};
      if(r.ok&&j.status==='approved'&&j.code){ stop(); setReq(null); code({code:String(j.code),msg:'Approved. Your code is filled in. Press Download.'}); }
      else if(r.ok&&j.status==='denied'){ stop(); setReq(null); setup({noWait:true,note:'The master did not approve this request.'}); }
      else if(r.status===404){ stop(); setReq(null); setup({noWait:true,note:'That request is no longer known. You can send a new one.'}); }
      else m(manual?(r.status===0?'Cannot reach the master. Check the connection.':'Still waiting for the master.'):'',false); }); }
    chk.focus(); poll=setInterval(function(){ if(!document.hidden) check(false); },8000); setTimeout(function(){ check(false); },400);
  }
  function start(mode){ if(M&&!cfg){ api('GET','config').then(function(r){ if(r.ok&&r.json) cfg=r.json; }); } if(mode==='setup') setup(); else if(mode==='guide') done('Set up Decipher on your Mac','Follow these four steps. Each one opens the right place for you.'); else download(); }
  document.addEventListener('click',function(e){ var t=e.target.closest&&e.target.closest('[data-deciphier-install],[data-deciphier-setup],[data-deciphier-guide]'); if(!t) return; e.preventDefault(); start(t.hasAttribute('data-deciphier-guide')?'guide':t.hasAttribute('data-deciphier-setup')?'setup':'download'); });
  if('serviceWorker' in navigator) navigator.serviceWorker.register('/hermit/deciphier/sw.js',{scope:'/hermit/deciphier/'}).catch(function(){});
  if(M) api('GET','config').then(function(r){ if(r.ok&&r.json) cfg=r.json; });
})();
