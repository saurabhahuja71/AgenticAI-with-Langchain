"""GenAIProperties — one configuration and client factory for every Agentic AI 2026 lab.

This file, labui.py and genaiconfig.txt live ONLY in the Day 1 labs folder. Lab 2 calls
register_shared_path() once, after which every notebook on the VM (any day, any folder) can
`from GenAIProperties import ...` and `from labui import ...`.

All chat models are reached through the OCI Generative AI OpenAI-compatible endpoint:
  * Responses API  (`client.responses.create`, LangChain `ChatOpenAI(use_responses_api=True)`)
  * Chat Completions for frameworks that only speak that API (LlamaIndex, CrewAI, AutoGen, ...)
Retrieval uses OCI vector stores (Files + Vector Stores APIs on the same endpoint, same API key):
  * build_vector_store() / search_vector_store() / get_retriever(), and the Responses `file_search` tool.
Where a framework needs raw embedding vectors (LlamaIndex, FAISS), a local sentence-transformers model
(all-MiniLM-L6-v2) is used. No OCI CLI configuration (~/.oci/config) and no database are needed.

Settings are read from genaiconfig.txt in the lab folder.
"""
import json as _json
import os as _os
import re as _re
from typing import Optional

_HERE = _os.path.dirname(_os.path.abspath(__file__))

# Keep TensorFlow out of the labs: transformers (used by sentence-transformers for local embeddings) imports
# TensorFlow when it is installed and prints oneDNN / CPU-feature banners. PyTorch is all the labs need.
for _k, _v in {"USE_TF": "0", "TRANSFORMERS_NO_TF": "1", "TF_CPP_MIN_LOG_LEVEL": "3",
               "TF_ENABLE_ONEDNN_OPTS": "0", "TOKENIZERS_PARALLELISM": "false"}.items():
    _os.environ.setdefault(_k, _v)

# macOS: PyTorch (sentence-transformers) and FAISS each ship their own OpenMP runtime. Loaded together they can
# deadlock — a FAISS cell that never finishes. One OpenMP thread and a tolerated duplicate runtime avoid it.
# Must run before torch/faiss are imported, which is why it lives here. Linux lab VMs are unaffected.
import sys as _sys
if _sys.platform == "darwin":
    _os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    _os.environ.setdefault("OMP_NUM_THREADS", "1")


def config_path() -> str:
    """Where genaiconfig.txt is read from: $GENAI_CONFIG, the current folder, then this module's folder."""
    for p in (_os.environ.get("GENAI_CONFIG"), _os.path.join(_os.getcwd(), "genaiconfig.txt"),
              _os.path.join(_HERE, "genaiconfig.txt")):
        if p and _os.path.exists(p):
            return p
    raise FileNotFoundError("genaiconfig.txt not found — keep it next to GenAIProperties.py (Day 1 labs folder).")


def register_shared_path() -> str:
    """Make this folder importable from every notebook on the machine (writes a .pth file once).
    Uses the user site-packages when Python reads it, otherwise the interpreter's own site-packages
    (virtual environments ignore the user site)."""
    import site, sys
    candidates = []
    if site.ENABLE_USER_SITE:
        candidates.append(site.getusersitepackages())
    candidates += [p for p in site.getsitepackages() if p.startswith(sys.prefix)]
    for target in candidates:
        try:
            _os.makedirs(target, exist_ok=True)
            pth = _os.path.join(target, "agentic_ai_2026.pth")
            with open(pth, "w") as f:
                f.write(_HERE + "\n")
            if _HERE not in sys.path:
                sys.path.append(_HERE)
            return pth
        except OSError:
            continue
    raise OSError("No writable site-packages found — set PYTHONPATH to " + _HERE)


# Settings that check_connection() may switch for the running session (also saved to genaiconfig.txt).
_SESSION = {}


