/* Clickable step-by-step guides, drawn inline wherever <div data-guide-inline="hermit|deciphier"> sits. */
(function(){
var APP='/hermit/app/?install=1';var PH='https://phantom.felixahealth.com/';
var G={
hermit:[
{t:'Open the Hermit app page',b:'<p>Hermit installs like an app. It opens in its own window and starts from the Dock or Start menu. Installing is free.</p><p><a class="btn pri" href="'+APP+'" target="_blank" rel="noopener">Open the install page</a></p><p class="gd-s">The page opens in a new tab. Come back here for the next step.</p>'},
{t:'Install it from your browser',b:'<ol><li><b>Chrome or Edge on Mac or PC:</b> click the install icon at the right end of the address bar, or press <b>Download the app</b> on the page, then choose <b>Install</b>.</li><li><b>Safari on Mac:</b> choose <b>File</b>, then <b>Add to Dock</b>, then <b>Add</b>.</li><li><b>iPhone or iPad:</b> tap <b>Share</b>, then <b>Add to Home Screen</b>, then <b>Add</b>.</li></ol><p class="gd-s">No Install button? The page lists the steps for your browser.</p>'},
{t:'Open Hermit and sign in',b:'<ol><li>Open <b>Hermit</b> from your Dock, Launchpad or Start menu.</li><li>Enter your access code. No code yet? <a href="/hermit/#access">Request access</a> and start the 14-day trial.</li></ol>'},
{t:'Read your first chat',b:'<ol><li>Choose <b>Sources</b>, then pick how your chat arrives: screenshots, pasted text or a file.</li><li>Press <b>Analyse</b> and watch the stages appear message by message.</li></ol><p class="gd-s">Your chat is read once. The words are not kept.</p>'}
],
deciphier:[
{t:'Get Decipher',b:'<p>Decipher is its own Mac app, separate from Hermit. It costs <b>$19.99 USD one time</b>, or is <b>free with Hermit</b>. Press Install, then use a code or ask for access.</p><p><button type="button" class="btn pri" data-deciphier-install>Install</button></p><p class="gd-s">Press <b>Install</b> and write your access code. <b>Decipher.zip</b> downloads at once to your Downloads folder.</p>'},
{t:'Open Decipher',b:'<ol><li>Open <b>Downloads</b>, double-click <b>Decipher.zip</b>, then double-click the <b>Decipher</b> app. It has its own icon.</li><li>macOS says <b>Not Opened</b>. Click <b>Done</b>. Do not click Move to Trash.</li></ol><p><a class="btn pri" data-next href="x-apple.systempreferences:com.apple.preference.security?Security">I clicked Done: take me to Settings</a></p>'},
{t:'Allow it in Settings',b:'<p><a class="btn pri" href="x-apple.systempreferences:com.apple.preference.security?Security">Open Privacy &amp; Security</a></p><ol><li>Scroll down to <b>Security</b>. Next to the line about Decipher being blocked, press <b>Open Anyway</b>.</li><li>Enter your Mac password and press <b>Open</b>. A window says <b>Done</b>, and <b>chat.db</b> sits on your Desktop.</li><li>A window says <b>macOS said no</b>? Press <b>Open Settings</b>. In <a href="x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles">Full Disk Access</a> press the <b>+</b> button and choose <b>Decipher</b> (Finder shows it for you), or drag it into the list. Turn it on, then open Decipher again.</li></ol><p class="gd-s">The buttons did not open Settings? Open <b>System Settings</b>, then <b>Privacy &amp; Security</b>. Open Anyway shows for a while after you click Done.</p>'},
{t:'Use it in Hermit',b:'<ol><li>Hermit reads the file. No Hermit yet? <a href="'+APP+'" target="_blank" rel="noopener">Install it here</a>. It is free.</li><li>Open Hermit and choose <b>Sources</b>, then <b>Scrape</b>, then <b>Decipher Lab</b>.</li><li>Drag <b>chat.db</b> from your Desktop into the box.</li><li>Choose the chat you want. Hermit reads only that one.</li><li>When you finish, delete <b>chat.db</b> from your Desktop. It holds all your Messages.</li></ol>'}
],
phantom:[
{t:'Open Phantom',b:'<p>Phantom installs like an app. It opens in its own window and starts from the Dock or Start menu.</p><p><a class="btn pri" href="'+PH+'" target="_blank" rel="noopener">Open Phantom</a></p><p class="gd-s">It opens in a new tab. Come back here for the next step.</p>'},
{t:'Install it from your browser',b:'<ol><li><b>Chrome or Edge on Mac or PC:</b> click the install icon at the right end of the address bar, then choose <b>Install</b>.</li><li><b>Safari on Mac:</b> choose <b>File</b>, then <b>Add to Dock</b>, then <b>Add</b>.</li><li><b>iPhone or iPad:</b> tap <b>Share</b>, then <b>Add to Home Screen</b>, then <b>Add</b>.</li></ol>'},
{t:'Sign in with your access code',b:'<ol><li>Open <b>Phantom</b> from your Dock, Launchpad or Start menu.</li><li>Enter the access code the Felixa team sent you.</li></ol>'},
{t:'Set up your workplace',b:'<ol><li>Choose the kind of place: online community, team or chat. Add its name and where people talk.</li><li>Press <b>New</b> and add your conversations: a chat export, comments, a transcript or pasted text.</li><li>Turn on <b>Incognito</b> if you want names taken out before anything reads the messages.</li></ol>'},
{t:'Read the report',b:'<ol><li>Choose your engine and press run.</li><li>Open the report: 13 communication signals, measures over time, alerts and badges for what your community does well.</li></ol><p class="gd-s">Keep the same sensitivity between checks if you want them to compare.</p>'}
]};
function mount(el){
 var steps=G[el.getAttribute('data-guide-inline')];if(!steps)return;
 var cur=0,done={};
 el.className=(el.className+' gd-box').trim();
 el.innerHTML='<div class="gd-g"><ol class="gd-l"></ol><div class="gd-b"></div></div>';
 var list=el.querySelector('.gd-l'),box=el.querySelector('.gd-b');
 function show(n,f){cur=Math.max(0,Math.min(steps.length-1,n));done[cur]=1;var s=steps[cur];
  list.innerHTML=steps.map(function(x,k){var ok=done[k]&&k!==cur;return '<li><button type="button" data-k="'+k+'" class="'+(k===cur?'on':'')+(ok?' ok':'')+'"'+(k===cur?' aria-current="step"':'')+'><i>'+(ok?'&#10003;':(k+1))+'</i><span>'+x.t+'</span></button></li>'}).join('');
  box.innerHTML='<h3>Step '+(cur+1)+' of '+steps.length+': '+s.t+'</h3>'+s.b+'<div class="gd-n"><button type="button" class="btn" data-n="-1"'+(cur===0?' disabled':'')+'>&larr; Back</button><button type="button" class="btn pri" data-n="1"'+(cur===steps.length-1?' disabled':'')+'>Next step &rarr;</button></div>';
  box.querySelectorAll('[data-n]').forEach(function(b){b.addEventListener('click',function(){show(cur+(+b.dataset.n))})});
  box.querySelectorAll('[data-next]').forEach(function(a){a.addEventListener('click',function(){setTimeout(function(){show(cur+1)},150)})});
  list.querySelectorAll('[data-k]').forEach(function(b){b.addEventListener('click',function(){show(+b.dataset.k)})});}
 show(0);
}
function init(){document.querySelectorAll('[data-guide-inline]').forEach(mount)}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
