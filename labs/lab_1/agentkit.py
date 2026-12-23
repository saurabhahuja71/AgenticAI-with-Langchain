"""
agentkit — the small agent toolkit used by every lab in this course
====================================================================
You build each piece of this by hand in Labs 4 and 5; the other labs import it.

  short(text, n)                       one-line preview of long text
  count_tokens(text)                   token count (tiktoken o200k_base; falls back to ~4 chars per token)
  chat(client, model, messages, ...)   one Chat Completions call -> (text, usage, seconds)
  run_tool_agent(client, model, q)     the tool-calling loop (OpenAI Chat Completions format) over acme_tools
  start_carrier_api() / stop_carrier_api() / set_carrier_faults()    the local SwiftShip REST API
  show_service_log()                   the background services' output (lab_services.log)
  get_embedder() / cosine() / get_reranker()   local embedding and reranking models (sentence-transformers)

The care-agent's tools live in acme_tools.py; the sample data in acme.db (seed_acme.py) and kb/ (policies).
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import acme_tools as T

HERE = Path(__file__).resolve().parent
LOG = HERE / "lab_services.log"
ERRLOG = open(LOG, "a")


def short(text, n=160):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


# ── tokens ───────────────────────────────────────────────────────────────────────────────
_ENC = None


def count_tokens(text, encoding="o200k_base"):
    """Tokens in `text` with the o200k_base tokenizer (GPT-OSS family). Falls back to ~4 characters per token."""
    global _ENC
    if _ENC is None:
        try:
            import tiktoken
            _ENC = tiktoken.get_encoding(encoding)
        except Exception:                                  # tiktoken missing or its file cannot be downloaded
            _ENC = False
    return len(_ENC.encode(str(text))) if _ENC else max(1, len(str(text)) // 4)


def tokenize(text, encoding="o200k_base"):
    """The token pieces of `text` (list of strings), or [] if tiktoken is unavailable."""
    count_tokens("")
    return [_ENC.decode([t]) for t in _ENC.encode(str(text))] if _ENC else []


# ── one model call ───────────────────────────────────────────────────────────────────────
def chat(client, model, messages, temperature=0, max_tokens=800, **kw):
    """One Chat Completions call. Returns (text, usage dict, seconds)."""
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    t0 = time.perf_counter()
    r = client.chat.completions.create(model=model, messages=messages, temperature=temperature,
                                       max_tokens=max_tokens, **kw)
    secs = time.perf_counter() - t0
    u = getattr(r, "usage", None)
    usage = {"prompt_tokens": getattr(u, "prompt_tokens", None), "completion_tokens": getattr(u, "completion_tokens", None),
             "finish_reason": r.choices[0].finish_reason}
    return (r.choices[0].message.content or "").strip(), usage, round(secs, 2)


# ── the tool-calling loop ────────────────────────────────────────────────────────────────
SYSTEM = ("You are the Acme Customer Care assistant (care-agent). Use the tools for every fact about customers, orders, "
          "shipments, refunds and policies; never guess order numbers, dates or amounts. Use the calculator for arithmetic. "
          "If a tool returns an error, read the code and hint: retry once, try another tool, or explain the limitation. "
          "Never issue a refund the policies do not allow. Answer concisely and cite order numbers and policy citations "
          "such as POL-REF §2.")


def run_tool_agent(client, model, question, tools=None, system=SYSTEM, max_steps=8, parallel=True, approve=None,
                   temperature=0, history=None):
    """Answer `question` with a model that can call Acme tools (Chat Completions function calling).

    tools: list of functions from acme_tools (default: all). parallel=True runs one turn's tool calls concurrently.
    approve(name, args) -> bool is called before a write tool (human-in-the-loop); None = allow.
    Returns (answer, trace) where trace has one dict per tool call: step, tool, args, ok, ms, result.
    """
    fns = tools or T.TOOLS
    specs = [T.openai_tool(f) for f in fns]
    allowed = {f.__name__ for f in fns}
    messages = [{"role": "system", "content": system}] + list(history or []) + [{"role": "user", "content": question}]
    trace = []
    for step in range(1, max_steps + 1):
        resp = client.chat.completions.create(model=model, messages=messages, tools=specs, temperature=temperature,
                                              max_tokens=2000)
        msg = resp.choices[0].message
        calls = msg.tool_calls or []
        if not calls:
            return (msg.content or "").strip(), trace
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [{"id": c.id, "type": "function",
                                         "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                        for c in calls]})

        def run_one(c):
            t0 = time.perf_counter()
            try:
                args = json.loads(c.function.arguments or "{}")
            except json.JSONDecodeError:
                return c, {}, False, "INVALID_ARGUMENTS: arguments were not valid JSON.", 0
            name = c.function.name
            if name not in allowed:
                ok, text = False, f"UNKNOWN_TOOL: '{name}' is not available to this agent."
            elif approve and name in T.WRITE_TOOLS and not approve(name, args):
                ok, text = False, f"DENIED: a human reviewer did not approve {name}({json.dumps(args)})."
            else:
                ok, text = T.call_tool(name, args)
            return c, args, ok, text, round((time.perf_counter() - t0) * 1000)

        if parallel and len(calls) > 1:
            with ThreadPoolExecutor(max_workers=len(calls)) as ex:
                results = list(ex.map(run_one, calls))
        else:
            results = [run_one(c) for c in calls]
        for c, args, ok, text, ms in results:
            trace.append({"step": step, "tool": c.function.name, "args": args, "ok": ok, "ms": ms,
                          "result": short(text, 220)})
            messages.append({"role": "tool", "tool_call_id": c.id, "content": text})
    return "Stopped: step limit reached before a final answer.", trace


# ── the SwiftShip carrier REST API (a local stand-in for an external API) ────────────────
_API = {}


def start_carrier_api(port=8702, **env):
    """Start carrier_api.py in the background (idempotent). Returns its base URL.
    Keyword arguments become environment variables, e.g. CARRIER_API_LATENCY_MS=400."""
    import httpx
    url = f"http://127.0.0.1:{port}"
    try:
        if httpx.get(url + "/health", timeout=0.5).status_code == 200 and port in _API and not env:
            return url
    except httpx.HTTPError:
        pass
    stop_carrier_api(port)
    _API[port] = subprocess.Popen([sys.executable, str(HERE / "carrier_api.py")], stdout=ERRLOG, stderr=ERRLOG,
                                  env={**os.environ, "CARRIER_API_PORT": str(port),
                                       **{k: str(v) for k, v in env.items()}})
    for _ in range(50):
        try:
            if httpx.get(url + "/health", timeout=0.5).status_code == 200:
                T.CARRIER_URL = url
                return url
        except httpx.HTTPError:
            time.sleep(0.1)
    raise RuntimeError("SwiftShip API did not start — see show_service_log()")


def stop_carrier_api(port=8702):
    p = _API.pop(port, None)
    if p:
        p.terminate()
        p.wait(timeout=5)


def set_carrier_faults(port=8702, **faults):
    """Change fault injection while the API runs: latency_ms=, failure_rate= (0-1), outage= (True/False)."""
    import httpx
    return httpx.post(f"http://127.0.0.1:{port}/admin/faults", json=faults, timeout=2).json()["faults"]


def show_service_log(lines=30):
    ERRLOG.flush()
    print("".join(LOG.read_text().splitlines(True)[-lines:]) if LOG.exists() else "(no service log)")


# ── local embedding and reranking models ────────────────────────────────────────────────
_EMB, _RER = None, None


def get_embedder():
    """LangChain embeddings (sentence-transformers all-MiniLM-L6-v2, 384 dimensions, normalised), from GenAIProperties."""
    global _EMB
    if _EMB is None:
        from GenAIProperties import get_embeddings
        _EMB = get_embeddings()
    return _EMB


def load_manuals(path="kb/manuals"):
    """Acme's product owner's guides as LangChain Documents, with metadata source and product (Lab 5, Part 6)."""
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    docs = DirectoryLoader(path, glob="*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"}).load()
    for d in docs:
        d.metadata["product"] = d.page_content.splitlines()[0].lstrip("# ").split(" — ")[0]
    return docs


def split_manuals(docs, chunk_size=600, chunk_overlap=80):
    """Heading-aware chunks: split on # / ## headings, then by size with overlap (Lab 5, Part 6)."""
    from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
    by_heading = MarkdownHeaderTextSplitter(headers_to_split_on=[("#", "title"), ("##", "section")], strip_headers=False)
    by_size = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    out = []
    for d in docs:
        for sec in by_heading.split_text(d.page_content):
            sec.metadata = {**d.metadata, **sec.metadata}
            out += by_size.split_documents([sec])
    return out


