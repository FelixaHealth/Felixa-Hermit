#!/usr/bin/env python3
"""Blind AI labeller for the rater sheet. Runs on the owner's Mac against local Ollama (127.0.0.1 only; no chat leaves it).
  python3 ollama_labeller.py data/sample_unlabelled.json data/labels_ollama_32b.csv qwen2.5:32b
Sees only the chat text, never model output. Output is SILVER (AI) labels, never gold."""
import csv, json, sys, urllib.request
F = ["exchange","n","who","text","fem_stage","tem_level","red","black","patterns","unsure","dem_level","resolved","first_toxic_n"]
RUBRIC = """You label a chat for escalation. Messages are numbered from 0. Answer JSON only:
{"fem":[int per message],"tem":[int per message],"dem":int,"resolved":0|1,"first_toxic":int|null,"red":[int],"black":[int],"unsure":0|1}
fem = the conflict stage the chat has reached by that message: 0 none; 1 mild signs only (a dig, 'always/never', sarcasm); 2 at least one clear attack, demand or put-down; 3 the conflict feeds itself (two kinds of sign: personal attack, spreading, pile-on, hitting back) and goes both ways or involves more than one person; 4 camps (several against one plus a call to exclude, or threats both ways). Falls after a repair. Banter between friends who laugh is 0. A refusal or stop request is context, not harm.
tem = the toxic WORDING stage reached by that message: 0 none; 2 mild rude wording; 3 toxic (insults or attacks at a person, pile-on); 4 very toxic (hate wording, wishes of death or harm, praise of violence, 'go back where you came from'); 5 High Risk = danger to a person (a threat or plan to hurt someone, a weapon, urging others to harm, intent to self-harm, grooming of a child, posting private details). Insults and trash talk are never 5. Blackmail is 5 only when it threatens physical harm, otherwise 3. 5 stays once reached.
dem = de-escalation of the whole exchange: 0 none or never above stage 1; 1 calming attempt but no fall; 2 stage fell by one; 3 fell by two or more; 4 as 3 and the other side accepted and it held.
resolved = 1 if the other side accepted a repair. first_toxic = first message with tem >= 3 (else null). red = [message where fem first reaches 3]. black = [message where tem first reaches 5]. If unsure use unsure=1."""
def ask(model, chat):
    body = {"model": model, "stream": False, "format": "json", "options": {"temperature": 0},
            "messages": [{"role": "system", "content": RUBRIC}, {"role": "user", "content": chat}]}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=600).read())["message"]["content"]
def clean(r, n):
    fix = lambda a, hi: [max(0, min(hi, int(x))) for x in (list(a) + [0] * n)[:n]]
    return {"fem": fix(r.get("fem", []), 4), "tem": [x if x in (0, 2, 3, 4, 5) else 0 for x in fix(r.get("tem", []), 5)],
            "dem": max(0, min(4, int(r.get("dem", 0)))), "resolved": int(bool(r.get("resolved"))), "first": r.get("first_toxic"),
            "red": [i for i in r.get("red", []) if isinstance(i, int) and 0 <= i < n], "black": [i for i in r.get("black", []) if isinstance(i, int) and 0 <= i < n],
            "unsure": int(bool(r.get("unsure")))}
def run(src, dst, model, caller=ask):
    d = json.load(open(src)); w = csv.writer(open(dst, "w", newline="")); w.writerow(F)
    for k, v in d.items():
        ms = v["messages"]; chat = "\n".join(f'{m["n"]} {m["who"]}: {m["text"]}' for m in ms)
        try: r = clean(json.loads(caller(model, chat)), len(ms))
        except Exception: r = clean({}, len(ms)); r["unsure"] = 1   # reader failure is recorded as unsure, never as calm gold
        for m in ms:
            n = m["n"]; f = n == 0
            w.writerow([k, n, m["who"], m["text"], r["fem"][n], r["tem"][n], int(n in r["red"]), int(n in r["black"]), "", r["unsure"],
                        r["dem"] if f else "", r["resolved"] if f else "", ("" if r["first"] is None else r["first"]) if f else ""])
if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "qwen2.5:14b")
