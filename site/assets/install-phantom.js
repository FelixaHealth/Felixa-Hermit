/* One-click install of Phantom from the website (Chrome, Edge and other browsers that offer it).
   The Phantom pages point at the app's manifest and register its launcher worker. A button that opens Phantom then installs at once.
   The installed app opens /phantom/app/, which sends the window on to Phantom. Where the browser offers no one-tap install (iPhone, Safari, Firefox), the button opens Phantom as before. */
(function(){
  var APP='/phantom/app/', offer=null;
  if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register(APP+'sw.js',{scope:APP}).catch(function(){});
  window.addEventListener('beforeinstallprompt',function(e){ e.preventDefault(); offer=e;  });
  window.addEventListener('appinstalled',function(){ offer=null; });
})();
