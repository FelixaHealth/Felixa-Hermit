"""The stage model that the Hermit app runs in the page (hermit-app/stage-model.js: FEM loud track and marks, TEM, DEM) must give the same answer as this engine for the same proposals.
It builds seeded chats with seeded proposals (the codes a reader would name), runs the real felixa_fem.analyze, felixa_safety.tem.read and felixa_fem.dem.read on them, runs the JavaScript on the same input with node, and compares every
stage per message, mark, event, TEM timeline and DEM level. Skipped when node is not installed."""
from __future__ import annotations
import json, random, shutil, subprocess, sys, tempfile
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine" / "server"))
from ptb_app import felixa_fem
from ptb_app.felixa_fem import dem as D
from ptb_app.felixa_safety import tem as T

HARM = ["ESC-01", "ESC-02", "ESC-03", "ESC-04", "ESC-05", "ESC-06", "ESC-07", "ESC-10"]
TOX = ["TX-A01", "TX-A02", "TX-A04", "TX-A05", "TX-A06", "TX-A07", "TX-A08", "TX-B02", "TX-B05", "TX-B06", "TX-C01", "TX-C02", "TX-C04", "TX-C06"]
MILD = ["TX-A03", "TX-A05", "TX-A07", "TX-B05", "TX-C05", "TX-A01", "TX-A02", "TX-A06", "TX-A08", "TX-B06", "TX-B02"]

def make(seed: int):
    r = random.Random(seed); people = r.choice([2, 2, 3, 4]); N = r.randint(30, 300); P = [f"P{i + 1}" for i in range(people)]
    pH, pC, pT = r.choice([.08, .2, .35]), r.choice([.08, .2, .3]), r.choice([.01, .04, .1]); t = 1650000000.0; msgs, cands, rungs, tox = [], [], [], []
    for n in range(1, N + 1):
        t += r.choice([5, 20, 60, 200, 900, 3600]) if r.random() < .97 else 30000
        who = msgs[-1]["speaker"] if (msgs and r.random() < .25) else r.choice(P)
        msgs.append({"n": n, "speaker": who, "text": f"m{n} {'x' * r.randint(1, 20)}", "t": t}); x = r.random()
        if x < pH:
            for c in r.sample(HARM, r.choice([1, 1, 2])): cands.append({"n": n, "codes": [c], "signs": [], "strength": r.choice([1, 2, 2, 3]), "target": r.choice([None] + P), "stance": r.choice(["endorsed"] * 8 + ["humour"]), "source": "ai"})
        elif x < pH + pC:
            cands.append({"n": n, "codes": ["ESC-14"], "signs": [], "strength": 0, "target": r.choice([None] + P), "stance": "endorsed", "source": "ai"})
            if r.random() < .8: rungs.append({"n": n, "rung": r.choice(["R2", "R3", "R3", "R4"]), "to": r.choice([None] + P)})
        elif x < pH + pC + .05: cands.append({"n": n, "codes": ["BND"], "signs": [], "strength": 0, "target": r.choice([None] + P), "stance": "endorsed", "source": "ai"})
        if r.random() < .07: rungs.append({"n": n, "rung": r.choice(["R1", "R2", "R5", "R5"]), "to": r.choice([None] + P)})
        if r.random() < pT: tox.append({"n": n, "id": r.choice(MILD if r.random() < .9 else TOX)})
    return msgs, cands, rungs, tox

def run(seed: int) -> dict:
    msgs, cands, rungs, tox = make(seed); fem = felixa_fem.analyze(msgs, cands, "general", order_fallback=True); spk = {m["n"]: m["speaker"] for m in msgs}
    stops = sorted({c["n"] for c in cands if "BND" in c["codes"]}); ms = [{"alert_id": x["id"], "messages": [x["n"]], "name": x["id"], "id": x["id"]} for x in tox]
    tem = T.read({"matches": [], "toxic": {"matches": ms}}, (), (), spk, stops, len(msgs)); dm = D.read(fem, tem, rungs, spk)
    return {"msgs": msgs, "cands": cands, "rungs": rungs, "tox": tox,
            "fem": {"exchange_results": [{"exchange_id": e["exchange_id"], "ns": e["ns"], "by": [(b["n"], b["stage"]) for b in e["loud"]["by_message"]]} for e in fem["exchange_results"]],
                    "marks": [(m["n"], m["mark"], m["exchange_id"]) for m in fem["marks"]],
                    "events": [(e["n"], e["kind"], e["target"], e["strength"], e["counts"], e.get("repeat_of")) for e in fem["events"]]},
            "tem": {"timeline": [(t["n"], t["stage"], t["hr"]) for t in tem["timeline"]], "peak": tem["peak"], "climb": [(c["n"], c["stage"], c["name"]) for c in tem["climb"]],
                    "matches": [(m["n"], m["stage"], m["hr"], m["repeated"], m["after_stop"], m["counted"]) for m in tem["matches"]]},
            "dem": {"exchanges": [{"id": e["exchange_id"], "level": e["level"], "outcome": e["outcome"], "repairs": e["repairs"], "held": e["held"], "relapse": e["relapse_at"],
                                   "conflict": {k: e["conflict"].get(k) for k in ("peak", "peak_n", "lowest", "lowest_n", "fall", "first_fall_n", "held", "relapse_at")},
                                   "beh": [(b["n"], b["rung"], b.get("answer")) for b in e["behaviours"]], "rungs": e["rungs"], "words": e["words"], "fwvb": e["fell_without_visible_behaviour"], "resolved": e["resolved"], "sbl": e["internal"]["solution_before_listening"]} for e in dm["exchanges"]],
                    "marks": [(m["n"], m["mark"], m["exchange_id"]) for m in dm["marks"]]}}

