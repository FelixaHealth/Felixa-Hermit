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
{t:'Get your code',b:'<p>Decipher asks for a code the first time you open it. Ask for it now, so it is ready when you need it.</p><p><button type="button" class="btn pri big" data-deciphier-setup>Ask for my code</button></p><p class="gd-s">Felixa sends it by e-mail after the owner approves. It costs <b>$19.99 USD one time</b>, or is <b>free with Hermit</b>. Already have a code? Press <b>Next step</b>.</p>'},
{t:'Download Decipher',b:'<img class="dc-hero" src="/assets/deciphier-art.png" alt="Felixa Decipher" width="140" height="140"><p>Felixa Decipher is its own Mac app for Apple Silicon Macs (M1 or newer).</p><p><button type="button" class="btn pri big" data-deciphier-install>Download Decipher</button></p><p class="gd-s">Press <b>Download for Mac</b> in the window that opens. <b>Felixa-Decipher.dmg</b> goes to your Downloads folder.</p>'},
{t:'Install it',b:'<ol><li>Open <b>Downloads</b> and double-click <b>Felixa-Decipher.dmg</b>.</li><li>Drag <b>Felixa Decipher</b> onto <b>Applications</b>, then open it from Applications, not from the installer window.</li></ol><figure class="gd-shot"><img src="/assets/guide/dc-installer.png" alt="The installer window with Felixa Decipher and the Applications folder" loading="lazy"><figcaption>Drag the app onto Applications.</figcaption></figure>'},
{t:'Open Decipher',b:'<ol><li>Open <b>Applications</b> and double-click <b>Felixa Decipher</b>.</li><li>macOS says <b>Not Opened</b>. Click <b>Done</b>. Do not click Move to Trash.</li></ol><p class="gd-s">The installer window also holds two shortcuts. <b>Step 2 - Open Anyway</b> opens the Settings page for you.</p><figure class="gd-shot"><img src="/assets/guide/dc-notopened.png" alt="The macOS window that says Felixa Decipher was not opened" loading="lazy"><figcaption>macOS says Not Opened. Press Done.</figcaption></figure><p><a class="btn pri" data-next href="x-apple.systempreferences:com.apple.preference.security?Security">I clicked Done: take me to Settings</a></p>'},
{t:'Allow it in Settings',b:'<p><a class="btn pri" href="x-apple.systempreferences:com.apple.preference.security?Security">Open Privacy &amp; Security</a></p><ol><li>Scroll down to <b>Security</b>. Next to the line about Felixa Decipher, press <b>Open Anyway</b>.</li><li>Enter your Mac password and press <b>Open</b>.</li></ol><p class="gd-s">Open Anyway shows for a while after you click Done. It is not there? Open Felixa Decipher again.</p>'},
{t:'Enter your code',b:'<p>Decipher asks for a code once and checks it with Felixa. It sends no messages. No code yet? Go back to step 1 and press <b>Ask for my code</b>.</p><figure class="gd-shot"><img src="/assets/guide/dc-code.png" alt="The Decipher code screen" loading="lazy"><figcaption>Type your code and press Continue. Early build: the latest also shows the logo.</figcaption></figure>'},
{t:'Allow Full Disk Access',b:'<p>Decipher shows a setup window. Press <b>Open Privacy Settings</b>.</p><ol><li>In <a href="x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles">Full Disk Access</a>, turn on <b>Felixa Decipher</b>. It is missing? Press <b>+</b> and choose it from Applications.</li><li>Quit Decipher and open it again.</li></ol><figure class="gd-shot"><img src="/assets/guide/dc-denied.png" alt="The window that says macOS said no" loading="lazy"><figcaption>If macOS says no, press Open Settings.</figcaption></figure><figure class="gd-shot"><img src="/assets/guide/dc-fda.png" alt="The Full Disk Access list" loading="lazy"><figcaption>Turn on Felixa Decipher. Press + if it is missing.</figcaption></figure>'},
{t:'Choose your chat',b:'<ol><li>In Decipher press <b>Check access</b>, then <b>Connect Messages</b>.</li><li>Pick the chat you want from the list on the left.</li><li>Check the messages on the right. Decipher replaces the names with Person 1, Person 2 and so on.</li></ol><p class="gd-s">Decipher reads your Messages on your Mac only. Nothing is uploaded.</p>'},
{t:'Save and load into Hermit',b:'<ol><li>Press <b>Download JSON</b> (or <b>Download CSV</b>) and choose a folder, for example Downloads.</li><li>Open Hermit and add that file to your analysis.</li><li>Delete the file afterwards, because it is not encrypted.</li></ol><p><a class="btn pri big" href="'+APP+'">Open Hermit</a></p>'},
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
