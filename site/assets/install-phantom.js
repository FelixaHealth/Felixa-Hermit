/* One-click install of Phantom from the website (Chrome, Edge and other browsers that offer it).
   The Phantom pages point at the app's manifest and register its launcher worker. A button that opens Phantom then installs at once.
   The installed app opens /phantom/app/, which sends the window on to Phantom. Where the browser offers no one-tap install (iPhone, Safari, Firefox), the button opens Phantom as before. */
(function(){
  var APP='/phantom/app/', offer=null;
  if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register(APP+'sw.js',{scope:APP}).catch(function(){});
  window.addEventListener('beforeinstallprompt',function(e){ e.preventDefault(); offer=e; document.querySelectorAll('.dl-row a.btn[href^="https://phantomapp.felixahealth.com/"]').forEach(function(a){ a.textContent='Install Phantom'; }); });
  window.addEventListener('appinstalled',function(){ offer=null; });
  document.addEventListener('click',function(e){
    var a=e.target.closest&&e.target.closest('a[href^="https://phantomapp.felixahealth.com/"]'); if(!a||!offer) return;
    e.preventDefault(); var o=offer; offer=null;
    try{ o.prompt(); o.userChoice.then(function(c){ if(c&&c.outcome==='accepted') a.textContent='Installed. Open Phantom from your home screen.'; }); }catch(x){ location.href=a.href; }
  });
})();
