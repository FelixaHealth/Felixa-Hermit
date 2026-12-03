// Stands in for the platform's window.claude in the checks: answers the built-in reader's calls with made-up JSON (no real model, no real chat).
window.__calls=[];
window.claude={use:async(name)=>name==='sample'?(async(prompt,opts)=>{
  opts=opts||{}; window.__calls.push({images:opts.images?(opts.images.length||1):0,len:String(prompt).length});
  await new Promise(r=>setTimeout(r,window.__delay||700));
  if(String(prompt).indexOf('\nTEXT:\n')>=0){ const src=String(prompt).split('\nTEXT:\n')[1].split('\n').map(s=>s.trim()).filter(s=>s.length>8); window.__shape=(window.__shape||0)+1; return {text:JSON.stringify({messages:src.map((t,i)=>({who:'Speaker '+(i%2+1),time:i===0?'5 March 2024 2:07 PM':'',text:t})).concat([{who:'Speaker 1',time:'',text:'This sentence was invented by the model and is nowhere in the file'}])}),truncated:false}; }
  if(String(prompt).indexOf('PART 1. SIGNS OF ESCALATION')>=0){ window.__stage=(window.__stage||0)+1; const body=String(prompt).split('CONVERSATION START\n')[1].split('\nCONVERSATION END')[0]; const rg=String(prompt).match(/Read the messages from \[(\d+)\] to \[(\d+)\]/); const lo=+rg[1], hi=+rg[2];
    const r=[]; body.split('\n').forEach(l=>{ const m=l.match(/^\[(\d+)\] (P\d+): (.*)$/); if(!m) return; const n=+m[1]; if(n<lo||n>hi) return; const who=m[2], other=who==='P1'?'P2':'P1', tx=m[3]; const e=[],d=[],t=[];
      if(/idiot|stupid|useless|pathetic|shut up|go away/i.test(tx)){ e.push({c:'ESC-02',i:2,to:other,s:'endorsed'}); t.push({c:'TX-A01',s:'endorsed'}); }
      else if(/whatever|never|always|hate/i.test(tx)) e.push({c:'ESC-01',i:1,to:other,s:'endorsed'});
      if(/sorry|understand|calm down|please stop|break/i.test(tx)){ e.push({c:'ESC-14',i:0,to:other,s:'endorsed'}); d.push({c:/understand/.test(tx)?'R2':'R3',to:other,s:'endorsed'}); }
      r.push({n,e,d,t}); });
    await new Promise(r=>setTimeout(r,window.__delay||700)); return {text:JSON.stringify({seen:hi,r}),truncated:false}; }
  if(opts.images){ return {text:'Here you go: '+JSON.stringify({messages:[{side:'left',who:'Mia',text:'Are we still on for tomorrow?',time:'18:02',date:'5 March 2024'},{side:'right',who:null,text:'Yes, 4pm.',time:'18:03',date:'5 March 2024'},{side:'left',who:'Mia',text:'Great. Can you cover my shift?',time:'18:05'},{side:'right',who:null,text:"Sorry, I can't.",time:'18:06'},{side:'left',who:'Mia',text:'After everything I did for you.',time:'18:08'}]}),truncated:false}; }
  const lib=JSON.parse(document.getElementById('plib-src').textContent), L=lib.find(x=>x.key==='pressure_loop');
  const ns=[...String(prompt).split('CHAT:\n')[1].matchAll(/^(\d+) \|/gm)].map(m=>+m[1]); const a=ns[Math.min(9,ns.length-1)];
  const out={patterns:[{key:'pressure_loop',tier:'pre_toxic',confidence:'likely',strength:3,steps:L.steps.slice(0,3).map((s,i)=>({key:s.key,n:ns[Math.min(9+i,ns.length-1)]}))},{key:'not_a_real_pattern',steps:[{key:'x',n:1},{key:'y',n:2}]},{key:'pressure_loop',steps:[{key:'ask',n:99999},{key:'decline',n:88888}]}],
   flags:[{name:'Person-focused criticism',shows:'Attacks character instead of an act',family:'C',actor:'P A',target:'P B',risk:3,confidence:'likely',messages:[ns[Math.min(20,ns.length-1)],ns[Math.min(21,ns.length-1)]],question:'Is this how they want to talk?'},{name:'Made up, bad numbers',messages:[99999]}],
   big_picture:{headline:'One side keeps asking after a no',paragraph:'Between a few messages one side asks again after a clear no. This describes the messages only.',dynamics:['Asks repeat after a no'],other_explanations:['They may be busy'],what_to_check:['Did the asks stop after a no?']}};
  return {text:'```json\n'+JSON.stringify(out)+'\n```',truncated:false};
}):null};
