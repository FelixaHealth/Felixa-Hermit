/* Hermit stage model in the page: the engine's own rules for FEM (the loud track S0 to S4 and the marks T, I, E, B, G), TEM (S2 to S4 from toxic wording) and DEM (calming behaviour, fall, held, level D0 to D4), written in JavaScript so the app can show the stage charts without the Python engine.
   The same rules as engine/server/ptb_app/felixa_fem/{checker,loud,dem}.py and felixa_safety/tem.py. A reader (Claude) only PROPOSES codes; these fixed rules decide every stage, mark and level. Every number is an untested guess, as in the engine. Not ported: the quiet track (Q), High Risk, repeats of identical words across exchanges, replies/threads, game settings. */
(function(root){
  'use strict';
  var COOL_DOWN=3, FREQ_MIN=3, FREQ_RISE=2, MUTUAL_MIN=2, CAMP_WRITERS=3, W=6, EXCHANGE_GAP_S=4*3600;
  var ESC={'ESC-01':{k:'harm',f:1},'ESC-02':{k:'harm',f:2},'ESC-03':{k:'harm',f:1},'ESC-04':{k:'harm',f:2},'ESC-05':{k:'harm',f:2},'ESC-06':{k:'harm',f:3},'ESC-07':{k:'harm',f:2},'ESC-10':{k:'harm',f:1},'ESC-14':{k:'repair',f:0}};
  var ESC_ORDER=['ESC-01','ESC-02','ESC-03','ESC-04','ESC-05','ESC-06','ESC-07','ESC-10','ESC-14','BND'];
  var C2S={'ESC-01':5,'ESC-02':3,'ESC-03':5,'ESC-04':6,'ESC-05':5,'ESC-06':6,'ESC-07':6};
  var GRP={1:'growth',2:'growth',3:'act',4:'growth',5:'act',6:'act',7:'two-way',8:'two-way'};
  var STAGES={0:'S0 Constructive / neutral',1:'S1 Emerging tension',2:'S2 Hostile incident',3:'S3 Escalating conflict',4:'S4 Polarization / breakdown'};
  var MARK_ORDER=['T','I','E','B','Q','G','HR'];
  function has(o,k){ return Object.prototype.hasOwnProperty.call(o,k); }
  function norm(t){ return String(t==null?'':t).toLowerCase().split(/\s+/).filter(Boolean).join(' '); }
  function uniq(a){ var s={},o=[]; a.forEach(function(x){ var k=typeof x+String(x); if(!s[k]){ s[k]=1; o.push(x); } }); return o; }
  function cleanCodes(codes){ var s={}; (codes||[]).forEach(function(c){ if(has(ESC,c)||c==='BND') s[c]=1; }); return ESC_ORDER.filter(function(c){ return s[c]; }); }
  function pkey(a,b){ return a<b?a+'\u0001'+b:b+'\u0001'+a; }

  /* ---- exchanges: messages that belong together; 4 hours of silence ends one; with no time a message joins the one before it ---- */
  function groupExchanges(msgs){
    var groups=[], cur=null;
    msgs.forEach(function(m,i){
      if(i===0||!cur){ cur=[m.n]; groups.push(cur); return; }
      var p=msgs[i-1];
      if(m.t==null||p.t==null||m.t-p.t<=EXCHANGE_GAP_S) cur.push(m.n); else { cur=[m.n]; groups.push(cur); }
    });
    return groups.map(function(ns,i){ return {exchange_id:i+1,ns:ns}; });
  }

  /* ---- the checker: candidates in, events out (same rules as felixa_fem/checker.py, without reply links and threads) ---- */
  function makeEvents(msgs,exchanges,cands){
    var byN={},pos={},exOf={}; msgs.forEach(function(m,i){ byN[m.n]=m; pos[m.n]=i; });
    exchanges.forEach(function(e){ e.ns.forEach(function(n){ exOf[n]=e; }); });
    var merged={}, order=[];
    (cands||[]).forEach(function(c){
      var m=byN[c.n]; if(!m) return; var codes=cleanCodes(c.codes); if(!codes.length) return;
      var e=has(merged,c.n)?merged[c.n]:null; if(!e){ e=merged[c.n]={codes:[],strength:0,stance:[],harmStance:[],target:null}; order.push(c.n); }
      e.codes=cleanCodes(e.codes.concat(codes)); e.strength=Math.max(e.strength,Math.max(0,Math.min(3,c.strength|0)));
      var st=c.stance||'unknown'; e.stance.push(st);
      if(codes.some(function(x){ return has(ESC,x)&&ESC[x].k==='harm'; })) e.harmStance.push(st);
      if(c.target&&!e.target) e.target=c.target;
    });
    order.sort(function(a,b){ return pos[a]-pos[b]; });
    var out=[], seen={};
    order.forEach(function(n){
      var m=byN[n], c=merged[n], ex=exOf[n], codes=c.codes;
      var harmCode=codes.some(function(x){ return has(ESC,x)&&ESC[x].k==='harm'; }), harm=harmCode;
      var kind=harm?'harm':(codes.indexOf('ESC-14')>=0?'repair':'boundary');
      var ord=(harm&&c.harmStance.length)?c.harmStance:c.stance, stances={}; ord.forEach(function(s){ stances[s]=1; });
      var onlyEU=Object.keys(stances).every(function(s){ return s==='endorsed'||s==='unknown'; });
      var stance=(stances.endorsed&&onlyEU)?'endorsed':(function(){ for(var i=0;i<ord.length;i++){ if(ord[i]!=='unknown') return ord[i]; } return 'unknown'; })();
      var target=c.target, basis=target?'named':null;
      if(!target&&ex){ for(var i=ex.ns.length-1;i>=0;i--){ var pn=ex.ns[i]; if(pos[pn]<pos[n]&&byN[pn].who!==m.who){ target=byN[pn].who; basis='previous_speaker'; break; } } }
      if(target===m.who){ target=null; basis=null; }
      var key=m.who+'\u0002'+norm(m.text), repeated=harm&&has(seen,key); if(!has(seen,key)) seen[key]=n;
      var signs=[]; if(kind==='harm'){ var ss={}; codes.forEach(function(x){ if(has(C2S,x)) ss[C2S[x]]=1; }); signs=Object.keys(ss).map(Number).sort(function(a,b){ return String(a)<String(b)?-1:1; }); } else if(kind==='repair') signs=['repair'];
      var evidence,strength;
      if(!harm){ evidence='supported'; strength=0; }
      else if(stance!=='endorsed'){ evidence='uncertain'; strength=null; }
      else if(repeated){ evidence='insufficient'; strength=null; }
      else if(target==null){ evidence='insufficient'; strength=null; }
      else { var fl=0; codes.forEach(function(x){ if(has(ESC,x)&&ESC[x].k==='harm') fl=Math.max(fl,ESC[x].f); }); evidence='supported'; strength=Math.min(3,Math.max(c.strength,fl)); }
      var counts=evidence==='supported'&&(kind==='repair'||(kind==='harm'&&target!=null));
      var tags=[]; if(codes.indexOf('ESC-02')>=0&&harm) tags.push('insult'); if(codes.indexOf('ESC-05')>=0) tags.push('humiliation'); if(codes.indexOf('ESC-06')>=0) tags.push('threat');
      out.push({n:n,message_id:null,exchange_id:ex?ex.exchange_id:null,speaker:m.who,target:target,target_basis:basis,codes:codes,signs:signs,kind:kind,strength:strength,stance:stance,evidence:evidence,tags:tags,counts:counts,repeat_of:repeated?seen[key]:null,t:m.t==null?null:m.t});
    });
    return out;
  }

  /* ---- the loud track of one exchange (felixa_fem/loud.py) ---- */
  function stageOf(evs,items){
    if(!evs.length) return 0; var st=1;
    if(evs.some(function(e){ return e.strength>=2&&e.signs.some(function(s){ return s===3||s===5||s===6; }); })) st=2;
    if(st<2) return st;
    if(evs.filter(function(e){ return e.strength>=2; }).length<2) return st;
    var sp={}; evs.forEach(function(e){ if(e.strength>=2) sp[e.speaker]=1; }); if(Object.keys(sp).length<2) return st;
    var groups={}, writers={}; items.forEach(function(it){ groups[it.group]=1; var k=String(it.key); writers[k]=writers[k]||{}; Object.keys(it.writers).forEach(function(w){ writers[k][w]=1; }); });
    var wide=Object.keys(writers).some(function(k){ return Object.keys(writers[k]).length>=2; });
    if(Object.keys(groups).length<2||!(groups['two-way']||wide)) return st;
    st=3;
    var byTarget={}; evs.forEach(function(e){ byTarget[e.target]=byTarget[e.target]||{}; byTarget[e.target][e.speaker]=1; });
    var camps=Object.keys(byTarget).some(function(t){ return Object.keys(byTarget[t]).length>=CAMP_WRITERS; })&&evs.some(function(e){ return e.codes.indexOf('ESC-10')>=0; });
    var threats={}; evs.forEach(function(e){ if(e.codes.indexOf('ESC-06')>=0||e.tags.indexOf('threat')>=0) threats[e.speaker+'\u0001'+e.target]=1; });
    var both=Object.keys(threats).some(function(k){ var p=k.split('\u0001'); return threats[p[1]+'\u0001'+p[0]]; });
    var p7={},p8={},hit=false; items.forEach(function(it){ if(it.key===7) p7[it.pair]=1; if(it.key===8) p8[it.pair]=1; }); Object.keys(p7).forEach(function(k){ if(p8[k]) hit=true; });
    if(camps||both||hit) st=4;
    return st;
  }
  function runExchange(ns,events,pos){
    var nset={}, ev={}; ns.forEach(function(n){ nset[n]=1; }); events.forEach(function(e){ if(nset[e.n]) ev[e.n]=e; });
    var items=[], marks=[], lastS={}, attackers={}, pairMax={}, mutualDone={}, harmCount={}, bnds=[], harmFlags=[], coolDowns=[], activeEv=[], series=[];
    var cur=0, peak=0, reset=-1, repaired=false, clean=0, fasterDone=false, entered={};
    function add(key,k,n,writers,strength,pair){ var w={}; writers.forEach(function(x){ w[x]=1; }); items.push({key:key,group:key==='faster'?'growth':(GRP[key]||'growth'),pos:k,n:n,writers:w,strength:strength,pair:pair||null}); }
    ns.forEach(function(n,k){
      var e=ev[n]||null, added=false, signMsg=false;
      if(e&&e.kind==='repair'&&e.counts){ repaired=true; clean=0; marks.push({n:n,mark:'G',track:'loud'}); }
      else if(e&&e.kind==='harm'&&e.counts){
        signMsg=added=true; var x=e.speaker, y=e.target, s=e.strength; activeEv.push([k,e]);
        e.signs.forEach(function(sg){ add(sg,k,n,[x],s); });
        var pk=x+'\u0001'+y, prev=has(lastS,pk)?lastS[pk]:null;
        if(prev!==null&&s>prev[0]) add(1,k,n,[x],s);
        if(prev===null||s>prev[0]) lastS[pk]=[s,n];
        var att=attackers[y]=attackers[y]||{}, fresh=!has(att,x); if(fresh) att[x]=n;
        if(fresh&&Object.keys(att).length>=2) add(4,k,n,Object.keys(att),s);
        pairMax[pk]=Math.max(pairMax[pk]||0,s); var pr=pkey(x,y), rk=y+'\u0001'+x;
        if(has(pairMax,rk)&&!mutualDone[pr]&&Math.max(pairMax[pk],pairMax[rk])>=MUTUAL_MIN){ mutualDone[pr]=1; add(7,k,n,[x,y],s,pr); }
        var asked=bnds.filter(function(b){ return b[1]===y&&b[2]===x; });
        if(asked.length&&asked.some(function(b){ return b[3]>0; })) add(8,k,n,[x],s,pr);
        harmCount[pk]=(harmCount[pk]||0)+1;
      }
      if(e&&e.codes.indexOf('BND')>=0&&e.target) bnds.push([n,e.speaker,e.target,harmCount[e.target+'\u0001'+e.speaker]||0]);
      harmFlags.push(signMsg?1:0);
      if(!fasterDone&&k+1>=2*W){
        var cnt=0,before=0,i; for(i=k+1-W;i<=k;i++) cnt+=harmFlags[i]; for(i=k+1-2*W;i<k+1-W;i++) before+=harmFlags[i];
        if(cnt>=FREQ_MIN&&cnt-before>=FREQ_RISE){ fasterDone=true; add('faster',k,n,[],0); }
      }
      if(added||items.length){
        var actItems=items.filter(function(it){ return it.pos>reset; }), actEv=activeEv.filter(function(p){ return p[0]>reset; }).map(function(p){ return p[1]; });
        cur=Math.max(cur,stageOf(actEv,actItems));
      }
      var isRepair=e&&e.kind==='repair'&&e.counts;
      if(!signMsg&&!isRepair&&repaired){ clean++; if(clean>=COOL_DOWN&&cur>0){ coolDowns.push({n:n,from:cur,to:cur-1}); cur-=1; reset=k; clean=0; } }
      else if(signMsg){ clean=0; repaired=false; }
      peak=Math.max(peak,cur);
      [[1,'T'],[2,'I'],[3,'E'],[4,'B']].forEach(function(p){ if(cur>=p[0]&&!entered[p[0]]){ entered[p[0]]=1; marks.push({n:n,mark:p[1],track:'loud',stage:p[0]}); } });
      series.push({n:n,stage:cur});
    });
    return {stage:cur,peak:peak,stage_by_message:series,marks:marks,cool_downs:coolDowns};
  }
  function fem(msgs,cands,opts){
    opts=opts||{}; var exchanges=groupExchanges(msgs), events=makeEvents(msgs,exchanges,cands), pos={}; msgs.forEach(function(m,i){ pos[m.n]=i; });
    var results=[], allMarks=[];
    exchanges.forEach(function(ex){
      var lo=runExchange(ex.ns,events,pos), marks=lo.marks.slice().sort(function(a,b){ return (pos[a.n]-pos[b.n])||(MARK_ORDER.indexOf(a.mark)-MARK_ORDER.indexOf(b.mark)); });
      results.push({exchange_id:ex.exchange_id,ns:ex.ns,loud:{stage:lo.stage,stage_name:STAGES[lo.stage],peak:lo.peak,peak_name:STAGES[lo.peak],by_message:lo.stage_by_message,cool_downs:lo.cool_downs},quiet:[],marks:marks});
      marks.forEach(function(m){ var c={}; for(var k in m) c[k]=m[k]; c.exchange_id=ex.exchange_id; allMarks.push(c); });
    });
    return {engine:'felixa_fem',version:'in-page',status:'read',reason:null,mode:'full',exchanges:exchanges,events:events,exchange_results:results,marks:allMarks,
      notes:['Read in this app: Claude proposed the signs, fixed rules decided every stage. The quiet track and High Risk are not read here.'],profile:{name:'general',label:'General'}};
  }

  /* ---- TEM (felixa_safety/tem.py): stages from toxic wording; S2 hostile incident, S3 toxic, S4 very toxic ---- */
  var T_WINDOW=10, T_SUSTAIN=20, T_QUIET=20, T_STOP_WINDOW=30, HR=5;
  var T_NAMES={0:'Neutral or tense (FEM)',2:'S2 Hostile incident (FEM)',3:'S3 Toxic',4:'S4 Very toxic',5:'HR High Risk'};
  var TOXIC_LEVEL={'TX-A03':2,'TX-A05':2,'TX-A07':2,'TX-B05':2,'TX-C05':2,'TX-A01':3,'TX-A02':3,'TX-A06':3,'TX-A08':3,'TX-B01':3,'TX-B02':3,'TX-B03':3,'TX-B06':3,'TX-A04':4,'TX-C01':4,'TX-C02':4,'TX-C03':4,'TX-C04':4,'TX-C06':4,'TX-B04':HR};
  function bisectLeft(a,x){ var lo=0,hi=a.length; while(lo<hi){ var m=(lo+hi)>>1; if(a[m]<x) lo=m+1; else hi=m; } return lo; }
  function bisectRight(a,x){ var lo=0,hi=a.length; while(lo<hi){ var m=(lo+hi)>>1; if(x<a[m]) hi=m; else lo=m+1; } return lo; }
  function temTarget(p,order,who){ var seen={}; order.slice(Math.max(0,p-T_WINDOW+1),p+1).forEach(function(n){ if(who[n]!=null) seen[who[n]]=1; }); var ks=Object.keys(seen); if(ks.length!==2) return null; var me=who[order[p]]; var others=ks.filter(function(k){ return k!==me; }); return (seen[me]&&others.length===1)?others[0]:null; }
  function tem(matches,speakers,stops,count){
    var who={}; Object.keys(speakers).forEach(function(k){ who[+k]=speakers[k]; });
    var items=[]; (matches||[]).forEach(function(m){ var ns=(m.messages||[]).filter(function(n){ return typeof n==='number'; }); if(!ns.length) return; var base=has(TOXIC_LEVEL,m.id)?TOXIC_LEVEL[m.id]:3; items.push({n:Math.max.apply(null,ns),base:base,coercion:false,name:m.name||'',id:m.id,counted:true,game_banter:false,kind:'toxic'}); });
    var best={}; items.forEach(function(it){ if(!has(best,it.n)||it.base>best[it.n].base) best[it.n]=it; });
    items=items.filter(function(it){ return best[it.n]===it; });
    var shown=items.slice(); items=items.filter(function(it){ return it.counted; });
    var last=Math.max.apply(null,items.map(function(i){ return i.n; }).concat([count||0,0]));
    var order=Object.keys(who).map(Number).sort(function(a,b){ return a-b; }), pos={}; order.forEach(function(n,i){ pos[n]=i; });
    var stopBy=uniq((stops||[]).filter(function(n){ return typeof n==='number'; })).sort(function(a,b){ return a-b; }).filter(function(n){ return has(pos,n); }).map(function(n){ return [n,who[n]]; });
    var tgt={}; items.forEach(function(it){ if(has(pos,it.n)) tgt[it.n]=temTarget(pos[it.n],order,who); });
    var bucket={}, toxic3={};
    items.forEach(function(it){ var t=tgt[it.n]; if(t!=null){ var k=who[it.n]+'\u0001'+t+'\u0001'+it.base; (bucket[k]=bucket[k]||[]).push(pos[it.n]); } });
    Object.keys(bucket).forEach(function(k){ bucket[k].sort(function(a,b){ return a-b; }); });
    items.forEach(function(it){ var t=tgt[it.n]; if(t!=null&&it.base===3&&!it.coercion){ var k=who[it.n]+'\u0001'+t; (toxic3[k]=toxic3[k]||[]).push(pos[it.n]); } });
    Object.keys(toxic3).forEach(function(k){ toxic3[k].sort(function(a,b){ return a-b; }); });
    items.forEach(function(it){ it.repeated=it.after_stop=false; var t=tgt[it.n]; if(t==null) return; var i=pos[it.n];
      it.after_stop=stopBy.some(function(s){ return s[1]===t&&0<i-pos[s[0]]&&i-pos[s[0]]<=T_STOP_WINDOW; });
      var ps=bucket[who[it.n]+'\u0001'+t+'\u0001'+it.base], k=bisectLeft(ps,i); it.repeated=k>0&&i-ps[k-1]<T_WINDOW; });
    items.forEach(function(it){ var st=it.base; if(st===2&&(it.repeated||it.after_stop)) st=3;
      if(st===3&&!it.coercion&&has(tgt,it.n)&&tgt[it.n]!=null){ var ps=toxic3[who[it.n]+'\u0001'+tgt[it.n]]||[], i=pos[it.n]; if(bisectRight(ps,i)-bisectLeft(ps,i-T_SUSTAIN+1)>=3) st=4; }
      it.stage=st; });
    items.sort(function(a,b){ return (a.n-b.n)||(a.stage-b.stage); });
    var byN={}; items.forEach(function(it){ (byN[it.n]=byN[it.n]||[]).push(it); });
    var timeline=[], cur=0, ref=0, lastHit=0, peak={stage:0,n:null}, firstHr=null, lastHr=null;
    for(var n=1;n<=last;n++){
      var here=byN[n]||[];
      if(here.some(function(it){ return it.stage===HR; })){ firstHr=firstHr||n; lastHr=n; }
      var top=0; here.forEach(function(it){ if(it.stage!==HR&&it.stage>top) top=it.stage; });
      if(top){ lastHit=n; if(top>=cur){ cur=top; ref=n; } }
      else if(cur){ if(n-lastHit>=T_QUIET) cur=0; else if(n-ref>=T_WINDOW){ cur=(cur-1>=2?cur-1:0); ref=n; } }
      if(cur>peak.stage) peak={stage:cur,n:n};
      timeline.push({n:n,stage:cur,hr:firstHr!==null});
    }
    var climbs=[], seen=0, hrDone=false;
    timeline.forEach(function(t){ if(t.stage>seen){ climbs.push({n:t.n,stage:t.stage,hr:false,name:T_NAMES[t.stage]}); seen=t.stage; } if(t.hr&&!hrDone){ climbs.push({n:t.n,stage:null,hr:true,name:T_NAMES[HR]}); hrDone=true; } });
    var marks=shown.slice().sort(function(a,b){ return (a.n-b.n)||(a.base-b.base); }).map(function(i){ return {n:i.n,stage:(!i.counted||i.stage===HR)?null:i.stage,hr:i.counted&&i.stage===HR,name:i.name,id:i.id,repeated:!!i.repeated,after_stop:!!i.after_stop,game_banter:false,counted:i.counted,phrase_only:false}; });
    var by={2:0,3:0,4:0}, hr=0, hi=0; items.forEach(function(i){ if(i.stage===HR) hr++; else { if(has(by,i.stage)) by[i.stage]++; if(i.stage>hi) hi=i.stage; } });
    return {version:'in-page',names:{'0':T_NAMES[0],'2':T_NAMES[2],'3':T_NAMES[3],'4':T_NAMES[4],'5':T_NAMES[5]},timeline:timeline,matches:marks,peak:{stage:peak.stage,n:peak.n,name:T_NAMES[peak.stage]},first_hr:firstHr,last_hr:lastHr,climb:climbs,
      summary_line:climbs.length?climbs.map(function(c){ return c.name+' at message '+c.n; }).join(', '):'No TEM stage reached',summary:{game_setting:null,matches:items.length,by_stage:{'2':by[2],'3':by[3],'4':by[4]},hr:hr,highest:hi},
      limits:['Read in this app from toxic wording that Claude named, with the engine\'s own rules for the stage. Unvalidated: a miss is expected, and a stage is something for a person to check, never a conclusion about anyone.','High Risk is not read in this app. Finding nothing does not mean a chat is safe.']};
  }

  /* ---- DEM (felixa_fem/dem.py) ---- */
  var CREDIT=3, HOLD=10, ANSWER=3;
  var LEVEL_NAME={0:'D0 None',1:'D1 Attempt',2:'D2 Easing',3:'D3 Calmed',4:'D4 Resolved'};
  var RUNG_WORD={R1:'listening',R2:'empathy',R3:'a repair',R4:'a proposal',R5:'a change of behaviour'};
  function line(stages){
    if(!stages.length) return {read:false};
    var peak=-1; stages.forEach(function(p){ if(p[1]>peak) peak=p[1]; });
    var peakN=null; for(var i=0;i<stages.length;i++){ if(stages[i][1]===peak){ peakN=stages[i][0]; break; } }
    var after=stages.filter(function(p){ return p[0]>peakN; }), low=peak, lowN=peakN;
    if(after.length){ low=Math.min.apply(null,after.map(function(p){ return p[1]; })); for(var j=0;j<after.length;j++){ if(after[j][1]===low){ lowN=after[j][0]; break; } } }
    var firstFall=null; for(var q=0;q<after.length;q++){ if(after[q][1]<peak){ firstFall=after[q][0]; break; } }
    var rest=stages.filter(function(p){ return p[0]>lowN; }), rise=null, r10=rest.slice(0,HOLD); for(var z=0;z<r10.length;z++){ if(r10[z][1]>low){ rise=r10[z][0]; break; } }
    return {read:true,peak:peak,peak_n:peakN,lowest:low,lowest_n:lowN,fall:peak-low,first_fall_n:firstFall,held:(rise===null&&rest.length<HOLD)?null:(rise===null),relapse_at:peak>low?rise:null};
  }
  function speed(l,firstB){ if(!l.read||l.first_fall_n==null) return null; var gap=l.first_fall_n-((firstB!=null&&firstB<=l.first_fall_n)?firstB:l.peak_n); return {messages_to_fall:gap,peak_to_lowest:l.lowest_n-l.peak_n,band:gap<=2?'quick':gap<=6?'steady':'slow'}; }
  function hits(ns,rungs,g,harm){
    var inside={}; ns.forEach(function(n){ inside[n]=1; }); var out={};
    (rungs||[]).forEach(function(r){ var n=+r.n; if(inside[n]&&!has(harm,n)){ var k=n+'|'+r.rung; if(!has(out,k)) out[k]={n:n,rung:r.rung,to:r.to||null,source:'ai'}; } });
    g.forEach(function(n){ if(inside[n]&&!has(harm,n)){ var k=n+'|R3'; if(!has(out,k)) out[k]={n:n,rung:'R3',to:null,source:'fem'}; } });
    return Object.keys(out).map(function(k){ return out[k]; }).sort(function(a,b){ return (a.n-b.n)||(a.rung<b.rung?-1:a.rung>b.rung?1:0); });
  }
  function reply(h,ns,who,harm,inConflict){
    var n=h.n, w=has(who,n)?who[n]:null, later=ns.filter(function(m){ return m>n; });
    if(w==null) return ['unanswered',null];
    if(!inConflict[w]){ var nxt=later.slice(0,2), v=!nxt.length?'unanswered':(nxt.some(function(m){ return has(harm,m); })?'rejected':'accepted'), a=null; for(var i=0;i<nxt.length;i++){ if(who[nxt[i]]!=null&&who[nxt[i]]!==w){ a=nxt[i]; break; } } return [v,a]; }
    var t=h.to||null; if(!t){ var before=ns.filter(function(m){ return m<n; }); for(var k=before.length-1;k>=0;k--){ if(who[before[k]]!=null&&who[before[k]]!==w){ t=who[before[k]]; break; } } }
    var lat=later.slice(0,ANSWER); for(var j=0;j<lat.length;j++){ if(who[lat[j]]===t) return [has(harm,lat[j])?'rejected':'accepted',lat[j]]; }
    return ['unanswered',null];
  }
  function outcomeOf(level,c,ok,tried,lastStage){
    if(!c.read||c.peak<=1) return 'none'; if(c.fall&&!ok.length) return 'fell_unexplained'; if(level===4) return 'resolved'; if(level===3) return 'calmed';
    if(level===2) return c.held===false?'relapsed':'eased'; if(tried) return 'attempt_no_fall'; return (lastStage||0)>=2?'ended_not_calmed':'none';
  }
  function words(outcome,c,ok){
    if(!c.read) return 'This exchange could not be read.';
    var base='Peak S'+c.peak+' at message '+c.peak_n, after=ok.length?' after '+RUNG_WORD[ok[0].rung]+' at message '+ok[0].n:'', low=c.fall?', S'+c.lowest+' at message '+c.lowest_n+after:'';
    var held=c.fall?(c.held===true?', held':c.held===false?', rose again at message '+c.relapse_at:', the chat ended too soon to tell if it held'):'';
    var tails={none:'. No calming behaviour changed the stage.',attempt_no_fall:'. A calming behaviour came, the stage did not fall.',ended_not_calmed:'. The exchange ended without calming.',fell_unexplained:'. The stage fell with no calming behaviour before it: not counted as calm.'};
    return base+low+held+(has(tails,outcome)?tails[outcome]:'.');
  }
  function dem(femRes,temRes,rungs,who){
    var out=[], marks=[], events=femRes.events.filter(function(e){ return e.kind==='harm'; });
    var gAll=femRes.marks.filter(function(m){ return m.mark==='G'; }).map(function(m){ return [m.exchange_id,m.n]; });
    var temBy={}; ((temRes&&temRes.timeline)||[]).forEach(function(r){ temBy[r.n]=r; });
    var haveWho=Object.keys(who).length>0;
    femRes.exchange_results.forEach(function(ex){
      var ns=ex.ns, eid=ex.exchange_id, harm={}; events.forEach(function(e){ if(e.exchange_id===eid) harm[e.n]=e; });
      var c=line(ex.loud.by_message.map(function(b){ return [b.n,b.stage]; }));
      var hr=ns.filter(function(n){ return temBy[n]&&temBy[n].hr; }), wording;
      if(!Object.keys(temBy).length) wording={read:false}; else if(hr.length) wording={read:true,high_risk:true,last_held_at:Math.max.apply(null,hr)}; else wording=line(ns.filter(function(n){ return has(temBy,n); }).map(function(n){ return [n,temBy[n].stage]; }));
      var gs=gAll.filter(function(p){ return p[0]===eid; }).map(function(p){ return p[1]; }), hs=hits(ns,rungs,gs,harm);
      var inConflict={}; Object.keys(harm).forEach(function(k){ var e=harm[k]; if(e.speaker!=null) inConflict[e.speaker]=1; if(e.target!=null) inConflict[e.target]=1; });
      var repairs=hs.filter(function(h){ return h.rung==='R2'||h.rung==='R3'||h.rung==='R4'; }), counts={tried:repairs.length,accepted:0,rejected:0,unanswered:0}, judged=[];
      var only={}; hs.forEach(function(h){ only[h.n]=only[h.n]||{}; only[h.n][h.rung]=1; }); var onlyR3={}; Object.keys(only).forEach(function(n){ var ks=Object.keys(only[n]); if(ks.length===1&&ks[0]==='R3') onlyR3[n]=1; });
      var consumed={}, kept=[];
      repairs.forEach(function(h){ if(consumed[h.n]) return; var r=haveWho?reply(h,ns,who,harm,inConflict):[null,null], v=r[0], a=r[1]; var j={}; for(var k in h) j[k]=h[k]; j.answer=v; judged.push(j); kept.push(h); if(v) counts[v]++; if(v==='accepted'&&a!=null&&onlyR3[a]) consumed[a]=1; });
      counts.tried=kept.length;
      var ok=[];
      if(c.read){ if(haveWho) ok=judged.filter(function(j){ return j.answer==='accepted'&&j.n>=c.peak_n; }); else ok=judged.filter(function(j){ return c.first_fall_n!=null&&j.n>=c.peak_n&&0<c.first_fall_n-j.n&&c.first_fall_n-j.n<=CREDIT; }); }
      var triedAfter=hs.filter(function(h){ return h.rung!=='R5'&&c.read&&h.n>=c.peak_n; }), r5All=hs.filter(function(h){ return h.rung==='R5'&&c.read&&h.n>c.peak_n; });
      var fall=Math.max(c.fall||0,(wording.high_risk||!wording.read)?0:wording.fall), low=c.read?c.lowest:0, peak=c.read?c.peak:0, level;
      if(!c.read||peak<=1||!hs.length) level=0; else if(!triedAfter.length) level=0; else if(!ok.length||fall===0) level=1; else if((fall>=2||low<=1)&&c.held!==false) level=3; else level=2;
      var repairers={}; ok.forEach(function(j){ repairers[who[j.n]]=1; });
      var r5After=r5All.filter(function(h){ return !haveWho||!repairers[who[h.n]]; });
      if(level===3&&rungs!=null&&r5After.length) level=4;
      var firstB=triedAfter.length?Math.min.apply(null,triedAfter.map(function(h){ return h.n; })):null;
      var order=hs.map(function(h){ return h.rung; }), lowR=hs.filter(function(h){ return h.rung==='R1'||h.rung==='R2'||h.rung==='R3'; }).map(function(h){ return h.n; }), r4=hs.filter(function(h){ return h.rung==='R4'; }).map(function(h){ return h.n; });
      var driver=(wording.read&&!wording.high_risk&&wording.fall>(c.fall||0))?'wording':(fall?'conflict':null);
      var hi=null; hs.forEach(function(h){ if(hi===null||h.rung>hi) hi=h.rung; });
      var bm=ex.loud.by_message, lastStage=bm.length?bm[bm.length-1].stage:null;
      var d={exchange_id:eid,level:level,level_name:LEVEL_NAME[level],driver:driver,conflict:Object.assign({},c,{speed:speed(c,firstB)}),wording:Object.assign({},wording,{speed:speed(wording,firstB)}),
        behaviours:haveWho?judged:repairs.map(function(h){ var j={}; for(var k in h) j[k]=h[k]; j.answer=null; return j; }),rungs:order,highest_rung:hi,repairs:counts,first_attempt_accepted:(judged.length&&haveWho)?judged[0].answer==='accepted':null,
        resolved:rungs!=null?(level===4?'yes':'no'):'not_read',fell_without_visible_behaviour:!!(c.fall&&!ok.length),relapse_at:c.relapse_at==null?null:c.relapse_at,held:c.held==null?null:c.held,
        outcome:outcomeOf(level,c,ok,!!triedAfter.length,lastStage),internal:{solution_before_listening:!!(r4.length&&(!lowR.length||Math.min.apply(null,r4)<Math.min.apply(null,lowR)))}};
      d.words=words(d.outcome,c,ok); out.push(d);
      hs.forEach(function(h){ if(h.rung==='R3') marks.push({n:h.n,mark:'G',exchange_id:eid}); else if(h.rung==='R2') marks.push({n:h.n,mark:'E',exchange_id:eid,kind:'empathy'}); });
      if(level>=2&&c.first_fall_n!=null) marks.push({n:c.first_fall_n,mark:'D',exchange_id:eid});
      if(level===4) marks.push({n:Math.min.apply(null,r5After.map(function(h){ return h.n; })),mark:'R',exchange_id:eid});
    });
    var calmed=out.filter(function(e){ return e.level>=3; }).length, held=out.filter(function(e){ return e.level>=3&&e.held!==false; }).length;
    return {version:'in-page',status:'read',rungs_read:rungs!=null,exchanges:out,marks:marks,summary:{exchanges:out.length,calmed:calmed,held:held,resolved:out.filter(function(e){ return e.level===4; }).length,line:'Calmed '+calmed+' of '+out.length+', held '+held},
      limits:['Every number here is an untested guess. DEM describes how a chat fell and what came before, never why a person acted and never whether anyone is safe.','High Risk is never calmed: it only shows the last message it was held at.','A fall with no calming behaviour before it is said as such and is not counted as calm.']};
  }

  /* ---- all three from what the reader proposed ---- */
  function build(msgs,cands,rungs,toxic){
    var f=fem(msgs,cands), who={}; msgs.forEach(function(m){ who[m.n]=m.who; });
    var stops=uniq((cands||[]).filter(function(c){ return (c.codes||[]).indexOf('BND')>=0; }).map(function(c){ return c.n; }));
    var t=tem((toxic||[]).map(function(x){ return {id:x.id,name:x.name||x.id,messages:[x.n]}; }),who,stops,msgs.length?msgs[msgs.length-1].n:0);
    var d=dem(f,t,rungs||[],who);
    return {fem:f,tem:t,dem:d};
  }
  root.HermitStages={groupExchanges:groupExchanges,makeEvents:makeEvents,fem:fem,tem:tem,dem:dem,build:build,TOXIC_LEVEL:TOXIC_LEVEL,STAGES:STAGES};
  if(typeof module!=='undefined'&&module.exports) module.exports=root.HermitStages;
})(typeof window!=='undefined'?window:(typeof globalThis!=='undefined'?globalThis:this));
