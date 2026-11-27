#!/usr/bin/env python3
"""Faster marks inference through Ollama. Builds request bodies, runs batches, measures speed. The Ollama client is injected, so the logic is testable without Ollama.

What the request does (each point is a documented Ollama feature, but NONE of it has run on the Mac yet):
  format       a JSON schema built for this chat: Ollama constrains the output to it, so the answer is always valid JSON of the right shape.
               The schema cannot say "T before I before E". parse_answer and in_order still check that, and bad order stays an error.
  options      temperature 0, a fixed seed, num_predict capped by chat length, num_ctx sized to the chat and rounded UP to a few fixed sizes.
  keep_alive   the model stays in memory between calls (no reload).
  messages     the system prompt comes first and is identical in every call, the chat comes last. Ollama can reuse the cached prompt prefix
               (the same slot is reused when the prefix matches), so only the chat is processed again.
Rounding num_ctx matters: a different num_ctx between two calls can make Ollama reload the model. run_batch sorts chats by context size to keep reloads to a minimum.

CLI (needs Ollama running):  python3 fast_infer.py teach_heldout.jsonl --model hermit-marks --workers 4"""
import argparse, json, math, statistics, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

try:
    from ._common import SYSTEM, format_chat, parse_answer, in_order, read_jsonl
except ImportError:
    from _common import SYSTEM, format_chat, parse_answer, in_order, read_jsonl

CTX_BUCKETS = (2048, 3072, 4096, 6144, 8192, 16384)
SEED = 7
CHARS_PER_TOKEN = 3.2                  # rough for English/ES/PL chat text; an ESTIMATE, check with prompt_eval_count from Ollama


def est_tokens(text: str) -> int:
    return int(math.ceil(len(text) / CHARS_PER_TOKEN))


def marks_schema(n: int) -> dict:
    """JSON schema for the marks answer of an n-message chat. T, I, E, B are 1..n or null; lists hold 1..n."""
    pos = {"type": ["integer", "null"], "minimum": 1, "maximum": n}
    lst = {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": n}, "maxItems": n}
    props = {"T": pos, "I": pos, "E": pos, "B": pos, "toxic": lst, "high_risk": lst, "de_escalation": lst, "I_more": lst, "E_more": lst}
    return {"type": "object", "properties": props, "required": ["T", "I", "E", "B", "toxic", "high_risk", "de_escalation"], "additionalProperties": False}


def num_predict_for(n: int) -> int:
    """Upper bound on the answer length in tokens. The fixed keys take about 45 tokens; each listed position about 3 (digits and a comma).
    Worst case five lists each name every message; the cap is a safety stop, not the usual length (usual answers are 40 to 80 tokens)."""
    return min(1024, 64 + 3 * 5 * n)


def num_ctx_for(system: str, chat: str, answer_tokens: int) -> int:
    need = est_tokens(system) + est_tokens(chat) + answer_tokens + 64        # 64: chat-template tokens
    for b in CTX_BUCKETS:
        if need <= b:
            return b
    return int(math.ceil(need / 4096) * 4096)


def build_request(model: str, messages: list[dict], system: str = SYSTEM, keep_alive: str = "30m", temperature: float = 0.0, seed: int = SEED,
                  use_schema: bool = True, top_p: float | None = None) -> dict:
    chat = format_chat(messages)
    npred = num_predict_for(len(messages))
    opts = {"temperature": temperature, "seed": seed, "num_predict": npred, "num_ctx": num_ctx_for(system, chat, npred)}
    if temperature == 0:
        opts["top_k"] = 1
    if top_p is not None:
        opts["top_p"] = top_p
    body = {"model": model, "stream": False, "keep_alive": keep_alive, "options": opts,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": chat}]}
    if use_schema:
        body["format"] = marks_schema(len(messages))
    return body


def shared_prefix_ok(requests: list[dict]) -> bool:
    """True when every request starts with the same system message (the cacheable prefix)."""
    first = [r["messages"][0] for r in requests]
    return all(m == first[0] for m in first)


def ollama_client(url: str = "http://127.0.0.1:11434", timeout: float = 300.0):
    """client(request_dict) -> the full Ollama /api/chat response dict (keeps the timing fields)."""
    def call(body: dict) -> dict:
        req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return call


def run_batch(client, chats: list[list[dict]], model: str, workers: int = 4, clock=time.perf_counter, **req_kw) -> list[dict]:
    """Asks the model for every chat. Chats are grouped by context size (fewer reloads), then run on a thread pool; results come back in input order.
    Each result: {"marks": parsed or None, "valid_json": bool, "in_order": bool, "latency_s", "eval_count", "eval_duration_ns", "prompt_eval_count", "error"}.
    Set OLLAMA_NUM_PARALLEL on the server to at least `workers`, or requests queue inside Ollama."""
    reqs = [build_request(model, c, **req_kw) for c in chats]
    order = sorted(range(len(chats)), key=lambda i: reqs[i]["options"]["num_ctx"])
    out: list = [None] * len(chats)

    def work(i):
        t0 = clock()
        try:
            resp = client(reqs[i])
            txt = (resp.get("message") or {}).get("content", "")
            marks = parse_answer(txt, len(chats[i]))
            r = {"marks": marks, "valid_json": marks is not None, "in_order": marks is not None and in_order(marks), "error": None,
                 "eval_count": resp.get("eval_count", 0), "eval_duration_ns": resp.get("eval_duration", 0), "prompt_eval_count": resp.get("prompt_eval_count", 0)}
        except Exception as e:                                                       # a failed call is an error row, never a crash
            r = {"marks": None, "valid_json": False, "in_order": False, "error": type(e).__name__, "eval_count": 0, "eval_duration_ns": 0, "prompt_eval_count": 0}
        r["latency_s"] = clock() - t0
        out[i] = r
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(work, order))
    return out


def percentile(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, int(math.ceil(q * len(s))) - 1)]