def build_manual_store(path="kb/manuals", chunk_size=600, chunk_overlap=80):
    """The FAISS vector store over the owner's guides that Lab 5 builds step by step. Returns (store, chunks)."""
    import warnings
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    from langchain_community.vectorstores import FAISS
    from langchain_community.vectorstores.utils import DistanceStrategy
    chunks = split_manuals(load_manuals(path), chunk_size, chunk_overlap)
    # normalised embeddings + inner product = cosine similarity: similarity_search_with_score() returns -1..1, higher = closer
    return FAISS.from_documents(chunks, get_embedder(), distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT), chunks


def cite(doc):
    """'Barista One Coffee Machine §5' for a manual chunk."""
    return f"{doc.metadata.get('product', doc.metadata.get('source', '?'))} §{doc.metadata.get('section', '').split('.')[0]}"


def cosine(a, b):
    import math
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1)


def get_reranker(model="cross-encoder/ms-marco-MiniLM-L-6-v2"):
    """A cross-encoder reranker: rerank(query, texts) -> list of scores (higher = more relevant)."""
    global _RER
    if _RER is None:
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        from sentence_transformers import CrossEncoder
        _RER = CrossEncoder(model, device="cpu")
    return lambda query, texts: [float(s) for s in _RER.predict([(query, t) for t in texts])]
