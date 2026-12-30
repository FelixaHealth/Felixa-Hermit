/* One-click install of the Hermit app from the website (Chrome, Edge and other browsers that offer it).
   The website pages point at the app's manifest and register its service worker, so the browser can offer Install right here.
   A "Download Hermit" button then installs at once. Where the browser offers no one-tap install (iPhone, Safari, Firefox), the button opens the install page as before. */
(function(){
  var APP='/hermit/app/', offer=null;
  if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register(APP+'sw.js',{scope:APP}).catch(function(){});
  
  window.addEventListener('beforeinstallprompt',function(e){ e.preventDefault(); offer=e;  });
  window.addEventListener('appinstalled',function(){ offer=null; });
  /* A browser built into another app (the Google app, Gmail, Messages ...) has no service workers and cannot install anything.
     There the button hands the page straight to Safari (iPhone) or Chrome (Android), so nothing needs copying. */
  if(!('serviceWorker' in navigator)){
    var ua=navigator.userAgent||'', ios=/iPad|iPhone|iPod/.test(ua)||(/Macintosh/.test(ua)&&(navigator.maxTouchPoints||0)>1), android=/Android/.test(ua), full=location.origin+APP+'app.html';
    document.querySelectorAll('a[href^="'+APP+'app.html"]').forEach(function(a){
      if(ios) a.href=full.replace(/^https:/,'x-safari-https:'); else if(android) a.href='intent://'+full.replace(/^https?:\/\//,'')+'#Intent;scheme=https;package=com.android.chrome;end'; });
  }
})();

/* "Download app on your phone": the button opens the phone's Share sheet for this install page. */
(function(){ var b=document.getElementById('phone-share'); if(!b) return;
  if(!navigator.share){ b.hidden=true; return; }
  b.addEventListener('click',function(){ try{ navigator.share({title:'Felixa Hermit',url:location.origin+'/hermit/app/'}).catch(function(){}); }catch(e){} }); })();
