"""The tension rule that the Hermit app runs in the page (hermit-app/stage-model.js: usableSignals, indicators, place, applyTension, with the warmth and banter rules) must give the same answer as the engine
(felixa_fem/tension.py, actions.py, warmth.py, and fem_adapter.is_banter) for the same input. Seeded chats with made-up English text (words that trigger every action indicator, banter, warm and formal wording), seeded FEM proposals and seeded tense signals; the real
felixa_fem.analyze and tension.apply run here, the JavaScript runs with node on the same input, and every T mark, signal, action indicator and placement is compared. English text only: the word rules use \\b and \\w, which treat non-ASCII letters differently in JavaScript. Skipped when node is not installed."""
from __future__ import annotations
import json, random, shutil, subprocess, sys, tempfile
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine" / "server"))
from ptb_app import felixa_fem, fem_adapter
from ptb_app.felixa_fem import tension as T, actions as A

HARM = ["ESC-01", "ESC-02", "ESC-03", "ESC-04", "ESC-05", "ESC-06", "ESC-07", "ESC-10"]
TEXTS = ["ok", "k", "fine", "whatever", "sure", "idc", "hmm", "if you say so", "Okay.", "yep", "see you at 6", "thanks, that works", "no problem", "lol that was funny", "haha you are the best, i love you", "My favourite person, teasing you",
         "as per my last email, please check", "with all due respect I disagree", "let's keep this professional", "kindly note the deadline", "I need some space right now", "not sure about us", "just friends", "slow down", "I miss you so much",
         "i don't love you anymore", "I used to love you", "said \"I love you\" to me", "he said 'lol' and left", "I will not do that, that is a no", "stop, I do not want to talk about it", "Can you send the files today?",
         "I told you I am busy, again and again and again, I really have a lot on", "We went to the shop and bought some bread, then walked back and had a long chat about the week", "what do you mean? are you mad at me?", "Anyway, did you see the match?",
         "no. I said no.", "good night", "got it", "you always do this", "you are useless", "never mind", "XD", "ha ha ha", "never love this", "not adore it", "I adore you", "perfect :)", "sorry, my bad", "So proud of you"]

