/* Deciphier: the one-click helper. A tiny Mac script, built in the page, that makes a safe copy of the Messages database on the Desktop.
   Source of the block that is inlined into ptb_app_mockup.html between the deciphier markers; node tests load this file directly. */
const Deciphier=(()=>{
  const SCRIPT=[
    '#!/bin/bash',
    '# Deciphier: makes a copy of your Messages database on the Desktop so Felixa Hermit can read it.',
    '# It only copies. It does not send anything anywhere.',
    'clear',
    'echo "Deciphier"',
    'echo',
    'SRC="$HOME/Library/Messages/chat.db"',
    'DST="$HOME/Desktop/chat.db"',
    'rm -f "$DST"',
    '# sqlite3 is part of macOS; its backup also includes the newest messages',
    'if sqlite3 -readonly "$SRC" ".backup \'$DST\'" 2>/dev/null || cp "$SRC" "$DST" 2>/dev/null; then',
    '  echo "Done. chat.db is on your Desktop."',
    '  echo "Now drag it into Felixa Hermit."',
    '  open -R "$DST"',
    'else',
    '  rm -f "$DST"',
    '  echo "macOS said no. One quick fix:"',
    '  echo "1. Turn on Terminal in Full Disk Access (the window that opens)."',
    '  echo "2. Quit Terminal (Command + Q)."',
    '  echo "3. Open Deciphier again."',
    '  open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"',
    'fi',
    'echo',
    'echo "You can close this window."',
    ''
  ].join('\n');
  let T=null;
  function crc32(b){ if(!T){ T=[]; for(let n=0;n<256;n++){ let c=n; for(let k=0;k<8;k++) c=c&1?0xEDB88320^(c>>>1):c>>>1; T.push(c>>>0); } }
    let c=0xFFFFFFFF; for(let i=0;i<b.length;i++) c=T[(c^b[i])&255]^(c>>>8); return (c^0xFFFFFFFF)>>>0; }
  /* a zip with one stored file whose Unix mode is kept (so the script stays runnable after it is unzipped) */
  function zip(name,text,mode){
    const nm=new TextEncoder().encode(name), d=new TextEncoder().encode(text), c=crc32(d), L=30+nm.length, C=46+nm.length;
    const out=new Uint8Array(L+d.length+C+22), v=new DataView(out.buffer);
    v.setUint32(0,0x04034b50,true); v.setUint16(4,20,true); v.setUint16(12,0x21,true); v.setUint32(14,c,true); v.setUint32(18,d.length,true); v.setUint32(22,d.length,true); v.setUint16(26,nm.length,true); out.set(nm,30); out.set(d,L);
    let p=L+d.length;
    v.setUint32(p,0x02014b50,true); v.setUint16(p+4,0x031e,true); v.setUint16(p+6,20,true); v.setUint16(p+14,0x21,true); v.setUint32(p+16,c,true); v.setUint32(p+20,d.length,true); v.setUint32(p+24,d.length,true); v.setUint16(p+28,nm.length,true); v.setUint32(p+38,((mode<<16)>>>0),true); v.setUint32(p+42,0,true); out.set(nm,p+46);
    p+=C; v.setUint32(p,0x06054b50,true); v.setUint16(p+8,1,true); v.setUint16(p+10,1,true); v.setUint32(p+12,C,true); v.setUint32(p+16,L+d.length,true);
    return out;
  }
  const file=()=>zip('Deciphier.command',SCRIPT,0o100755);
  return {SCRIPT,zip,file};
})();
if(typeof module!=='undefined') module.exports=Deciphier;