class GenAIProperties:

    def __init__(self, path: Optional[str] = None):
        with open(path or config_path()) as f:
            js = _json.loads(f.read())
        self.base_url = (_SESSION.get("base_url") or js["base_url"]).rstrip("/")
        self.api_key = js["genai_api_key"]
        self.project_ocid = js.get("project_ocid", "")
        # send the project with chat calls? (true by default; check_connection() may turn it off)
        self.send_project = bool(_SESSION.get("send_project", js.get("send_project", True))) and bool(self.project_ocid)
        self.model_name = js["chat_model"]
        self.meta_model_name = js.get("meta_model", js["chat_model"])
        self.compartment_ocid = js.get("compartment_ocid", "")
        self.embedding_model = js.get("embedding_model", "cohere.embed-v4.0")
        self.agents_url_override = js.get("agents_url", "")
        self.vs_admin_override = js.get("vector_store_admin_url", "")
        self.local_embedding_model = js.get("local_embedding_model", "sentence-transformers/all-MiniLM-L6-v2")
        self.oci_endpoint = js.get("oci_endpoint", "")
        self.oci_profile = js.get("oci_profile", "DEFAULT")
        self.vector_store = js.get("vector_store_id", "")
        self.langchain_key = js.get("langchain_key", "")
        self.langchain_endpoint = js.get("langchain_endpoint", "https://api.smith.langchain.com")

    # -- getters kept for compatibility with earlier labs ----------------------------------------
    def getBaseURL(self):            return self.base_url
    def getAPIKey(self):             return self.api_key
    def getProjectOCID(self):        return self.project_ocid
    def getModelName(self):          return self.model_name
    def getMetaModelName(self):      return self.meta_model_name
    def getCompartment(self):        return self.compartment_ocid
    def getEmbeddingModelName(self): return self.embedding_model
    def getEndpoint(self):           return self.oci_endpoint
    def getVectorStoreId(self):      return self.vector_store
    def getLangChainKey(self):       return self.langchain_key
    def getlangChainEndpoint(self):  return self.langchain_endpoint

    def headers(self):
        # Accept-Encoding: without it httpx may negotiate zstd, and streamed zstd responses fail with
        # "DecodingError: cannot use a decompressobj multiple times" (seen with AgentExecutor streaming).
        h = {"Accept-Encoding": "gzip, deflate"}
        if self.send_project:
            h["opc-project-id"] = self.project_ocid
        return h

    def vector_store_admin_url(self) -> str:
        """Control-plane URL for creating / listing / deleting vector stores (override: "vector_store_admin_url")."""
        if self.vs_admin_override:
            return self.vs_admin_override.rstrip("/")
        m = _re.search(r"generativeai\.([a-z0-9-]+)\.oci\.oraclecloud\.com", self.base_url)
        return f"https://generativeai.{m.group(1)}.oci.oraclecloud.com/20231130/openai/v1" if m else self.base_url

    def agents_url(self) -> str:
        """Data-plane /openai/v1 URL for this region — Files, adding files to stores, search, Conversations.
        Set "agents_url" in genaiconfig.txt to override it (e.g. .../20231130/openai/v1)."""
        if self.agents_url_override:
            return self.agents_url_override.rstrip("/")
        m = _re.search(r"inference\.generativeai\.([a-z0-9-]+)\.oci\.oraclecloud\.com", self.base_url)
        return f"https://inference.generativeai.{m.group(1)}.oci.oraclecloud.com/openai/v1" if m else self.base_url


# ---------------------------------------------------------------------------------------------
# Client factories
# ---------------------------------------------------------------------------------------------
def get_client():
    """OpenAI SDK client for the OCI OpenAI-compatible endpoint (Responses API, Chat Completions)."""
    from openai import OpenAI
    p = GenAIProperties()
    c = OpenAI(base_url=p.base_url, api_key=p.api_key, project=p.project_ocid if p.send_project else None,
               default_headers=p.headers())
    c.responses.parse = _robust_parse(c.responses.parse)
    return c


def _robust_parse(parse, attempts: int = 3):
    """Wrap `client.responses.parse` for models that do not always honour a structured-output schema.

    Some OCI-hosted models (e.g. openai.gpt-oss-120b) occasionally answer in prose ("We will use the
    calculator tool.") instead of JSON, and Pydantic raises `ValidationError: Invalid JSON`. This wrapper
    retries, restating the exact JSON Schema in the instructions, and as a last resort extracts the first
    JSON object from the reply. The call signature and the returned object are unchanged.
    """
    from functools import wraps
    from pydantic import ValidationError

    @wraps(parse)
    def robust(*args, text_format=None, **kw):
        if text_format is None:
            return parse(*args, **kw)
        schema = _json.dumps(text_format.model_json_schema())
        reminder = ("\n\nReply with ONLY one JSON object that matches this JSON Schema — no prose, no markdown:\n"
                    + schema)
        last = None
        for attempt in range(attempts):
            call_kw = dict(kw)
            if attempt:
                call_kw["instructions"] = (kw.get("instructions") or "") + reminder
            try:
                r = parse(*args, text_format=text_format, **call_kw)
                if getattr(r, "output_parsed", None) is not None:
                    return r
                last = ValueError("the model returned no parsable output")
            except ValidationError as e:
                last = e
                m = _re.search(r"\{.*\}", str(e), _re.S)            # JSON embedded in surrounding prose?
                if m:
                    try:
                        obj = text_format.model_validate_json(m.group(0))
                        return _Parsed(obj)
                    except Exception:
                        pass
        raise last

    return robust