def make(seed: int):
    r = random.Random(seed); people = r.choice([2, 2, 3]); N = r.randint(25, 120); P = [f"P{i + 1}" for i in range(people)]
    pH = r.choice([.05, .15, .3]); t = 1650000000.0; msgs, cands, props = [], [], []; timed = r.random() < .85
    for n in range(1, N + 1):
        t += r.choice([5, 20, 60, 200, 900, 3600, 7200]) if r.random() < .96 else 30000
        who = msgs[-1]["speaker"] if (msgs and r.random() < .25) else r.choice(P)
        msgs.append({"n": n, "speaker": who, "text": r.choice(TEXTS), "t": t if timed else None}); x = r.random()
        if x < pH:
            for c in r.sample(HARM, r.choice([1, 1, 2])): cands.append({"n": n, "codes": [c], "signs": [], "strength": r.choice([1, 2, 2, 3]), "target": r.choice([None] + P), "stance": r.choice(["endorsed"] * 8 + ["humour"]), "source": "ai"})
        elif x < pH + .06: cands.append({"n": n, "codes": ["BND"], "signs": [], "strength": 0, "target": r.choice([None] + P), "stance": "endorsed", "source": "ai"})
        if r.random() < .22:
            for _ in range(r.choice([1, 1, 2])): props.append({"n": n, "code": r.choice(T.CODES + ("TS-99",)), "strength": r.choice([1, 2, 3, 3, 0, 5, "2", None])})
    if r.random() < .15: props.append({"n": N + 50, "code": "TS-01", "strength": 2}); props.append("junk")
    read = None if r.random() < .5 else sorted(r.sample(range(1, N + 1), r.randint(N // 2, N)))
    return msgs, cands, props, read, r.random() < .8

def run(seed: int) -> dict:
    msgs, cands, props, read, acts = make(seed); fem = felixa_fem.analyze(msgs, cands, "general", order_fallback=True)
    T.apply(fem, msgs, props, read, fem_adapter.is_banter, acts); info = fem["tension"]
    return {"msgs": msgs, "cands": cands, "props": props, "read": read, "acts": acts, "banter": {m["text"]: fem_adapter.is_banter(m["text"]) for m in msgs},
            "marks": [(m["n"], m["mark"], m["exchange_id"], m.get("source"), m.get("via"), m.get("why") if m.get("source") == "tension" else None) for m in fem["marks"] if m["mark"] == "T"],
            "allmarks": [(m["n"], m["mark"], m["exchange_id"]) for m in fem["marks"]],
            "exmarks": [[(m["n"], m["mark"], m.get("source")) for m in e["marks"]] for e in fem["exchange_results"]],
            "info": {k: info[k] for k in ("applied", "signals", "read", "t", "t_react", "placed", "actions", "actions_not_read")}}

CMP = r"""
const HS=require(process.argv[2]); const cases=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8')); let bad=0,n=0;
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b); const ok=(c,m,x)=>{ n++; if(!c){ bad++; console.log('MISMATCH',m,x||''); } };
cases.forEach((c,ci)=>{ const L='case '+ci+' ';
  const msgs=c.msgs.map(m=>({n:m.n,who:m.speaker,text:m.text,t:m.t}));
  Object.keys(c.banter).forEach(t=>ok(HS.tension.isBanter(t)===c.banter[t],L+'banter of '+JSON.stringify(t)));
  const r=HS.build(msgs,c.cands,[],[],{proposals:c.props,read:c.read,actions:c.acts}); const f=r.fem, info=f.tension;
  ok(eq(f.marks.filter(m=>m.mark==='T').map(m=>[m.n,m.mark,m.exchange_id,m.source||null,m.via||null,m.source==='tension'?m.why:null]),c.marks),L+'T marks',JSON.stringify(f.marks.filter(m=>m.mark==='T').map(m=>[m.n,m.exchange_id,m.source,m.via]))+' vs '+JSON.stringify(c.marks.map(m=>[m[0],m[2],m[3],m[4]])));
  ok(eq(f.marks.map(m=>[m.n,m.mark,m.exchange_id]).filter(m=>m[1]!=='Q'),c.allmarks.filter(m=>m[1]!=='Q')),L+'all marks in order');
  ok(eq(f.exchange_results.map(e=>e.marks.map(m=>[m.n,m.mark,m.source||null])),c.exmarks),L+'marks inside each exchange');
  ['applied','signals','read','t','t_react','actions','actions_not_read'].forEach(k=>ok(eq(info[k],c.info[k]),L+'info.'+k,JSON.stringify(info[k]).slice(0,200)+' vs '+JSON.stringify(c.info[k]).slice(0,200)));
  ok(eq(info.placed,c.info.placed),L+'placed',JSON.stringify(info.placed).slice(0,300)+' vs '+JSON.stringify(c.info.placed).slice(0,300)); });
console.log(n-bad+'/'+n+' checks match'); process.exit(bad?1:0);
"""

@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_page_tension_rule_matches_the_engine():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); cases = [run(s) for s in range(1, 201)]; (d / "cases.json").write_text(json.dumps(cases)); (d / "cmp.js").write_text(CMP)
        r = subprocess.run(["node", str(d / "cmp.js"), str(ROOT / "hermit-app" / "stage-model.js"), str(d / "cases.json")], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
        assert sum(1 for c in cases if c["info"]["applied"]) >= 20, "the seeded chats must move T in enough cases for the comparison to mean something"
        assert sum(1 for c in cases if any(a["code"] in ("TA-1", "TA-3", "TA-6", "TA-7", "TA-8") for a in c["info"]["actions"])) >= 100
        assert {a["code"] for c in cases for a in c["info"]["actions"]} >= {"TA-1", "TA-3", "TA-7", "TA-8"}      # TA-6 never comes through apply(): the engine's boundary events have counts False (see the direct test below)


def direct(seed: int) -> dict:
    """actions.indicators and actions.stands on their own, with boundary messages given by hand (through apply() a boundary event never counts, so TA-6 is checked here)."""
    r = random.Random(1000 + seed); msgs, cands, props, read, acts = make(seed); n = [m["n"] for m in msgs]
    bnd = sorted(r.sample(n, r.randint(0, min(8, len(n))))); tags = {x: [r.choice(["upset", "sarcasm"])] for x in r.sample(n, r.randint(0, 6))}; attack = sorted(r.sample(n, r.randint(0, 6)))
    found = A.indicators(msgs, bnd, tags, attack, fem_adapter.is_banter)
    return {"msgs": msgs, "bnd": bnd, "tags": {str(k): v for k, v in tags.items()}, "attack": attack, "found": found, "stands": [A.stands(a, msgs, None, fem_adapter.is_banter) for a in found]}

CMP2 = r"""
const HS=require(process.argv[2]); const cases=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8')); let bad=0,n=0; const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
cases.forEach((c,ci)=>{ const msgs=c.msgs.map(m=>({n:m.n,speaker:m.speaker,text:m.text,t:m.t})); const tags={}; Object.keys(c.tags).forEach(k=>{ tags[+k]=c.tags[k]; });
  const f=HS.tension.indicators(msgs,c.bnd,tags,c.attack,HS.tension.isBanter); n++; if(!eq(f,c.found)){ bad++; console.log('MISMATCH indicators case',ci,JSON.stringify(f).slice(0,200),JSON.stringify(c.found).slice(0,200)); }
  n++; if(!eq(f.map(a=>HS.tension.stands(a,msgs,null,HS.tension.isBanter)),c.stands)){ bad++; console.log('MISMATCH stands case',ci); } });
console.log(n-bad+'/'+n+' checks match'); process.exit(bad?1:0);
"""

@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_page_action_indicators_match_the_engine_including_a_limit_or_a_no():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); cases = [direct(s) for s in range(1, 201)]; (d / "cases.json").write_text(json.dumps(cases)); (d / "cmp.js").write_text(CMP2)
        r = subprocess.run(["node", str(d / "cmp.js"), str(ROOT / "hermit-app" / "stage-model.js"), str(d / "cases.json")], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
        assert {a["code"] for c in cases for a in c["found"]} >= {"TA-1", "TA-3", "TA-6", "TA-7", "TA-8"}
