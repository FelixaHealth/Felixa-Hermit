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
{t:'Install Hermit as an app',b:'<p>Deciphier hands your Messages to Hermit, so install Hermit first. It is free.</p><p><a class="btn pri" href="'+APP+'" target="_blank" rel="noopener">Open the Hermit install page</a></p><ol><li>Chrome or Edge: choose <b>Install</b> in the address bar.</li><li>Safari on Mac: <b>File</b>, then <b>Add to Dock</b>.</li></ol>'},
{t:'Get Deciphier',b:'<p>Deciphier is a separate Mac app. It costs <b>$8.99 USD per month</b> with unlimited usage.</p><p><button type="button" class="btn pri" disabled aria-disabled="true">Checkout opens soon</button></p><p class="gd-s">After you subscribe, <b>Deciphier.zip</b> lands in your Downloads folder.</p>'},
{t:'Open Deciphier',b:'<ol><li>Open <b>Downloads</b> and double-click <b>Deciphier.zip</b>.</li><li>Right-click <b>Deciphier</b>, choose <b>Open</b>, then <b>Open</b> again. macOS asks once.</li><li>A window says <b>Done</b>. <b>chat.db</b> now sits on your Desktop.</li></ol>'},
{t:'If macOS says no',b:'<p>Terminal needs Full Disk Access, once.</p><ol><li>Open <b>System Settings</b>, then <b>Privacy &amp; Security</b>, then <b>Full Disk Access</b>.</li><li>Turn on <b>Terminal</b>. Missing? Press <b>+</b>, choose <b>Applications</b>, <b>Utilities</b>, <b>Terminal</b>.</li><li>Quit Terminal with <kbd>&#8984;</kbd> <kbd>Q</kbd> and open Deciphier again.</li></ol><p class="gd-s">macOS blocks Deciphier itself? Stay in Privacy &amp; Security, scroll to Security and press <b>Open Anyway</b>.</p>'},
{t:'Drop chat.db into Hermit',b:'<ol><li>Open Hermit and choose <b>Sources</b>, then <b>Scrape</b>, then <b>Decipher Lab</b>.</li><li>Drag <b>chat.db</b> from your Desktop into the box.</li><li>Choose the chat you want. Hermit reads only that one.</li><li>When you finish, delete <b>chat.db</b> from your Desktop. It holds all your Messages.</li></ol>'}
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
  list.querySelectorAll('[data-k]').forEach(function(b){b.addEventListener('click',function(){show(+b.dataset.k)})});}
 show(0);
}
function init(){document.querySelectorAll('[data-guide-inline]').forEach(mount)}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
