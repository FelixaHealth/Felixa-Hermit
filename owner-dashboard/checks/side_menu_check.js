// Browser check of the side menu (owner-dashboard/web/sidemenu.js) on Hermit Master and the Training Lab, desktop and phone width. Made-up data only.
// Start the dashboard for a test first (private test machine only): HERMIT_DATA=<empty folder> HERMIT_NO_2FA=1 HERMIT_MIN_PASSWORD=1 HERMIT_DEMO=1 HERMIT_PORT=18830 python3 server.py
// and create the owner (email owner@example.com, password pw-test-1) with store.put_owner. The check changes that password once, so reset it before a second run. Run: node owner-dashboard/checks/side_menu_check.js
const { chromium } = require('playwright');
const B=process.env.MENU_BASE||'http://127.0.0.1:18830';
const SHOTS=process.env.MENU_SHOTS||require('os').tmpdir(), shot=n=>require('path').join(SHOTS,n);
const res=[]; const ok=(c,m)=>{ res.push((c?'PASS ':'FAIL ')+m); };
(async()=>{
 const b=await chromium.launch();
 async function login(ctx){ const r=await ctx.request.post(B+'/api/login',{data:{email:'owner@example.com',password:'pw-test-1'}}); return r.status(); }
 // desktop
 let ctx=await b.newContext({viewport:{width:1280,height:800}}); const st=await login(ctx); ok(st===200,'login '+st);
 let p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(String(e).slice(0,150)));
 await p.goto(B+'/'); await p.waitForSelector('#hsm',{timeout:10000});
 ok(await p.locator('#hsm').isVisible(),'Master: side menu visible');
 const items=await p.locator('#hsm .tx').allInnerTexts(); console.log('menu items:',items.join(' | '));
 ok(items.includes('Training Lab')&&items.includes('Hermit Master')&&items.includes('Settings'),'owner sees Hermit Master, Training Lab, Settings');
 ok(!/Teach\b/.test(await p.locator('#hsm').innerText()),'no "Teach" label in the menu');
 ok(await p.locator('header a:has-text("Password")').count()===0,'old header Password link removed');
 await p.screenshot({path:shot('master_open.png')});
 // fold
 await p.click('.hsm-fold'); await p.waitForTimeout(400); const w1=await p.locator('#hsm').evaluate(n=>n.getBoundingClientRect().width); ok(w1<80,'folded width '+w1);
 const pad=await p.evaluate(()=>getComputedStyle(document.body).paddingLeft); ok(parseInt(pad)<80,'content padding follows the fold '+pad);
 await p.screenshot({path:shot('master_folded.png')});
 await p.reload(); await p.waitForSelector('#hsm'); ok(await p.evaluate(()=>document.documentElement.classList.contains('hsm-folded')),'fold choice remembered after reload');
 await p.click('.hsm-fold'); ok(await p.evaluate(()=>!document.documentElement.classList.contains('hsm-folded')),'unfold');
 // groups
 await p.click('button.hsm-i[data-g="settings"]'); ok(await p.locator('#hsm-g-settings').isVisible(),'Settings group opens');
 ok(await p.locator('#hsm-g-settings >> text=Change password').isVisible(),'Change password is under Settings');
 await p.screenshot({path:shot('master_settings.png')});
 // password dialog wrong current
 await p.click('[data-act=pw]'); await p.waitForSelector('dialog#hsm-pw[open]');
 await p.fill('#hsm-cur','wrong-pass'); await p.fill('#hsm-new','new-pass-2'); await p.click('dialog#hsm-pw button.go'); await p.waitForTimeout(800);
 const em=await p.locator('#hsm-pw .msg').innerText(); ok(/./.test(em)&&/err/.test(await p.locator('#hsm-pw .msg').getAttribute('class')),'wrong current password shows an error: "'+em+'"');
 await p.screenshot({path:shot('password_dialog.png')});
 await p.fill('#hsm-cur','pw-test-1'); await p.fill('#hsm-new','pw-test-2'); await p.click('dialog#hsm-pw button.go'); await p.waitForTimeout(800);
 ok(/Password changed/.test(await p.locator('#hsm-pw .msg').innerText()),'password changed message');
 await p.keyboard.press('Escape'); await p.waitForTimeout(200); ok(await p.locator('dialog#hsm-pw').count()===0,'Escape closes the dialog');
 // views via menu
 if((await p.locator('button.hsm-i[data-g="master"]').getAttribute('aria-expanded'))!=='true') await p.click('button.hsm-i[data-g="master"]'); await p.click('a[data-k="master:price"]'); await p.waitForTimeout(500);
 ok(await p.locator('#tab-price').getAttribute('aria-selected')==='true','menu "Price" switches the Master tab');
 ok(await p.locator('a[data-k="master:price"]').getAttribute('aria-current')==='page','Price marked as current');
 // go to Training Lab
 if((await p.locator('button.hsm-i[data-g="lab"]').getAttribute('aria-expanded'))!=='true') await p.click('button.hsm-i[data-g="lab"]'); await p.click('a[data-k="lab:overview"]'); await p.waitForURL(/teach\.html/); await p.waitForSelector('#hsm'); await p.waitForTimeout(1200);
 ok(await p.locator('#hsm').isVisible(),'Training Lab: menu visible'); ok(/Training Lab/.test(await p.title()),'tab title "'+await p.title()+'"');
 await p.screenshot({path:shot('lab_open.png')});
 const overlap=await p.evaluate(()=>{ const m=document.getElementById('hsm').getBoundingClientRect().right; const a=document.getElementById('app').getBoundingClientRect().left; return [Math.round(m),Math.round(a)]; }); ok(overlap[1]>=overlap[0],'Training Lab content starts right of the menu '+overlap);
 ok(await p.locator('a[data-k="lab:overview"]').getAttribute('aria-current')==='page','Home marked as current');
 const labItems=(await p.locator('#hsm-g-lab .tx').allInnerTexts()).join('|'); ok(labItems==='Home|Play|Rate chats|Chats and raters|Results','Training Lab group reads '+labItems);
 await p.goto(B+'/teach.html#dashboard'); await p.waitForTimeout(800); ok(await p.locator('a[data-k="lab:dashboard"]').getAttribute('aria-current')==='page','hash route marks Results');
 for(const h of ['accuracy','marks','models','study']){ await p.goto(B+'/teach.html#'+h); await p.waitForTimeout(600); ok(await p.locator('a[data-k="lab:dashboard"]').getAttribute('aria-current')==='page','old route #'+h+' marks Results'); }
 ok(errs.length===0,'no page errors '+JSON.stringify(errs));
 await ctx.close();
 // phone
 ctx=await b.newContext({viewport:{width:390,height:800}}); await ctx.request.post(B+'/api/login',{data:{email:'owner@example.com',password:'pw-test-2'}});
 p=await ctx.newPage(); const e2=[]; p.on('pageerror',e=>e2.push(String(e).slice(0,150)));
 await p.goto(B+'/'); await p.waitForSelector('#hsm-burger',{timeout:10000});
 ok(!(await p.locator('#hsm').evaluate(n=>n.getBoundingClientRect().right>0&&getComputedStyle(n).transform==='none')),'phone: menu closed at start');
 ok(await p.locator('#hsm-burger').isVisible(),'phone: Menu button visible');
 const hs=await p.evaluate(()=>document.documentElement.scrollWidth>document.documentElement.clientWidth+1); ok(!hs,'phone: no horizontal page scroll');
 await p.screenshot({path:shot('phone_closed.png')});
 await p.click('#hsm-burger'); await p.waitForTimeout(350); ok(await p.evaluate(()=>document.documentElement.classList.contains('hsm-open')),'phone: drawer opens');
 await p.screenshot({path:shot('phone_open.png')});
 await p.keyboard.press('Escape'); await p.waitForTimeout(300); ok(await p.evaluate(()=>!document.documentElement.classList.contains('hsm-open')),'phone: Escape closes the drawer');
 await p.goto(B+'/teach.html#play'); await p.waitForTimeout(1200); ok(await p.locator('#hsm-burger').isVisible(),'phone: Menu button shown on Play home'); await p.click('[data-pl=start]'); await p.waitForTimeout(600); ok(!(await p.locator('#hsm-burger').isVisible()),'phone: Menu button hidden during a round (the round has its own close button)');
 await p.goto(B+'/teach.html#overview'); await p.waitForTimeout(1200); ok(await p.locator('#hsm-burger').isVisible(),'phone: Menu button back on Training Lab Home');
 await p.screenshot({path:shot('phone_lab.png')});
 ok(e2.length===0,'phone: no page errors '+JSON.stringify(e2));
 await b.close(); console.log(res.join('\n'));
})().catch(e=>{console.error('FAIL',e.message.slice(0,400)); console.log(res.join('\n')); process.exit(1)});
