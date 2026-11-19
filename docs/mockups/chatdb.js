/* Reads a copy of the Apple Messages database (chat.db) inside the page. A small SQLite reader: no library, nothing is uploaded.
   Source of the block that is inlined into ptb_app_mockup.html between the chatdb markers; node tests load this file directly. */
const ChatDB=(()=>{
  const U8=b=>b instanceof Uint8Array?b:new Uint8Array(b);
  function open(buf){
    const u8=U8(buf), dv=new DataView(u8.buffer,u8.byteOffset,u8.byteLength);
    if(u8.length<100||String.fromCharCode(...u8.subarray(0,15))!=='SQLite format 3') throw new Error('This is not a Messages database file.');
    let ps=dv.getUint16(16); if(ps===1) ps=65536;
    const usable=ps-u8[20], enc=dv.getUint32(56);
    if(enc!==1&&enc!==0) throw new Error('This database uses a text format that is not supported.');
    const dec=new TextDecoder('utf-8');
    const pg=n=>(n-1)*ps;
    const vint=(o)=>{ let v=0; for(let i=0;i<8;i++){ const b=u8[o+i]; v=v*128+(b&127); if(!(b&128)) return [v,i+1]; } return [v*256+u8[o+8],9]; };
    const be=(o,n)=>{ let v=0; for(let i=0;i<n;i++) v=v*256+u8[o+i]; return v; };
    const sint=(o,n)=>{ let v=be(o,n); const m=Math.pow(2,8*n-1); return v>=m?v-2*m:v; };
    function payload(cell,total){
      const X=usable-35; if(total<=X) return u8.subarray(cell,cell+total);
      const M=((usable-12)*32/255|0)-23, K=M+((total-M)%(usable-4)), local=K<=X?K:M;
      const out=new Uint8Array(total); out.set(u8.subarray(cell,cell+local)); let got=local, next=dv.getUint32(cell+local);
      while(next&&got<total){ const o=pg(next), take=Math.min(usable-4,total-got); out.set(u8.subarray(o+4,o+4+take),got); got+=take; next=dv.getUint32(o); }
      return out;
    }
    function record(p){
      let [hs,n]=vint2(p,0); const types=[]; let o=n; while(o<hs){ const [t,k]=vint2(p,o); types.push(t); o+=k; }
      const vals=[]; const pd=new DataView(p.buffer,p.byteOffset,p.byteLength);
      for(const t of types){
        let v=null;
        if(t===0) v=null; else if(t>=1&&t<=6){ const L=[0,1,2,3,4,6,8][t]; let x=0n; for(let i=0;i<L;i++) x=x*256n+BigInt(p[o+i]); const m=1n<<BigInt(8*L-1); if(x>=m) x-=2n*m; v=Number(x); o+=L; }
        else if(t===7){ v=pd.getFloat64(o); o+=8; } else if(t===8) v=0; else if(t===9) v=1;
        else if(t>=12){ const L=t%2===0?(t-12)/2:(t-13)/2; const s=p.subarray(o,o+L); v=t%2===0?s:dec.decode(s); o+=L; }
        vals.push(v);
      }
      return vals;
    }
    function vint2(p,o){ let v=0; for(let i=0;i<8;i++){ const b=p[o+i]; v=v*128+(b&127); if(!(b&128)) return [v,i+1]; } return [v*256+p[o+8],9]; }
    function* rows(root){
      const stack=[root]; const out=[];
      function* walk(n){
        const base=pg(n)+(n===1?100:0), type=u8[base];
        const cnt=dv.getUint16(base+3), hdr=type===0x05?12:8;
        if(type===0x0d){ for(let i=0;i<cnt;i++){ let c=dv.getUint16(base+hdr+2*i)+pg(n); const [pl,a]=vint(c); const [rid,b]=vint(c+a); yield [rid,record(payload(c+a+b,pl))]; } }
        else if(type===0x05){ for(let i=0;i<cnt;i++){ const c=dv.getUint16(base+hdr+2*i)+pg(n); yield* walk(dv.getUint32(c)); } yield* walk(dv.getUint32(base+8)); }
        else throw new Error('This database has a shape that is not supported.');
      }
      yield* walk(root);
    }
    function colsOf(sql){
      const m=/\(([\s\S]*)\)/.exec(sql||''); if(!m) return []; const s=m[1]; const parts=[]; let d=0,cur='',q='';
      for(const ch of s){ if(q){ cur+=ch; if(ch===q) q=''; continue; } if(ch==='"'||ch==="'"||ch==='`'){ q=ch; cur+=ch; continue; } if(ch==='(') d++; if(ch===')') d--; if(ch===','&&d===0){ parts.push(cur); cur=''; } else cur+=ch; }
      parts.push(cur);
      return parts.map(x=>x.trim()).filter(x=>x&&!/^(PRIMARY|UNIQUE|FOREIGN|CHECK|CONSTRAINT)\b/i.test(x)).map(x=>x.split(/\s+/)[0].replace(/^["'`\[]|["'`\]]$/g,''));
    }
    const schema={}; for(const [,r] of rows(1)){ if(r[0]==='table') schema[r[1]]={root:r[3],cols:colsOf(r[4])}; }
    function table(name){
      const t=schema[name]; if(!t) throw new Error('The table "'+name+'" is missing, so this does not look like a Messages database.');
      return { cols:t.cols, each:function*(){ for(const [rid,r] of rows(t.root)){ const o={}; t.cols.forEach((c,i)=>{ o[c]=r[i]===undefined?null:r[i]; }); if(o.ROWID===null||o.ROWID===undefined) o.ROWID=rid; yield o; } } };
    }
    return {schema, table};
  }
  /* the text of a message: the text column, else the encoded attributedBody that newer macOS versions use */
  function textOf(m){
    if(typeof m.text==='string'&&m.text.trim()) return m.text;
    const b=m.attributedBody; if(!(b instanceof Uint8Array)) return '';
    const key=[78,83,83,116,114,105,110,103]; let i=-1;
    outer: for(let k=0;k+8<=b.length;k++){ for(let j=0;j<8;j++) if(b[k+j]!==key[j]) continue outer; i=k+8; break; }
    if(i<0) return '';
    let p=i; while(p<b.length&&p<i+10&&b[p]!==0x2b) p++; if(b[p]!==0x2b) return '';
    p++; let len=b[p++]; if(len===0x81){ len=b[p]+b[p+1]*256; p+=2; } else if(len===0x82){ len=b[p]+b[p+1]*256+b[p+2]*65536+b[p+3]*16777216; p+=4; }
    return new TextDecoder().decode(b.subarray(p,p+len));
  }
  const MAX=20000;
  /* the chats, with no names or numbers: only counts and dates */
  function chats(buf){
    const db=open(buf);
    const msgs=new Map(); for(const m of db.table('message').each()) msgs.set(m.ROWID,m);
    const byChat=new Map(); for(const j of db.table('chat_message_join').each()){ const m=msgs.get(j.message_id); if(!m||m.associated_message_type) continue; if(!textOf(m)) continue; (byChat.get(j.chat_id)||byChat.set(j.chat_id,[]).get(j.chat_id)).push(m); }
    const toMs=d=>d===null?null:(Math.abs(d)>1e12?d/1e9:d)*1000+978307200000;
    const list=[...byChat].map(([id,ms])=>{ ms.sort((a,b)=>a.date-b.date); return {id,count:ms.length,from:toMs(ms[0].date),to:toMs(ms[ms.length-1].date),msgs:ms}; }).sort((a,b)=>(b.to||0)-(a.to||0));
    return list;
  }
  /* one chat as a Decipher Lab export: people become Person-001, 002 ...; times become seconds since the start */
  function exportChat(chat){
    const ms=chat.msgs.slice(-MAX), who=new Map(); const norm=d=>Math.abs(d)>1e12?d/1e9:d; const t0=norm(ms[0].date);
    const out=ms.map((m,i)=>{ const k=m.is_from_me?'me':'h'+m.handle_id; if(!who.has(k)) who.set(k,'Person-'+String(who.size+1).padStart(3,'0')); return {sequence:i+1,sender_alias:who.get(k),text:textOf(m),seconds_since_start:Math.max(0,Math.round(norm(m.date)-t0)),source_status:'decoded'}; });
    return {schema_version:'felixa.messages.privacy.v1',source:'apple_messages_browser',message_count:out.length,incomplete_message_count:0,record_limit_reached:chat.msgs.length>MAX,messages:out};
  }
  return {open,textOf,chats,exportChat,MAX};
})();
if(typeof module!=='undefined') module.exports=ChatDB;