class _Parsed:
    """Minimal stand-in when the JSON had to be extracted from prose: exposes `output_parsed` and `output_text`."""
    def __init__(self, obj):
        self.output_parsed = obj
        self.output_text = obj.model_dump_json()


def _alt_base_url(url: str) -> Optional[str]:
    """The other documented OpenAI-compatible path for the same region (/20231130/actions/v1 <-> /openai/v1)."""
    if "/20231130/actions/v1" in url:
        return url.replace("/20231130/actions/v1", "/openai/v1")
    if url.endswith("/openai/v1"):
        return url[: -len("/openai/v1")] + "/20231130/actions/v1"
    return None


def check_connection(save: bool = True, verbose: bool = True) -> dict:
    """Prove the API key, region, endpoint and project work with ONE tiny request, before any lab code runs.

    If the configured endpoint is rejected (401/403/404), the other documented endpoint form and the
    with/without-project variants are tried. The first combination that works is used for this session and,
    with save=True, written to genaiconfig.txt so every later lab uses it too.
    Returns {"ok": bool, "base_url": ..., "send_project": ..., "tried": [...], "hint": ...}.
    """
    from openai import OpenAI, APIStatusError, APIConnectionError
    p = GenAIProperties()
    key = (p.api_key or "").strip()
    region = (_re.search(r"generativeai\.([a-z0-9-]+)\.oci", p.base_url) or [None, "?"])[1]

    # --- checks that need no network --------------------------------------------------------------
    problem = None
    if not key or key.lower().startswith(("your", "<", "sk-xxx")):
        problem = "genai_api_key in genaiconfig.txt is empty or still a placeholder."
    elif key.startswith("ocid1."):
        problem = ("genai_api_key holds the API key's OCID. Use one of its two SECRETS (key-one / key-two), "
                   "shown once when the key was created (they start with 'sk-').")
    elif key != p.api_key or any(c.isspace() for c in key):
        problem = "genai_api_key contains spaces or line breaks — paste the secret again on one line."
    stray = [v for v in ("OPENAI_ORG_ID", "OPENAI_ORGANIZATION", "OPENAI_PROJECT_ID") if _os.environ.get(v)]
    if problem:
        return _report(False, p, [], problem, verbose)

    # --- live probes: configured endpoint first, then the alternatives ------------------------------
    combos = [(p.base_url, p.send_project)]
    if p.project_ocid:
        combos.append((p.base_url, not p.send_project))
    alt = _alt_base_url(p.base_url)
    if alt:
        combos += [(alt, True), (alt, False)] if p.project_ocid else [(alt, False)]
    tried, codes = [], []
    for url, with_project in combos:
        headers = {"Accept-Encoding": "gzip, deflate"}
        if with_project:
            headers["opc-project-id"] = p.project_ocid
        c = OpenAI(base_url=url, api_key=key, project=p.project_ocid if with_project else None,
                   default_headers=headers, max_retries=0, timeout=60)
        try:
            c.responses.create(model=p.model_name, input="Reply with the single word OK.", max_output_tokens=64)
            status, msg = 200, "OK"
        except APIStatusError as e:
            status, msg = e.status_code, str(getattr(e, "message", e))[:160]
        except APIConnectionError as e:
            status, msg = 0, f"cannot reach {url.split('/')[2]} ({type(e).__name__})"
        tried.append({"endpoint": url, "project header": "yes" if with_project else "no", "status": status,
                      "result": msg})
        codes.append(status)
        if status == 200:
            changed = (url != p.base_url) or (with_project != p.send_project)
            _SESSION.update(base_url=url, send_project=with_project)
            hint = None
            if changed:
                hint = (f"The configured settings were rejected, but endpoint {url} "
                        f"{'with' if with_project else 'without'} the project header works — now used for this session.")
                if save:
                    _save_config(base_url=url, send_project=with_project)
                    hint += " genaiconfig.txt was updated, so later labs use it too."
            return _report(True, p, tried, hint, verbose)
        if status == 0:
            break                                         # network problem: the other variants will fail the same way

    # --- nothing worked: explain the most likely cause -------------------------------------------------
    if 0 in codes:
        hint = ("The endpoint cannot be reached from this machine — check the network / proxy / VPN, "
                "then run the cell again.")
    elif all(c == 401 for c in codes):
        hint = (f"OCI rejected the key on every endpoint (401). The key is fine as text, so check in the OCI Console → "
                f"Generative AI → API Keys: (1) the key was created in region {region} — keys only work in their own "
                f"region; (2) the secret you pasted (key-one or key-two) is ACTIVE and not expired; "
                f"(3) the IAM policy for API keys exists, e.g. allow any-user to use generative-ai-family in "
                f"compartment <name> where ALL {{request.principal.type='generativeaiapikey'}}.")
    elif 404 in codes or 403 in codes:
        hint = (f"The key is accepted but the request is not authorised or the resource is not found: check that model "
                f"'{p.model_name}' is available in {region}, that project_ocid belongs to {region}, and that the IAM policy "
                f"lets API keys use generative-ai-family in the key's compartment.")
    else:
        hint = "Unexpected response — see the 'result' column."
    if stray:
        hint += f" Also: environment variable(s) {', '.join(stray)} are set and are sent by the OpenAI SDK — unset them."
    return _report(False, p, tried, hint, verbose)


