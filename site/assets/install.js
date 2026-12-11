/* One-click install of the Hermit app from the website (Chrome, Edge and other browsers that offer it).
   The website pages point at the app's manifest and register its service worker, so the browser can offer Install right here.
   A "Download Hermit" button then installs at once. Where the browser offers no one-tap install (iPhone, Safari, Firefox), the button opens the install page as before. */
(function(){
  var APP='/hermit/app/', offer=null;
  if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register(APP+'sw.js',{scope:APP}).catch(function(){});
  window.addEventListener('beforeinstallprompt',function(e){ e.preventDefault(); offer=e; });
  window.addEventListener('appinstalled',function(){ offer=null; });
  document.addEventListener('click',function(e){
    var a=e.target.closest&&e.target.closest('a[href^="'+APP+'?install=1"]'); if(!a||!offer) return;
    e.preventDefault(); var o=offer; offer=null;
    try{ o.prompt(); o.userChoice.then(function(c){ if(c&&c.outcome==='accepted') a.textContent='Installed. Open Hermit from your home screen.'; }); }catch(x){ location.href=a.href; }
  });
})();
