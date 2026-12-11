/* One-click install of the Hermit app from the website (Chrome, Edge and other browsers that offer it).
   The website pages point at the app's manifest and register its service worker, so the browser can offer Install right here.
   A "Download Hermit" button then installs at once. Where the browser offers no one-tap install (iPhone, Safari, Firefox), the button opens the install page as before. */
(function(){
  var APP='/hermit/app/', offer=null;
  if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register(APP+'sw.js',{scope:APP}).catch(function(){});
  var BTN='a.btn[href^="'+APP+'?install=1"]', ua0=navigator.userAgent||'';
  function label(t){ document.querySelectorAll(BTN).forEach(function(a){ if(a.closest('.dl-row')) a.textContent=t; }); }
  /* The button says what it will do on this device. */
  if(/iPad|iPhone|iPod/.test(ua0)||(/Macintosh/.test(ua0)&&(navigator.maxTouchPoints||0)>1)) label('Add Hermit to Home Screen');
  window.addEventListener('beforeinstallprompt',function(e){ e.preventDefault(); offer=e; label('Install Hermit'); });
  window.addEventListener('appinstalled',function(){ offer=null; });
  /* A browser built into another app (the Google app, Gmail, Messages ...) has no service workers and cannot install anything.
     There the button hands the page straight to Safari (iPhone) or Chrome (Android), so nothing needs copying. */
  if(!('serviceWorker' in navigator)){
    var ua=navigator.userAgent||'', ios=/iPad|iPhone|iPod/.test(ua)||(/Macintosh/.test(ua)&&(navigator.maxTouchPoints||0)>1), android=/Android/.test(ua), full=location.origin+APP+'?install=1';
    document.querySelectorAll('a[href^="'+APP+'?install=1"]').forEach(function(a){
      if(ios) a.href=full.replace(/^https:/,'x-safari-https:'); else if(android) a.href='intent://'+full.replace(/^https?:\/\//,'')+'#Intent;scheme=https;package=com.android.chrome;end'; });
  }
  document.addEventListener('click',function(e){
    var a=e.target.closest&&e.target.closest('a[href^="'+APP+'?install=1"]'); if(!a||!offer) return;
    e.preventDefault(); var o=offer; offer=null;
    try{ o.prompt(); o.userChoice.then(function(c){ if(c&&c.outcome==='accepted') a.textContent='Installed. Open Hermit from your home screen.'; }); }catch(x){ location.href=a.href; }
  });
})();