CMP = r"""
const HS=require(process.argv[2]); const cases=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8')); let bad=0,n=0;
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b); const ok=(c,m)=>{ n++; if(!c){ bad++; console.log('MISMATCH',m); } };
cases.forEach((c,ci)=>{ const msgs=c.msgs.map(m=>({n:m.n,who:m.speaker,text:m.text,t:m.t})); const r=HS.build(msgs,c.cands,c.rungs,c.tox), L='case '+ci+' ';
  ok(eq(r.fem.exchange_results.map(e=>({id:e.exchange_id,ns:e.ns,by:e.loud.by_message.map(b=>[b.n,b.stage])})),c.fem.exchange_results.map(e=>({id:e.exchange_id,ns:e.ns,by:e.by}))),L+'stage per message');
  ok(eq(r.fem.marks.map(m=>[m.n,m.mark,m.exchange_id]),c.fem.marks.filter(m=>m[1]!=='Q')),L+'marks');
  ok(eq(r.fem.events.map(e=>[e.n,e.kind,e.target,e.strength,e.counts,e.repeat_of]),c.fem.events),L+'events');
  ok(eq(r.tem.timeline.map(t=>[t.n,t.stage,t.hr]),c.tem.timeline),L+'tem timeline'); ok(r.tem.peak.stage===c.tem.peak.stage&&r.tem.peak.n===c.tem.peak.n,L+'tem peak');
  ok(eq(r.tem.climb.map(x=>[x.n,x.stage,x.name]),c.tem.climb),L+'tem climb'); ok(eq(r.tem.matches.map(m=>[m.n,m.stage,m.hr,m.repeated,m.after_stop,m.counted]),c.tem.matches),L+'tem matches');
  ok(r.dem.exchanges.length===c.dem.exchanges.length,L+'dem exchanges');
  r.dem.exchanges.forEach((e,i)=>{ const p=c.dem.exchanges[i]; const mine={id:e.exchange_id,level:e.level,outcome:e.outcome,repairs:e.repairs,held:e.held,relapse:e.relapse_at,conflict:['peak','peak_n','lowest','lowest_n','fall','first_fall_n','held','relapse_at'].reduce((o,k)=>(o[k]=e.conflict[k],o),{}),beh:e.behaviours.map(b=>[b.n,b.rung,b.answer==null?null:b.answer]),rungs:e.rungs,words:e.words,fwvb:e.fell_without_visible_behaviour,resolved:e.resolved,sbl:e.internal.solution_before_listening};
    ok(eq(mine,Object.assign({},p,{beh:p.beh.map(b=>[b[0],b[1],b[2]==null?null:b[2]])})),L+'dem exchange '+e.exchange_id); });
  ok(eq(r.dem.marks.map(m=>[m.n,m.mark,m.exchange_id]),c.dem.marks),L+'dem marks'); });
console.log(n-bad+'/'+n+' checks match'); process.exit(bad?1:0);
"""

@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_page_stage_model_matches_the_engine():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "cases.json").write_text(json.dumps([run(s) for s in range(1, 41)])); (d / "cmp.js").write_text(CMP)
        r = subprocess.run(["node", str(d / "cmp.js"), str(ROOT / "hermit-app" / "stage-model.js"), str(d / "cases.json")], capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-1000:]


def test_the_app_page_embeds_the_same_stage_model():
    src = (ROOT / "hermit-app" / "stage-model.js").read_text(encoding="utf-8"); page = (ROOT / "hermit-app" / "index.html").read_text(encoding="utf-8")
    assert src in page, "hermit-app/index.html must embed hermit-app/stage-model.js unchanged"