def _save_config(**changes):
    path = config_path()
    with open(path) as f:
        js = _json.load(f)
    js.update(changes)
    with open(path, "w") as f:
        _json.dump(js, f, indent=1)


def _report(ok, p, tried, hint, verbose):
    res = {"ok": ok, "base_url": _SESSION.get("base_url", p.base_url),
           "send_project": _SESSION.get("send_project", p.send_project), "tried": tried, "hint": hint}
    if verbose:
        try:
            from labui import table, note
            if tried:
                table(tried)
            note(("Connection OK — key, region, endpoint and project accepted." if ok else "Connection FAILED.")
                 + (f" {hint}" if hint else ""), "success" if ok and not hint else ("warn" if ok else "error"),
                 "✅" if ok else "🛑")
        except Exception:
            print("Connection OK" if ok else "Connection FAILED", "-", hint or "", *tried, sep="\n")
    return res


_OCIChat = None


def _chat_class():
    """ChatOpenAI that returns plain-string content for text answers (Responses API returns content blocks)."""
    global _OCIChat
    if _OCIChat is None:
        from langchain_openai import ChatOpenAI

        def _flatten(result, stop=None):
            for g in result.generations:
                c = g.message.content
                if isinstance(c, list):                # keep the text, drop reasoning/annotation blocks
                    g.message.content = c = "".join(b.get("text", "") for b in c
                                                    if isinstance(b, dict) and b.get("type", "text") == "text")
                if stop and isinstance(c, str):        # Responses API has no `stop`: apply it client-side
                    cut = min([i for i in (c.find(s) for s in stop) if i >= 0] or [len(c)])
                    g.message.content = c[:cut]
            return result

        class OCIChatOpenAI(ChatOpenAI):
            def get_num_tokens(self, text: str) -> int:
                try:                                    # tiktoken needs a one-off download
                    return super().get_num_tokens(text)
                except Exception:
                    return max(1, len(text) // 4)

            def get_num_tokens_from_messages(self, messages, *a, **k) -> int:
                try:
                    return super().get_num_tokens_from_messages(messages, *a, **k)
                except Exception:
                    return sum(max(1, len(str(m.content)) // 4) for m in messages)

            def _generate(self, messages, stop=None, run_manager=None, **k):
                if self._use_responses_api(k):
                    return _flatten(super()._generate(messages, None, run_manager, **k), stop)
                return _flatten(super()._generate(messages, stop, run_manager, **k))

            def _stream(self, messages, stop=None, run_manager=None, **k):
                if not self._use_responses_api(k):
                    yield from super()._stream(messages, stop, run_manager, **k)
                    return
                seen = ""
                for chunk in super()._stream(messages, None, run_manager, **k):
                    c = chunk.message.content
                    if isinstance(c, list):
                        chunk.message.content = c = "".join(b.get("text", "") for b in c
                                                            if isinstance(b, dict) and b.get("type", "text") == "text")
                    if stop and isinstance(c, str):
                        before = len(seen)
                        seen += c
                        cut = min([i for i in (seen.find(s) for s in stop) if i >= 0] or [-1])
                        if cut >= 0:
                            chunk.message.content = seen[before:cut] if cut > before else ""
                            yield chunk
                            return
                    yield chunk

            async def _agenerate(self, messages, stop=None, run_manager=None, **k):
                if self._use_responses_api(k):
                    return _flatten(await super()._agenerate(messages, None, run_manager, **k), stop)
                return _flatten(await super()._agenerate(messages, stop, run_manager, **k))

        _OCIChat = OCIChatOpenAI
    return _OCIChat


def get_llm(model: Optional[str] = None, temperature: float = 0, responses: bool = True, **kw):
    """LangChain chat model on OCI. responses=True uses the Responses API; False uses Chat Completions."""
    p = GenAIProperties()
    extra = {"use_responses_api": True} if responses else {}
    return _chat_class()(model=model or p.model_name, base_url=p.base_url, api_key=p.api_key,
                         temperature=temperature, default_headers=p.headers(), **extra, **kw)


def get_embeddings():
    """LangChain embeddings computed locally (sentence-transformers all-MiniLM-L6-v2, 384 dimensions).
    Used only where a framework needs raw vectors (e.g. FAISS); retrieval otherwise uses OCI vector stores."""
    import os
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    from langchain_huggingface import HuggingFaceEmbeddings
    p = GenAIProperties()
    return HuggingFaceEmbeddings(model_name=p.local_embedding_model, model_kwargs={"device": "cpu"},
                                 encode_kwargs={"normalize_embeddings": True})


def get_autogen_config(model: Optional[str] = None, temperature: float = 0, responses: bool = False,
                       cache_seed=None) -> dict:
    """AutoGen (ag2) llm_config for the OCI OpenAI-compatible endpoint.
    Chat Completions by default; responses=True switches to ag2's (stateful, experimental) Responses client."""
    p = GenAIProperties()
    entry = {"model": model or p.model_name, "base_url": p.base_url, "api_key": p.api_key,
             "default_headers": p.headers() or {}, "price": [0, 0]}   # price: silences ag2 cost warnings
    if p.project_ocid:
        entry["project"] = p.project_ocid
    if responses:
        entry["api_type"] = "responses"
    return {"config_list": [entry], "temperature": temperature, "cache_seed": cache_seed}


def get_crewai_llm(model: Optional[str] = None, temperature: float = 0, responses: bool = True, **kw):
    """CrewAI LLM on OCI through CrewAI's native OpenAI provider.
    responses=True uses the Responses API; False uses Chat Completions."""
    from crewai import LLM
    p = GenAIProperties()
    return LLM(model=model or p.model_name, provider="openai", base_url=p.base_url, api_key=p.api_key,
               project=p.project_ocid or None, default_headers=p.headers(), temperature=temperature,
               api="responses" if responses else "completions", **kw)


def get_llama_llm(model: Optional[str] = None, temperature: float = 0):
    """LlamaIndex LLM on OCI through the OpenAI-compatible Chat Completions API."""
    from llama_index.llms.openai_like import OpenAILike
    p = GenAIProperties()
    return OpenAILike(model=model or p.model_name, api_base=p.base_url, api_key=p.api_key,
                      temperature=temperature, is_chat_model=True, is_function_calling_model=True,
                      context_window=128000, default_headers=p.headers() or {})


def get_llama_embeddings():
    """LlamaIndex embeddings computed locally (sentence-transformers all-MiniLM-L6-v2)."""
    import os
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding
    return HuggingFaceEmbedding(model_name=GenAIProperties().local_embedding_model, device="cpu")


# ---------------------------------------------------------------------------------------------
# OCI vector store — ONE shared store for the whole class (vector_store_id in genaiconfig.txt)
#   Data plane    (inference.generativeai.<region>…/openai/v1): files, attaching files, search, file_search
#   Control plane (generativeai.<region>…/20231130/openai/v1): create / list / retrieve / delete stores
# Every file a participant adds carries attributes {"owner", "collection", "lab", "doc"} and every search
# filters on "owner", so participants only see their own chunks. Labs never create stores (tenancy limit).
# ---------------------------------------------------------------------------------------------
def _store_headers(p) -> dict:
    h = dict(p.headers() or {})
    if p.compartment_ocid and "<" not in p.compartment_ocid:
        h["opc-compartment-id"] = p.compartment_ocid
    return h


def get_agents_client():
    """OpenAI SDK client on the data plane (/openai/v1): Files, adding files to a store, search, Conversations."""
    from openai import OpenAI
    p = GenAIProperties()
    return OpenAI(base_url=p.agents_url(), api_key=p.api_key, project=p.project_ocid or None,
                  default_headers=_store_headers(p))


def get_store_admin_client():
    """OpenAI SDK client on the control plane: create, list, retrieve and delete vector stores (instructor tasks)."""
    from openai import OpenAI
    p = GenAIProperties()
    return OpenAI(base_url=p.vector_store_admin_url(), api_key=p.api_key, project=p.project_ocid or None,
                  default_headers=_store_headers(p))


def shared_store_id() -> str:
    """The class's shared vector store (vector_store_id in genaiconfig.txt)."""
    sid = GenAIProperties().getVectorStoreId()
    if not sid or "<" in sid:
        raise RuntimeError("Set vector_store_id in genaiconfig.txt to the class's shared OCI vector store.")
    return sid


# ---------------------------------------------------------------------------------------------
# Participant isolation — every participant shares one API key, project and vector store,
# so each machine gets its own random id, stored once in .lab_user_id next to genaiconfig.txt.
# ---------------------------------------------------------------------------------------------
_USER_ID = None


def user_id() -> str:
    """This participant's id: $LAB_USER_ID, else a uuid saved once in .lab_user_id next to genaiconfig.txt."""
    global _USER_ID
    if _USER_ID:
        return _USER_ID
    import uuid
    uid = _os.environ.get("LAB_USER_ID", "").strip()
    if not uid:
        try:
            folder = _os.path.dirname(config_path())
        except FileNotFoundError:
            folder = _HERE
        path = _os.path.join(folder, ".lab_user_id")
        if _os.path.exists(path):
            uid = open(path).read().strip()
        if not uid:
            uid = uuid.uuid4().hex[:12]
            try:
                with open(path, "w") as f:
                    f.write(uid + "\n")
            except OSError:
                pass
    _USER_ID = uid
    return uid


def scoped_name(name: str) -> str:
    """Name unique to this participant, e.g. 'lab14-notes' -> 'lab14-notes-3f2a9c1b7d04'."""
    uid = user_id()
    return name if name.endswith("-" + uid) else f"{name}-{uid}"


def owner_metadata(**extra) -> dict:
    """Metadata that tags a conversation (or any resource) with this participant's id."""
    return {"owner": user_id(), "course": "agentic-ai-2026", **extra}


def owner_attributes(collection: str, **extra) -> dict:
    """Attributes stored on a file in the shared store: who owns it and which collection it belongs to."""
    return {"owner": user_id(), "collection": collection, "lab": collection.split("-")[0], **extra}


def owner_filter(collection: Optional[str] = None, **extra) -> dict:
    """Search filter: only this participant's chunks (optionally one collection / any other attribute)."""
    conds = [{"type": "eq", "key": "owner", "value": user_id()}]
    if collection:
        conds.append({"type": "eq", "key": "collection", "value": collection})
    conds += [{"type": "eq", "key": k, "value": v} for k, v in extra.items()]
    return conds[0] if len(conds) == 1 else {"type": "and", "filters": conds}


def file_search_tool(collection: Optional[str] = None, **extra) -> dict:
    """Responses API file_search tool on the shared store, limited to this participant's files."""
    return {"type": "file_search", "vector_store_ids": [shared_store_id()],
            "filters": owner_filter(collection, **extra)}


PENDING = ("queued", "in_progress", "pending", "processing")   # OCI reports "queued" before "in_progress"
_VS_CACHE = ".oci_vector_stores.json"      # collection -> file ids this folder added (reuse + cleanup)
last_vector_store_error = None             # why the last build_vector_store() fell back to a local store
_LOCAL_STORES = {}                         # fallback in-memory stores: id -> (chunks, vectors, filenames)


def _vs_cache(update=None, remove=()) -> dict:
    import json, os
    data = {}
    if os.path.exists(_VS_CACHE):
        try:
            data = json.load(open(_VS_CACHE))
        except Exception:
            data = {}
    if update or remove:
        data.update(update or {})
        for k in remove:
            data.pop(k, None)
        with open(_VS_CACHE, "w") as f:
            json.dump(data, f, indent=2)
    return data


def remember_collection(collection: str, file_ids) -> None:
    """Record the files you added for a collection — lets a re-run reuse them and the cleanup cell find them."""
    old = [i for i in _vs_cache().get(collection, []) if isinstance(i, str)]
    _vs_cache({collection: old + [i for i in file_ids if i not in old]})


def find_collection(client, collection: str, n_files: int = 1) -> bool:
    """True if this folder already added `n_files` indexed files for the collection (so a re-run can skip it)."""
    ids = _vs_cache().get(collection) or []
    if not isinstance(ids, list) or len(ids) < n_files:
        return False
    try:
        return all(client.vector_stores.files.retrieve(vector_store_id=shared_store_id(), file_id=i).status
                   == "completed" for i in ids)
    except Exception:
        return False


def add_files(collection: str, paths, client=None, timeout: int = 300, **attributes) -> list:
    """Upload files and add them to the shared store, tagged with your id and the collection; wait until indexed."""
    import time
    client = client or get_agents_client()
    paths = [paths] if isinstance(paths, str) else list(paths)
    vs, ids = shared_store_id(), []
    for path in paths:
        name = _os.path.basename(path)
        with open(path, "rb") as f:
            fid = client.files.create(file=(f"{user_id()}-{name}", f.read()), purpose="assistants").id
        client.vector_stores.file_batches.create(vector_store_id=vs, file_ids=[fid],
                                                 attributes=owner_attributes(collection, doc=name, **attributes))
        ids.append(fid)
        remember_collection(collection, [fid])         # cleanup can find it even if indexing fails
    t0 = time.time()
    for fid in ids:
        while True:
            status = client.vector_stores.files.retrieve(vector_store_id=vs, file_id=fid).status
            if status not in PENDING or time.time() - t0 > timeout:
                break
            time.sleep(3)
        if status != "completed":
            raise RuntimeError(f"Indexing of {fid} ended with status {status!r}")
    remember_collection(collection, ids)
    return ids


def _build_local_store(name: str, paths) -> str:
    """Fallback: chunk the files and embed them locally with MiniLM (used only if the OCI API is unavailable)."""
    import numpy as np
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks, names = [], []
    for path in paths:
        for c in splitter.split_text(open(path, encoding="utf-8", errors="ignore").read()):
            chunks.append(c)
            names.append(_os.path.basename(path))
    vectors = np.array(get_embeddings().embed_documents(chunks)) if chunks else np.zeros((0, 384))
    sid = "local-" + name
    _LOCAL_STORES[sid] = (chunks, vectors, names)
    return sid


def build_local_store(name: str, paths) -> str:
    """Local MiniLM fallback store (id 'local-...'), searchable with search_vector_store()."""
    return _build_local_store(name, [paths] if isinstance(paths, str) else list(paths))


def build_vector_store(name: str, paths, client=None, reuse: bool = True, timeout: int = 300,
                       fallback: bool = True) -> str:
    """Add files to the class's shared OCI vector store as collection `name` (visible only to you) and wait
    until they are indexed. Returns the collection name, which search_vector_store()/get_retriever() take.
    If the OCI API is unavailable and fallback=True, builds a local MiniLM store instead (id 'local-...')."""
    client = client or get_agents_client()
    paths = [paths] if isinstance(paths, str) else list(paths)
    try:
        if not (reuse and find_collection(client, name, len(paths))):
            cleanup_vector_stores(name, client)        # drop a partial upload from an earlier run
            add_files(name, paths, client, timeout)
        return name
    except Exception as e:
        if not fallback:
            raise
        global last_vector_store_error
        last_vector_store_error = f"{type(e).__name__}: {str(e)[:300]}"
        msg = (f"OCI vector store unavailable — {last_vector_store_error}. "
               f"Using a local MiniLM store for '{name}' instead.")
        try:                                # shown even when the notebook filters warnings
            from labui import note
            note(msg, "warn", "⚠️")
        except Exception:
            print("⚠️ " + msg)
        return _build_local_store(name, paths)


def search_vector_store(collection: str, query: str, k: int = 4, client=None, filters=None) -> list:
    """Semantic search in your files in the shared store: [{'text', 'filename', 'score'}, ...] (no LLM call)."""
    if collection in _LOCAL_STORES:
        import numpy as np
        chunks, vectors, names = _LOCAL_STORES[collection]
        if not chunks:
            return []
        q = np.array(get_embeddings().embed_query(query))
        scores = vectors @ q
        return [{"text": chunks[i], "filename": names[i], "score": round(float(scores[i]), 3)}
                for i in np.argsort(-scores)[:k]]
    client = client or get_agents_client()
    res = client.vector_stores.search(vector_store_id=shared_store_id(), query=query, max_num_results=k,
                                      filters=filters or owner_filter(collection))
    hits, prefix = [], user_id() + "-"
    for r in res.data:
        text = "\n".join(c.text for c in (r.content or []) if getattr(c, "type", "text") == "text")
        fname = getattr(r, "filename", "") or ""
        hits.append({"text": text, "filename": fname[len(prefix):] if fname.startswith(prefix) else fname,
                     "score": round(float(r.score or 0), 3)})
    return hits


def cleanup_vector_stores(prefix: str, client=None, delete_files: bool = True) -> list:
    """Remove YOUR files whose collection starts with `prefix` (e.g. 'lab9-') from the shared store and delete
    the uploads. The shared store and other participants' files are never touched. One row per file."""
    client = client or get_agents_client()
    uid, rows, done = user_id(), [], set()
    targets = []                                          # (collection, file id)
    for coll, ids in _vs_cache().items():
        if coll.startswith(prefix) and isinstance(ids, list):
            targets += [(coll, i) for i in ids]
    try:                                                  # files added from another folder or an older kernel
        vs = shared_store_id()
        for f in client.vector_stores.files.list(vector_store_id=vs, limit=100):
            a = getattr(f, "attributes", None) or {}
            if a.get("owner") == uid and str(a.get("collection", "")).startswith(prefix):
                targets.append((a.get("collection"), f.id))
    except Exception:
        pass
    for sid in [k for k in _LOCAL_STORES if k.startswith("local-" + prefix)]:
        _LOCAL_STORES.pop(sid)
        rows.append({"resource": "local store", "collection": sid[6:], "id": sid, "status": "removed"})
    for coll, fid in targets:
        if fid in done:
            continue
        done.add(fid)
        status = []
        try:
            client.vector_stores.files.delete(vector_store_id=shared_store_id(), file_id=fid)
            status.append("removed from store")
        except Exception as e:
            status.append(f"not removed ({type(e).__name__})")
        if delete_files:
            try:
                client.files.delete(fid)
                status.append("file deleted")
            except Exception as e:
                status.append(f"file not deleted ({type(e).__name__})")
        rows.append({"resource": "file", "collection": coll, "id": fid, "status": ", ".join(status)})
    _vs_cache(remove=[c for c in _vs_cache() if c.startswith(prefix)])
    return rows


def get_retriever(collection: str, k: int = 4):
    """LangChain retriever over your files in the shared store — use it anywhere a retriever is expected."""
    from langchain_core.retrievers import BaseRetriever
    from langchain_core.documents import Document

    class OCIVectorStoreRetriever(BaseRetriever):
        collection: str
        k: int = 4

        def _get_relevant_documents(self, query, *, run_manager=None):
            return [Document(page_content=h["text"], metadata={"source": h["filename"], "score": h["score"]})
                    for h in search_vector_store(self.collection, query, self.k)]

    return OCIVectorStoreRetriever(collection=collection, k=k)


# ---------------------------------------------------------------------------------------------
# Shared helpers used by all labs
# ---------------------------------------------------------------------------------------------
_default_llm = None


def respond(prompt: str, instructions: Optional[str] = None, model: Optional[str] = None, **kw) -> str:
    """One Responses API call; returns the output text."""
    p = GenAIProperties()
    r = get_client().responses.create(model=model or p.model_name, input=prompt, instructions=instructions, **kw)
    return r.output_text


def text_of(msg) -> str:
    """Plain text of a LangChain message, whatever the content format."""
    c = getattr(msg, "content", msg)
    if isinstance(c, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)
    return str(c)


def ask_json(prompt: str, schema=None, default=None, system: Optional[str] = None, model=None):
    """Ask the LLM for JSON; validate with a Pydantic schema; return default on failure."""
    global _default_llm
    if model is None:
        if _default_llm is None:
            _default_llm = get_llm()
        model = _default_llm
    msgs = ([("system", system)] if system else []) + [("user", prompt + "\n\nReturn ONLY valid JSON, no prose.")]
    text = text_of(model.invoke(msgs))
    match = _re.search(r"\{.*\}|\[.*\]", text, _re.S)
    try:
        data = _json.loads(match.group(0))
        return schema.model_validate(data) if schema else data
    except Exception as e:  # invalid JSON or schema mismatch
        print(f"⚠️ ask_json fallback used ({type(e).__name__})")
        return default


def get_wayflow_llm(model: Optional[str] = None):
    """Oracle WayFlow LLM on the same OCI OpenAI-compatible endpoint, API key and project as every other lab.

    WayFlow's OpenAICompatibleModel posts to `base_url` as-is when it ends in /completions (it streams the
    Chat Completions call); the subclass adds the OCI project headers the plain model does not send.
    """
    from wayflowcore.models import OpenAICompatibleModel
    p = GenAIProperties()

    class OCIWayFlowModel(OpenAICompatibleModel):
        def _get_headers(self):
            h = super()._get_headers()
            if p.send_project:
                h["opc-project-id"] = p.project_ocid
                h["OpenAI-Project"] = p.project_ocid
            return h

    return OCIWayFlowModel(model_id=model or p.model_name, base_url=p.base_url + "/chat/completions",
                           api_key=p.api_key)
