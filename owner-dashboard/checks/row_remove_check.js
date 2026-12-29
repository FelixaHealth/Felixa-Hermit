// Browser check of the small x and the swipe to the left that remove an organization or person (menu list and Manage Access), phone width. Made-up data only.
// Start a throw-away Master: HERMIT_LICENSE=1 HERMIT_DATA=<empty folder> HERMIT_NO_2FA=1 HERMIT_MIN_PASSWORD=1 HERMIT_PORT=18831 python3 server.py ; make a test owner with store.put_owner who has accepted the terms (give its sign-in as ROW_EMAIL and ROW_PASSWORD),
// and set up five organizations (Bbhhb, Bbvv, Felixa Test, Master Phantom, Zed Clinic) with POST /api/license/signup. Run: node owner-dashboard/checks/row_remove_check.js
const { chromium } = require('playwright');
const B=process.env.ROW_BASE||'http://127.0.0.1:18831', S=process.env.ROW_SHOTS||require('os').tmpdir(); const res=[]; const ok=(c,m)=>res.push((c?'PASS ':'FAIL ')+m);
(async()=>{
 const b=await chromium.launch();
 const ctx=await b.newContext({viewport:{width:390,height:800},deviceScaleFactor:2});
 await ctx.request.post(B+'/api/login',{data:{email:process.env.ROW_EMAIL,password:process.env.ROW_PASSWORD}});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(String(e)));
 await p.goto(B+'/'); await p.waitForSelector('#hsm-burger'); await p.waitForTimeout(1000);
 await p.click('#hsm-burger'); await p.click('button.hsm-i[data-g="orgs"]'); await p.waitForTimeout(500);
 const rows=()=>p.locator('li.hsm-org').count();
 ok(await rows()===5,'five organizations in the menu: '+await rows());
 ok(await p.locator('li.hsm-org .rdx').count()===5,'each row has a small x');
 // x -> asks inside the row
 await p.locator('li.hsm-org',{hasText:'Zed Clinic'}).locator('.rdx').click();
 const strip=p.locator('li.hsm-org .rd-strip'); ok(await strip.isVisible(),'x opens the question in the same row');
 ok(/Remove Zed Clinic/.test(await strip.getAttribute('aria-label')),'the question names it');
 const bb=await p.locator('li.hsm-org',{hasText:'Zed Clinic'}).boundingBox(); const sb=await strip.boundingBox(); ok(Math.abs(bb.height-sb.height)<2&&Math.abs(bb.y-sb.y)<2,'strip fills exactly the row '+JSON.stringify([bb.height,sb.height]));
 await p.screenshot({path:S+'/rowx_menu_ask.png'});
 await strip.locator('.rd-no').click(); ok(await p.locator('.rd-strip').count()===0,'Cancel closes it'); ok(await rows()===5,'nothing removed');
 // swipe left on Felixa Test
 const r=p.locator('li.hsm-org',{hasText:'Felixa Test'}); const bx=await r.boundingBox();
 await p.mouse.move(bx.x+bx.width-60,bx.y+bx.height/2); await p.mouse.down(); await p.mouse.move(bx.x+bx.width-100,bx.y+bx.height/2,{steps:5}); await p.mouse.move(bx.x+bx.width-160,bx.y+bx.height/2,{steps:5}); await p.mouse.up();
 await p.waitForTimeout(250); ok(await r.locator('.rd-strip').isVisible(),'swipe left opens the question'); ok(!/\/organization/.test(p.url()),'the swipe did not open the folder: '+p.url());
 await r.locator('.rd-yes').click({timeout:3000}); await p.waitForTimeout(900);
 ok(await rows()===4,'Remove takes the row away: '+await rows());
 ok((await p.locator('li[data-g="orgs"] .hsm-count').innerText()).trim()==='4','count shows 4');
 // short drag does nothing
 const r2=p.locator('li.hsm-org',{hasText:'Bbvv'}); const b2=await r2.boundingBox();
 await p.mouse.move(b2.x+200,b2.y+b2.height/2); await p.mouse.down(); await p.mouse.move(b2.x+180,b2.y+b2.height/2,{steps:3}); await p.mouse.up(); await p.waitForTimeout(200);
 ok(await p.locator('.rd-strip').count()===0,'a short drag asks nothing');
 // Manage Access hub
 await p.goto(B+'/licences.html'); await p.waitForSelector('.acard'); await p.waitForTimeout(600);
 ok(await p.locator('.acard').count()===4,'hub shows 4 cards (the removed one is gone)');
 ok(await p.locator('.acard .rdx').count()===4,'each card has an x');
 await p.screenshot({path:S+'/rowx_hub.png'});
 const card=p.locator('.acard',{hasText:'Zed Clinic'}); await card.locator('.rdx').click();
 ok(await card.locator('.rd-strip').isVisible(),'card: x asks inside the card'); ok(/licences/.test(p.url()),'x did not open the card');
 await p.screenshot({path:S+'/rowx_hub_ask.png'});
 await card.locator('.rd-yes').click(); await p.waitForTimeout(1200);
 ok(await p.locator('.acard').count()===3,'card removed: '+await p.locator('.acard').count());
 // swipe a card
 const c2=p.locator('.acard',{hasText:'Bbhhb'}); const cb=await c2.boundingBox();
 await p.mouse.move(cb.x+cb.width-40,cb.y+60); await p.mouse.down(); await p.mouse.move(cb.x+cb.width-90,cb.y+60,{steps:5}); await p.mouse.move(cb.x+cb.width-180,cb.y+60,{steps:5}); await p.mouse.up(); await p.waitForTimeout(250);
 ok(await c2.locator('.rd-strip').isVisible(),'card: swipe left asks'); ok(/licences/.test(p.url()),'swipe did not open the card');
 await c2.locator('.rd-no').click();
 // removed list got entries
 ok(/Removed organi[sz]ations/.test(await p.locator('#removedcard summary').innerText()),'removed list exists');
 ok(errs.length===0,'no page errors '+JSON.stringify(errs));
 console.log(res.join('\n')); await b.close();
})();
