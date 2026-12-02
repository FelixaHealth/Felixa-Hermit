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


  /* ---- the tension layer (felixa_fem/tension.py, actions.py, warmth.py): where T goes when the setting is ON. The reader only proposes tense signals (TS-01 to TS-06); a fixed rule decides T. Not used unless the caller gives proposals. ---- */
  var TS_CODES=['TS-01','TS-02','TS-03','TS-04','TS-05','TS-06'];
  var TS_NAMES={'TS-01':'upset or anxious','TS-02':'irritated','TS-03':'passive-aggressive','TS-04':'derailing or dismissive','TS-05':'self-centred','TS-06':'confused'};
  var TS_KIND={'TS-01':'upset','TS-02':'irritated','TS-03':'sarcasm','TS-04':'dismissive','TS-05':'self_centred','TS-06':'confused'};
  var TA_NAMES={'TA-1':'less effort than usual','TA-3':'more distance','TA-6':'a limit or a no','TA-7':'a late reply','TA-8':'a tense attribute on the sender'};
  var TS_WITHIN=3, TS_MIN=1, TA_BASE_N=5, TA_BASE_MIN=2, TA_HALF=0.5, TA_SHORT=4, TA_LONG_USUAL=6.0, TA_TERSE=2.0, TA_LATE_TIMES=3.0, TA_LATE_MIN=300.0, TA_REPLY_WITHIN=3;
  var TA_WEAK=['TA-1','TA-6','TA-7'], TA_NOT_READ=['TA-2','TA-4','TA-5'], T_ORDER=['T','I','E','B','Q','G','HR'];
  var W_NEG,W_WARM,W_DISTANCE,A_CURT,A_FORMAL,A_FRIENDLY,A_CLOSER;
  W_NEG=new RegExp("(?:\\b(?:don't|dont|do not|didn't|did not|not|never|no longer|can't|cant|cannot|won't)\\b|n't)\\W+(?:\\w+\\W+){0,3}$",'');
  W_WARM=new RegExp("\\b(?:i\\s+)?(?:love|adore)\\s+(?:you|u|being\\s+with\\s+you|us)\\b|\\bmiss(?:ing)?\\s+(?:you|u)\\b|\\bthinking\\s+(?:of|about)\\s+(?:you|u)\\b|\\bcan'?t\\s+stop\\s+thinking\\s+about\\s+(?:you|u)\\b|\\byou(?:'re|\\s+are)\\s+(?:so\\s+|really\\s+|absolutely\\s+)?(?:amazing|perfect|wonderful|incredible|beautiful|gorgeous|the\\s+best|my\\s+everything)\\b|\\bso\\s+happy\\s+(?:with|to\\s+be\\s+with)\\s+you\\b|\\bmy\\s+(?:love|darling|angel|baby|everything)\\b|[\\u{2764}\\u{1F495}\\u{1F60D}\\u{1F970}\\u{1F618}\\u{1F496}\\u{1F49E}]",'iu');
  W_DISTANCE=new RegExp("\\bnot\\s+sure\\s+(?:about|how\\s+i\\s+feel|what\\s+i\\s+want)\\b|\\bneed\\s+(?:some\\s+)?(?:space|time)\\b|\\bjust\\s+friends\\b|\\bslow\\s+down\\b|\\bi\\s+don'?t\\s+know\\s+(?:if|what)\\b.{0,20}\\b(?:us|this|feel|want)\\b",'i');
  A_CURT=new RegExp("^\\W*(?:ok|okay|k|kk|fine|sure|whatever|idc|hm+|mhm|if you say so)\\W*$",'i');
  A_FORMAL=new RegExp("\\bas per my (?:last|previous) (?:message|email|mail)\\b|\\blet'?s keep (?:it|this|things) (?:professional|formal|civil)\\b|\\bkindly note\\b|\\bas (?:previously|already) (?:stated|mentioned)\\b|\\bwith all due respect\\b|\\bfor the record\\b|\\bgoing forward\\b.{0,20}\\bplease\\b|\\bi would appreciate it if\\b",'i');
  A_FRIENDLY=new RegExp("\\b(?:thanks|thank you|thx|great|lovely|glad|happy|perfect|awesome|sounds good|no worries|no problem|sorry)\\b|[:;]-?[)D]|[\\u{1F600}-\\u{1F64F}\\u2764]",'iu');
  A_CLOSER=new RegExp("^\\W*(?:see you|talk\\b|speak\\b|on my way|bye|good ?night|cheers|take care|later\\b|deal\\b|correct\\b|done\\b|noted\\b|got it|will do|yeah\\b|yep\\b|no problem|np\\b|right\\b|exactly\\b|agreed\\b)",'i');
  var LAUGH_WORD=/(?:l+o+l+(?:ol)*|lmao+|rofl|ha(?:ha)+h?|he(?:he)+h?|ahaha+h?|ha ha|xd)(?![a-z])/gi;
  var LAUGH_EMOJI=/[\u{1F602}\u{1F923}\u{1F61C}\u{1F604}\u{1F606}\u{1F609}\u{1F60A}\u{1F60D}❤\u{1F605}\u{1F601}\u{1F603}\u{1F600}\u{1F970}\u{1F618}\u{1F92D}\u{1F648}\u{1F917}\u{1F61D}\u{1F61B}\u{1F92A}]/u;
  var FOND_CORE=/(?:(?:love|adore) (?:you|ya|it|that|this|having|being|working|playing)|trust your|so proud of (?:you|us|him|her|them)|in (?:a|the) (?:good|best|nice) way|affectionately|teasing|jk|j\/k|lovable|legend|so sweet|my favou?rite|grateful|forgive you|made me (?:love|laugh|smile)|(?:gave|saved|treated|surprised) us|happy tears|loving way|exactly why)(?![a-z])/gi;
  var QUOTE_WORD=/^(?:said|says|told me|wrote|called me|calls me|he'?s like|she'?s like)\b/, QUOTE_DQ=/^["“][^"”]{3,300}["”]/;
  var NOT_LOVE=['used to ','never ',"n't ",'not ','no longer '];
  function letterBefore(t,i){ return i>0&&/[A-Za-z]/.test(t.charAt(i-1)); }
  function laughs(t){ if(LAUGH_EMOJI.test(t)) return true; LAUGH_WORD.lastIndex=0; var m; while((m=LAUGH_WORD.exec(t))){ if(!letterBefore(t,m.index)) return true; LAUGH_WORD.lastIndex=m.index+1; } return false; }
  function fond(t){ FOND_CORE.lastIndex=0; var m; while((m=FOND_CORE.exec(t))){ var ok=!letterBefore(t,m.index);
      if(ok&&/^(?:love|adore) /i.test(m[0])){ var pre=t.slice(Math.max(0,m.index-9),m.index).toLowerCase(); ok=!NOT_LOVE.some(function(s){ return pre.slice(pre.length-s.length)===s&&pre.length>=s.length; }); }
      if(ok) return true; FOND_CORE.lastIndex=m.index+1; } return false; }
  function quoteAtStart(t){ if(QUOTE_DQ.test(t)) return true; var m=QUOTE_WORD.exec(t); if(!m) return false; var end=m[0].length, run=0; while(end+run<t.length&&run<30&&'.!?'.indexOf(t.charAt(end+run))<0) run++; if(end+run<t.length&&run===30&&'.!?'.indexOf(t.charAt(end+run))>=0) run=30;
    for(var c=run;c>=0;c--){ var i=end+c; if(i>=t.length) continue; var ch=t.charAt(i); if(ch==='"'||ch==='“') return true; if(ch==="'"&&!(i>0&&/[A-Za-z]/.test(t.charAt(i-1)))) return true; } return false; }
  /* the checker's stance rule for friendly banter: laughter or a fond word (felixa escalation_adapter._stance with humour and fond) */
  function isBanter(t){ t=String(t==null?'':t); return !quoteAtStart(t)&&(laughs(t)||fond(t)); }
  function banterOf(rule,t){ try{ return !!(rule&&rule(t)); }catch(e){ return false; } }
  function wWords(t){ var m=String(t==null?'':t).match(/[\p{L}\p{N}_']+/gu); return m?m.length:0; }
  function wHit(rx,t,guard){ t=String(t==null?'':t); var g=new RegExp(rx.source,rx.flags.indexOf('g')<0?rx.flags+'g':rx.flags), m; while((m=g.exec(t))){ if(guard&&W_NEG.test(t.slice(0,m.index).slice(-30))){ if(m[0].length===0) g.lastIndex++; continue; } return true; } return false; }
  function wWarm(t){ return wHit(W_WARM,t,true); }
  function wDistance(t){ return wHit(W_DISTANCE,t,false); }
  function median(a){ var s=a.slice().sort(function(x,y){ return x-y; }), n=s.length, m=n>>1; return n%2?s[m]:(s[m-1]+s[m])/2; }
  function isInt(x){ return typeof x==='number'&&isFinite(x)&&Math.floor(x)===x; }
  function usableSignals(proposals,texts,rule){
    var out=[]; (proposals||[]).forEach(function(p){ if(!p||typeof p!=='object') return; var n=p.n, code=p.code, k=p.strength;
      if(!isInt(n)||TS_CODES.indexOf(code)<0||!isInt(k)||k<TS_MIN) return;
      if(code==='TS-03'&&rule&&texts&&typeof texts[n]==='string'&&banterOf(rule,texts[n])) return;
      out.push({n:n,code:code,strength:Math.min(3,k)}); });
    out.sort(function(a,b){ return (a.n-b.n)||(b.strength-a.strength)||(a.code<b.code?-1:a.code>b.code?1:0); }); return out; }
  function tReact(signals,tn){ if(tn==null) return []; var seen={},out=[]; signals.forEach(function(s){ var k=s.n+'|'+TS_KIND[s.code]; if(s.n>tn&&!seen[k]){ seen[k]=1; out.push({n:s.n,kind:TS_KIND[s.code]}); } }); return out; }
  function usualWords(prior){ var own=prior.slice(-TA_BASE_N).map(function(m){ return wWords(m.text||''); }); return own.length>=TA_BASE_MIN?median(own):null; }
  var TA_BREAK=3*3600, TA_CARRY=24*3600, SLEEP_START=23, SLEEP_LEN=8, SLEEP_SHARE=0.5, QUIET_MIN_MSGS=30, QUIET_MIN_RUN=4, TA_DELAY=['TA-7','TA-20'];
  function tmOf(m){ var t=m.t; if(t==null) return null; var v=+t; return isNaN(v)?null:v; }
  function quietWindow(msgs,who){ var hours=[]; msgs.forEach(function(m){ if(m.speaker===who){ var t=tmOf(m); if(t!=null) hours.push(new Date(t*1000).getUTCHours()); } });
    if(hours.length<QUIET_MIN_MSGS) return [SLEEP_START,SLEEP_LEN]; var used={}; hours.forEach(function(h){ used[h]=1; }); var best=[0,0];
    for(var st=0;st<24;st++){ var run=0; while(run<24&&!used[(st+run)%24]) run++; if(run>best[1]) best=[st,run]; }
    return (best[1]>=QUIET_MIN_RUN&&best[1]<24)?best:[SLEEP_START,SLEEP_LEN]; }
  function asleepShare(t0,t1,w){ if(t1<=t0) return 0; var over=0, day=Math.floor(t0/86400)-1; while(day*86400<=t1){ var a=day*86400+w[0]*3600, b=a+w[1]*3600; over+=Math.max(0,Math.min(b,t1)-Math.max(a,t0)); day++; } return over/(t1-t0); }
  /* a late reply (TA-7) is read inside one exchange: a gap across the sender's sleeping hours is ignored while no tension is present, a long break starts a new exchange (felixa_fem/actions.py _delays) */
  function delays(msgs,tense,attack,rule){
    var out=[], start=0, quiet={};
    function gap(j){ var a=tmOf(msgs[j-1]), b=j>=1?tmOf(msgs[j]):null; return (a==null||b==null||b<a)?null:b-a; }
    for(var k=1;k<msgs.length;k++){ var g=gap(k); if(g==null) continue; var tension=false, j;
      for(j=start;j<k;j++){ if(tense[msgs[j].n]){ tension=true; break; } }
      if(g>TA_BREAK){ if(!(tension&&g<=TA_CARRY)){ start=k; continue; } }
      var n=msgs[k].n, who=msgs[k].speaker, text=String(msgs[k].text==null?'':msgs[k].text);
      if(attack[n]||banterOf(rule,text)) continue;
      if(!tension){ if(!has(quiet,who)) quiet[who]=quietWindow(msgs,who); if(asleepShare(tmOf(msgs[k-1]),tmOf(msgs[k]),quiet[who])>=SLEEP_SHARE) continue; }
      var before=[]; for(j=start+1;j<k;j++){ var gj=gap(j); if(gj!=null&&gj<=TA_BREAK) before.push([j,gj]); }
      if(msgs[k-1].speaker!==who&&g>=TA_LATE_MIN){ var own=before.filter(function(p){ return msgs[p[0]].speaker===who&&msgs[p[0]-1].speaker!==who; }).map(function(p){ return p[1]; }).slice(-TA_BASE_N);
        if(own.length>=TA_BASE_MIN&&g>=TA_LATE_TIMES*median(own)) out.push({n:n,code:'TA-7',weak:true}); } }
    return out; }
  function indicators(msgs,boundaryNs,tags,attackNs,rule,tenseNs){
    var out=[]; tags=tags||{}; var attack={},bnd={}; (attackNs||[]).forEach(function(n){ attack[n]=1; }); (boundaryNs||[]).forEach(function(n){ bnd[n]=1; }); var by={};
    msgs.forEach(function(m,k){ var n=m.n, who=m.speaker, text=String(m.text==null?'':m.text); if(!has(by,who)) by[who]=[]; var prior=by[who];
      function add(code){ out.push({n:n,code:code,weak:TA_WEAK.indexOf(code)>=0}); }
      if(bnd[n]&&!attack[n]&&!banterOf(rule,text)) add('TA-6');
      if(tags[n]&&tags[n].length&&!attack[n]) add('TA-8');
      var near=k>0&&banterOf(rule,String(msgs[k-1].text==null?'':msgs[k-1].text));
      if(k>0&&!attack[n]&&!banterOf(rule,text)&&!near){
        var usual=usualWords(prior), w=wWords(text);
        if(usual!=null&&usual>TA_TERSE&&(A_CURT.test(text)||(usual>=TA_LONG_USUAL&&w<=TA_SHORT&&w<=TA_HALF*usual&&!A_CLOSER.test(text)&&!A_FRIENDLY.test(text)&&text.indexOf('?')<0))) add('TA-1');
        if(wDistance(text)||A_FORMAL.test(text)) add('TA-3');
      }
      prior.push(m); });
    var tense={}; Object.keys(tags).forEach(function(n){ if(tags[n]&&tags[n].length) tense[n]=1; }); (tenseNs||[]).forEach(function(n){ tense[n]=1; }); out.forEach(function(a){ if(TA_DELAY.indexOf(a.code)<0&&(!a.weak||stands(a,msgs,null,rule))) tense[a.n]=1; });
    out=out.concat(delays(msgs,tense,attack,rule));
    var pos={}; msgs.forEach(function(m,k){ pos[m.n]=k; }); var seen={}, res=[];
    out.map(function(a,i){ return [a,i]; }).sort(function(x,y){ return ((has(pos,x[0].n)?pos[x[0].n]:0)-(has(pos,y[0].n)?pos[y[0].n]:0))||(x[1]-y[1]); }).forEach(function(p){ var a=p[0], key=a.n+'|'+a.code; if(!seen[key]){ seen[key]=1; res.push(a); } });
    return res; }
  function stands(ind,msgs,isWarm,rule){
    if(!ind.weak) return true; var pos=-1,i; for(i=0;i<msgs.length;i++){ if(msgs[i].n===ind.n){ pos=i; break; } } if(pos<0) return false;
    var who=msgs[pos].speaker, warm=isWarm||function(t){ return wWarm(t)||A_FRIENDLY.test(t)||banterOf(rule,t); };
    var rest=msgs.slice(pos+1,pos+1+TA_REPLY_WITHIN); for(i=0;i<rest.length;i++){ if(rest[i].speaker!==who) return !warm(String(rest[i].text==null?'':rest[i].text)); } return true; }
  function fmt(s,o){ return s.replace(/\{(\w+)\}/g,function(_,k){ return o[k]; }); }
  var WHY_NEW='The first tense signal ({code}, {name}) came in message {sig}{who}; this is the message that set it off.';
  var WHY_OWN='The first tense signal ({code}, {name}) is in this message{who}; there is no earlier message by someone else within {within} messages to put it on.';
  var WHY_ACT='Action indicator {code} ({name}) on this message, measured against the sender\'s own usual messages; this is the first message that cools the mood.';
  function place(speech,signals,oldT,firstI,stageAfter,firstE,firstB,acts){
    acts=acts||[]; var keep={t:oldT,changed:false,source:oldT!=null?'old':null,via:null,signal:null,action:null,why:null,kept_old:null};
    var order=speech.map(function(m){ return m.n; }), at={}, who={}; order.forEach(function(n,k){ at[n]=k; }); speech.forEach(function(m){ who[m.n]=m.speaker; });
    var mine=signals.filter(function(s){ return has(at,s.n); }), actsM=acts.filter(function(a){ return has(at,a.n); }).sort(function(a,b){ return (at[a.n]-at[b.n])||(a.code<b.code?-1:a.code>b.code?1:0); });
    if(!mine.length&&!actsM.length) return Object.assign({},keep,{kept_old:'no tense signal and no action indicator in this exchange'});
    var later=[firstI,firstE,firstB].filter(function(x){ return x!=null&&has(at,x); }), sig=null, act=null, cands=[], whyNo=[];
    function ok(n,what){ if(later.indexOf(n)>=0){ whyNo.push('the place for T ('+what+') is an I, E or B message: T never shares a message with them'); return false; }
      if(later.some(function(x){ return at[n]>=at[x]; })){ whyNo.push('T ('+what+') would not come before I, E and B'); return false; } return true; }
    if(mine.length){
      var first=mine.slice().sort(function(a,b){ return (at[a.n]-at[b.n])||(b.strength-a.strength)||(a.code<b.code?-1:a.code>b.code?1:0); })[0], k=at[first.n], b=who[first.n]; sig={n:first.n,code:first.code,strength:first.strength};
      if(firstI!=null&&has(at,firstI)&&k>at[firstI]) whyNo.push('the first tense signal comes after the first I: it answers an attack, not a build-up');
      else { var trigger=first.n, own=true;
        for(var j=k-1;j>Math.max(-1,k-TS_WITHIN-1)-0&&j>=0;j--){ var a=order[j]; if(who[a]!==b&&(has(stageAfter,a)?stageAfter[a]:0)<=1&&later.indexOf(a)<0){ trigger=a; own=false; break; } }
        if(ok(trigger,'reaction')) cands.push([at[trigger],trigger,'reaction',fmt(own?WHY_OWN:WHY_NEW,{code:first.code,name:TS_NAMES[first.code],sig:first.n,who:b?' (by '+b+')':'',within:TS_WITHIN})]); } }
    if(actsM.length){ var a0=actsM[0]; act={n:a0.n,code:a0.code}; if((has(stageAfter,a0.n)?stageAfter[a0.n]:0)<=1&&ok(a0.n,'action')) cands.push([at[a0.n],a0.n,'action',fmt(WHY_ACT,{code:a0.code,name:has(TA_NAMES,a0.code)?TA_NAMES[a0.code]:a0.code})]); }
    var base=Object.assign({},keep,{signal:sig,action:act});
    if(!cands.length) return Object.assign({},base,{kept_old:whyNo.join('; ')||'no place for T'});
    cands.sort(function(x,y){ return (x[0]-y[0])||(x[1]-y[1])||(x[2]<y[2]?-1:x[2]>y[2]?1:0)||(x[3]<y[3]?-1:x[3]>y[3]?1:0); }); var c=cands[0];
    if(oldT!=null&&has(at,oldT)&&at[oldT]<=c[0]) return Object.assign({},base,{kept_old:'the old T (first message at stage 1) is the same or earlier'});
    return Object.assign({},base,{t:c[1],changed:true,source:'tension',via:c[2],why:c[3]}); }
  function swapMarks(marks,nw,exId){ var keepM=marks.filter(function(m){ return !(m.mark==='T'&&m.track==='loud'&&(exId==null||m.exchange_id===exId)); }); keepM.push(nw); marks.length=0; keepM.forEach(function(m){ marks.push(m); });
    if(exId==null) marks.sort(function(a,b){ var x=T_ORDER.indexOf(a.mark), y=T_ORDER.indexOf(b.mark); return (a.n-b.n)||((x<0?99:x)-(y<0?99:y)); }); }
  function applyTension(f,messages,proposals,read,rule,useActions){
    if(useActions==null) useActions=true;
    var info={on:true,applied:false,placed:[],signals:0,read:read!=null?read.length:null,t:null,t_react:[],actions:[],actions_not_read:TA_NOT_READ.slice(),indicators_on:['TA-1','TA-3','TA-6','TA-7','TA-8'],pressure_after_refusal:[]};
    try{ f.tension=info;
      if(f.status!=='read'||!f.exchange_results||!f.exchange_results.length){ info.reason='FEM did not read this chat'; return f; }
      var texts={},who={}; messages.forEach(function(m){ texts[m.n]=m.text; who[m.n]=m.speaker; });
      var sig=usableSignals(proposals,texts,rule); info.signals=sig.length; var done=[], stage={};
      f.exchange_results.forEach(function(e){ ((e.loud||{}).by_message||[]).forEach(function(x){ stage[+x.n]=+x.stage; }); });
      var firsts={I:{},E:{},B:{}}; (f.marks||[]).forEach(function(m){ if(has(firsts,m.mark)&&m.track==='loud') firsts[m.mark][m.n]=1; });
      var late={}; ['I','E','B'].forEach(function(k){ Object.keys(firsts[k]).forEach(function(n){ late[n]=1; }); });
      var iKeys=Object.keys(firsts.I).map(Number), firstI=iKeys.length?Math.min.apply(null,iKeys):null, attack={};
      Object.keys(stage).forEach(function(n){ if(stage[n]>=2||late[n]||(firstI!=null&&+n>=firstI)) attack[n]=1; }); Object.keys(late).forEach(function(n){ attack[n]=1; });
      var tags={}; sig.forEach(function(s){ (tags[s.n]=tags[s.n]||[]).push(TS_KIND[s.code]); });
      var bnd=(f.events||[]).filter(function(e){ return e.kind==='boundary'&&(e.evidence==null||e.evidence==='supported'); }).map(function(e){ return e.n; });
      var oldTs=(f.marks||[]).filter(function(m){ return m.mark==='T'&&m.track==='loud'; }).map(function(m){ return m.n; });
      var found=useActions?indicators(messages,bnd,tags,Object.keys(attack).map(Number),rule,oldTs):[];
      var stand=found.filter(function(a){ return a.code!=='TA-8'&&stands(a,messages,null,rule); }), standIds={}; stand.forEach(function(a){ standIds[a.n+'|'+a.code]=1; });
      info.actions=found.map(function(a){ var o={n:a.n,code:a.code,stands:a.code==='TA-8'||!!standIds[a.n+'|'+a.code]}; if(a.code==='TA-8') o.kind=tags[a.n][0]; return o; });
      f.exchange_results.forEach(function(ex){
        var speech=ex.ns.filter(function(n){ return has(who,n); }).map(function(n){ return {n:n,speaker:who[n]}; }); if(!speech.length) return;
        var marks=ex.marks||[], first=function(name){ for(var i=0;i<marks.length;i++){ if(marks[i].mark===name&&marks[i].track==='loud') return marks[i].n; } return null; };
        var oldT=first('T'), after={}; ((ex.loud||{}).by_message||[]).forEach(function(x){ after[+x.n]=+x.stage; });
        var r=place(speech,sig,oldT,first('I'),after,first('E'),first('B'),stand);
        info.placed.push({exchange_id:ex.exchange_id,old_t:oldT,t:r.t,changed:r.changed,via:r.via,signal:r.signal,action:r.action,kept_old:r.kept_old}); if(r.changed) done.push([ex,r]); });
      done.forEach(function(p){ var ex=p[0], r=p[1], nw={n:r.t,mark:'T',track:'loud',stage:1,why:r.why,source:'tension',via:r.via,signal:r.signal,action:r.action};
        swapMarks(ex.marks,nw,null); swapMarks(f.marks=f.marks||[],Object.assign({},nw,{exchange_id:ex.exchange_id}),ex.exchange_id); info.applied=true; });
      var tn=(f.marks||[]).filter(function(m){ return m.mark==='T'&&m.track==='loud'; }).map(function(m){ return m.n; }); info.t=tn.length?Math.min.apply(null,tn):null; info.t_react=tReact(sig,info.t);
      var ord={}; f.exchange_results.forEach(function(e,k){ ord[e.exchange_id]=k; });
      if(info.applied) f.marks.sort(function(a,b){ var x=T_ORDER.indexOf(a.mark), y=T_ORDER.indexOf(b.mark); return ((has(ord,a.exchange_id)?ord[a.exchange_id]:99)-(has(ord,b.exchange_id)?ord[b.exchange_id]:99))||(a.n-b.n)||((x<0?99:x)-(y<0?99:y)); });
      return f;
    }catch(e){ info.applied=false; info.reason='the tension rule failed; the old T may stay'; return f; } }

  /* ---- all three from what the reader proposed ---- */
  function build(msgs,cands,rungs,toxic,tension){
    var f=fem(msgs,cands), who={}; msgs.forEach(function(m){ who[m.n]=m.who; });
    if(tension&&tension.on!==false&&tension.proposals) applyTension(f,msgs.map(function(m){ return {n:m.n,speaker:m.who,text:m.text,t:m.t}; }),tension.proposals,tension.read||null,isBanter,tension.actions!==false);
    var stops=uniq((cands||[]).filter(function(c){ return (c.codes||[]).indexOf('BND')>=0; }).map(function(c){ return c.n; }));
    var t=tem((toxic||[]).map(function(x){ return {id:x.id,name:x.name||x.id,messages:[x.n]}; }),who,stops,msgs.length?msgs[msgs.length-1].n:0);
    var d=dem(f,t,rungs||[],who);
    return {fem:f,tem:t,dem:d};
  }
  root.HermitStages={groupExchanges:groupExchanges,makeEvents:makeEvents,fem:fem,tem:tem,dem:dem,build:build,TOXIC_LEVEL:TOXIC_LEVEL,STAGES:STAGES,tension:{apply:applyTension,place:place,usableSignals:usableSignals,indicators:indicators,stands:stands,isBanter:isBanter,CODES:TS_CODES,NAMES:TS_NAMES}};
  if(typeof module!=='undefined'&&module.exports) module.exports=root.HermitStages;
})(typeof window!=='undefined'?window:(typeof globalThis!=='undefined'?globalThis:this));