def benchmark(client, chats: list[list[dict]], model: str, workers: int = 1, clock=time.perf_counter, **req_kw) -> dict:
    """Latency and throughput. tokens_per_s counts generated tokens over the model's own generation time (Ollama's eval fields);
    chats_per_min is wall-clock for the whole batch, so it shows the gain from `workers`."""
    t0 = clock()
    rows = run_batch(client, chats, model, workers, clock, **req_kw)
    wall = max(clock() - t0, 1e-9)
    lat = [r["latency_s"] for r in rows]
    gen_tokens = sum(r["eval_count"] for r in rows)
    gen_s = sum(r["eval_duration_ns"] for r in rows) / 1e9
    n = len(rows)
    return {"model": model, "workers": workers, "chats": n, "wall_s": round(wall, 3), "chats_per_min": round(n / wall * 60, 2),
            "tokens_per_s": round(gen_tokens / gen_s, 2) if gen_s else None, "mean_answer_tokens": round(gen_tokens / n, 1) if n else 0,
            "latency_p50_s": round(statistics.median(lat), 3) if lat else 0.0, "latency_p95_s": round(percentile(lat, 0.95), 3),
            "invalid_json_rate": round(sum(not r["valid_json"] for r in rows) / n, 4) if n else 0.0,
            "bad_order_rate": round(sum(r["valid_json"] and not r["in_order"] for r in rows) / n, 4) if n else 0.0,
            "errors": sum(1 for r in rows if r["error"]), "rows": rows}


# ---- recommendations (documented, not run) ----------------------------------------------------------------------------
def server_env_recommendation(workers: int = 4) -> dict:
    """Environment variables for `ollama serve`. UNVERIFIED on this Mac; check `ollama serve --help` and the Ollama FAQ for your version."""
    return {"OLLAMA_NUM_PARALLEL": str(workers), "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_KEEP_ALIVE": "30m", "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}


def speculative_recommendation() -> dict:
    """Speculative decoding: a small draft model proposes tokens, the big model checks them in one pass. Answers stay the same; speed may rise.
    All flags below are UNVERIFIED here (no Mac, no GPU). Try them one at a time and compare with benchmark()."""
    return {
        "ollama": "As far as we know Ollama has no draft-model option. Check the release notes of your version. Until then, use grammar-constrained output (already in build_request) and prefix caching.",
        "mlx_lm": "mlx_lm.generate --model Qwen/Qwen2.5-14B-Instruct --draft-model Qwen/Qwen2.5-0.5B-Instruct --num-draft-tokens 3 --prompt-file chat.txt   (flags: check `mlx_lm.generate --help`)",
        "llama_cpp": "llama-server -m qwen2.5-14b-q4_k_m.gguf -md qwen2.5-0.5b-q8_0.gguf --draft-max 8 --draft-min 1   (flags: check `llama-server --help`)",
        "draft_choice": "Same family and tokenizer: Qwen2.5-0.5B or 1.5B for a 7B or 14B target. Better still: use the distilled 3B student (distill_small.py) as the draft.",
        "why_it_may_help": "The answer is short and highly structured JSON, so a small model often guesses the next tokens right. Gain is largest when the draft agrees with the big model.",
        "why_it_may_not": "Prefill of the long system prompt and the chat dominates short answers; speculative decoding only speeds the generation part. Measure before adopting.",
        "status": "unverified",
    }


QUANT_NOTES = [
    ("Q4_K_M", "Default for Ollama 7B/14B. Smallest of the good ones. Fastest on memory bandwidth. Small accuracy loss expected; measure it."),
    ("Q5_K_M", "About 20% larger and slower than Q4_K_M. Often closer to full precision. Try it if Q4_K_M loses accuracy on High Risk."),
    ("Q8_0", "Near lossless, about twice the size of Q4. A 14B at 8 bit needs about 16 GB and fits in 48 GB, but is slower per token."),
    ("mlx 4-bit", "mlx_lm.convert --quantize --q-bits 4 (group size 64). Native Apple path and fast, but outside Ollama; useful to test the speed ceiling."),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Benchmark the marks request on a held-out file (needs Ollama).")
    ap.add_argument("jsonl"); ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:11434"); ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    o = ap.parse_args(argv)
    seen = {}
    for r in read_jsonl(o.jsonl):
        seen.setdefault(r["id"], r["messages"])
    chats = list(seen.values())[: o.limit or None]
    res = benchmark(ollama_client(o.url), chats, o.model, o.workers)
    res.pop("rows")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
