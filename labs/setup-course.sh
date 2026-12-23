#!/usr/bin/env bash
# =====================================================================================
#  Enterprise Agentic AI with LangChain — one-time lab environment setup
# -------------------------------------------------------------------------------------
#  * Detects the Python that your Jupyter kernel uses (falls back to pyenv / python3)
#  * Checks it is a supported version (3.11 - 3.13; LangChain 1.x needs 3.11+)
#  * Installs every library used by the Day 1 and Day 2 labs (requirements.txt)
#    - CPU-only PyTorch on machines without an NVIDIA GPU (saves ~3 GB)
#  * Registers this folder so `import GenAIProperties` / `import labui` work from any lab
#  * Pre-downloads the local models: all-MiniLM-L6-v2 embeddings, ms-marco reranker, o200k tokenizer
#  * Verifies the imports and reports anything missing
#
#  Usage (on the lab VM, from the Day 1 labs folder):
#      bash setup-course.sh               # auto-detect Python
#      PY=/path/to/python bash setup-course.sh   # force a specific interpreter
#      bash setup-course.sh --check       # only verify, install nothing
# =====================================================================================
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQ="$HERE/requirements.txt"
MIN_MINOR=11; MAX_MINOR=13            # supported: Python 3.11 - 3.13
CHECK_ONLY=0; [ "${1:-}" = "--check" ] && CHECK_ONLY=1

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m  ✔\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m  !\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m  ✘ %s\033[0m\n' "$*"; exit 1; }

# -------------------------------------------------------------------------------------
# 1. Find the Python interpreter
# -------------------------------------------------------------------------------------
py_version() { "$1" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null; }
py_supported() {
  "$1" -c "import sys; sys.exit(0 if sys.version_info[0]==3 and $MIN_MINOR<=sys.version_info[1]<=$MAX_MINOR else 1)" 2>/dev/null
}

# a) Python of the default Jupyter kernel ("python3" kernelspec), if Jupyter is installed
kernel_python() {
  local jup kpy jpy
  jup=$(command -v jupyter || ls "$HOME/.local/bin/jupyter" 2>/dev/null) || return 1
  [ -n "$jup" ] || return 1
  # the interpreter that runs Jupyter itself (shebang of the jupyter script)
  jpy=$(head -1 "$jup" | sed -n 's/^#! *//p' | awk '{print $1}')
  [ -x "$jpy" ] || jpy=""
  kpy=$("${jpy:-python3}" - <<'PY' 2>/dev/null
import json, subprocess, sys, shutil
try:
    out = subprocess.run([sys.executable, "-m", "jupyter", "kernelspec", "list", "--json"],
                         capture_output=True, text=True, timeout=30).stdout
    spec = json.loads(out)["kernelspecs"].get("python3")
    exe = spec["spec"]["argv"][0] if spec else ""
    # a relative "python" in the kernelspec means "the Python that runs Jupyter"
    print(sys.executable if exe in ("python", "python3", "") else (shutil.which(exe) or exe))
except Exception:
    pass
PY
)
  [ -n "$kpy" ] && [ -x "$kpy" ] && echo "$kpy"
}

detect_python() {
  local c
  # explicit override wins
  if [ -n "${PY:-}" ]; then echo "$PY"; return; fi
  # active virtual environment / conda env
  for c in "${VIRTUAL_ENV:-}/bin/python" "${CONDA_PREFIX:-}/bin/python"; do
    [ -x "$c" ] && [ "$c" != "/bin/python" ] && { echo "$c"; return; }
  done
  # the Jupyter kernel's Python
  c=$(kernel_python) && [ -n "$c" ] && { echo "$c"; return; }
  # pyenv global version (the lab VM image uses pyenv)
  if command -v pyenv >/dev/null 2>&1; then
    c=$(pyenv which python 2>/dev/null) && [ -x "$c" ] && { echo "$c"; return; }
  fi
  c=$(ls -d "$HOME"/.pyenv/versions/3.1[0-3]*/bin/python 2>/dev/null | sort -V | tail -1)
  [ -n "$c" ] && { echo "$c"; return; }
  # default python3 / python on PATH
  for c in python3 python; do command -v "$c" >/dev/null 2>&1 && { command -v "$c"; return; }; done
}

say "Detecting Python"
PY=$(detect_python) || true
[ -n "${PY:-}" ] && [ -x "$PY" ] || die "No Python found. Install Python 3.12 (e.g. 'pyenv install 3.12') and re-run."
PYV=$(py_version "$PY")

if ! py_supported "$PY"; then
  warn "$PY is Python $PYV — the labs need 3.$MIN_MINOR to 3.$MAX_MINOR. Looking for another interpreter ..."
  ALT=""
  for c in $(ls -d "$HOME"/.pyenv/versions/3.1[0-3]*/bin/python 2>/dev/null | sort -rV) \
           $(for m in $(seq $MAX_MINOR -1 $MIN_MINOR); do command -v "python3.$m"; done); do
    py_supported "$c" && { ALT="$c"; break; }
  done
  [ -n "$ALT" ] || die "No supported Python found. Install one (e.g. 'pyenv install 3.12 && pyenv global 3.12') and re-run."
  PY="$ALT"; PYV=$(py_version "$PY")
  warn "Using $PY instead. Make sure your Jupyter kernel uses this Python too (see the note at the end)."
fi
ok "Python $PYV  →  $PY"

IN_VENV=$("$PY" -c 'import sys; print(int(sys.prefix != sys.base_prefix))')
KERNEL_PY=$(kernel_python || true)

# -------------------------------------------------------------------------------------
# 2. Install the packages
# -------------------------------------------------------------------------------------
if [ "$CHECK_ONLY" = 0 ]; then
  [ -f "$REQ" ] || die "requirements.txt not found next to this script ($REQ)."

  "$PY" -m pip --version >/dev/null 2>&1 || { say "Bootstrapping pip"; "$PY" -m ensurepip --upgrade || die "pip is not available for $PY."; }

  # where pip may write: a venv / pyenv / conda Python is writable; a system Python gets --user
  PIP_FLAGS=(--no-cache-dir --disable-pip-version-check)
  SITE_WRITABLE=$("$PY" -c 'import os, sysconfig; print(int(os.access(sysconfig.get_paths()["purelib"], os.W_OK)))')
  if [ "$IN_VENV" = 0 ] && [ "$SITE_WRITABLE" = 0 ]; then
    PIP_FLAGS+=(--user)
    "$PY" -c 'import sysconfig, os, sys; sys.exit(0 if os.path.exists(os.path.join(sysconfig.get_paths()["stdlib"], "EXTERNALLY-MANAGED")) else 1)' \
      && PIP_FLAGS+=(--break-system-packages)
    warn "System Python detected: installing into your user site-packages (--user)."
  fi

  say "Upgrading pip, setuptools and wheel"
  "$PY" -m pip install -q "${PIP_FLAGS[@]}" --upgrade pip setuptools wheel || warn "pip upgrade failed (continuing)."

  # older packages from the original VM image that conflict with the upgraded stack
  "$PY" -m pip uninstall -y -q pyautogen autogen langchain-cohere langchainhub langchain-qdrant \
        llama-index-embeddings-oci-genai pandas-profiling >/dev/null 2>&1 || true

  # CPU-only PyTorch (sentence-transformers needs torch; the default Linux wheel bundles ~3 GB of CUDA)
  if "$PY" -c 'import torch' >/dev/null 2>&1; then
    ok "PyTorch already installed ($("$PY" -c 'import torch; print(torch.__version__)'))"
  elif [ "$(uname -s)" = "Linux" ] && ! command -v nvidia-smi >/dev/null 2>&1; then
    say "Installing CPU-only PyTorch"
    "$PY" -m pip install -q "${PIP_FLAGS[@]}" torch --index-url https://download.pytorch.org/whl/cpu \
      || warn "CPU wheel failed — torch will come from PyPI with the other packages."
  fi

  say "Installing the course libraries (this takes a few minutes)"
  "$PY" -m pip install "${PIP_FLAGS[@]}" -r "$REQ" || die "pip install failed — scroll up for the first error."
  ok "Packages installed"
fi

# -------------------------------------------------------------------------------------
# 3. Register the shared toolkit, cache the embedding model, verify imports
# -------------------------------------------------------------------------------------
if [ "$CHECK_ONLY" = 0 ]; then
say "Registering the shared lab toolkit"
( cd "$HERE" && "$PY" -c 'from GenAIProperties import register_shared_path; print("  ✔ importable from any folder via", register_shared_path())' ) \
  || warn "Could not register GenAIProperties (is GenAIProperties.py next to this script?)."
fi

if [ "$CHECK_ONLY" = 0 ]; then
say "Caching the local models (embeddings, reranker, tokenizer)"
( cd "$HERE" && HF_HUB_DISABLE_PROGRESS_BARS=1 TOKENIZERS_PARALLELISM=false "$PY" - <<'PY' 2>/dev/null
import warnings; warnings.filterwarnings("ignore")
try:
    from sentence_transformers import SentenceTransformer, CrossEncoder
    SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", device="cpu")
    print("  \u2714 all-MiniLM-L6-v2 and ms-marco-MiniLM-L-6-v2 cached")
except Exception as e:
    print("  ! local models not cached yet (" + type(e).__name__ + ") - they download on first use")
try:
    import tiktoken; tiktoken.get_encoding("o200k_base"); print("  \u2714 o200k_base tokenizer cached")
except Exception as e:
    print("  ! tokenizer not cached (" + type(e).__name__ + ") - Lab 2 falls back to ~4 characters per token")
PY
) || warn "Model caching skipped."
fi

say "Verifying imports"
( cd "$HERE" && "$PY" - <<'PY'
import importlib, io, sys, warnings, logging, contextlib
from importlib import metadata
warnings.filterwarnings("ignore"); logging.disable(logging.WARNING)
mods = [  # (import name, pip distribution, used in)
    ("openai", "openai", "all labs"), ("pydantic", "pydantic", "all labs"),
    ("GenAIProperties", None, "all labs"), ("labui", None, "all labs"),
    ("httpx", "httpx", "all labs (SwiftShip API)"), ("nest_asyncio", "nest_asyncio", "all labs"),
    ("tiktoken", "tiktoken", "Lab 2"), ("langchain", "langchain", "Labs 6-8"),
    ("langchain_openai", "langchain-openai", "Labs 6-8"), ("langgraph", "langgraph", "Labs 6-8"),
    ("langgraph.checkpoint.sqlite", "langgraph-checkpoint-sqlite", "Lab 7"),
    ("wayflowcore", "wayflowcore", "Lab 6 (Oracle WayFlow)"),
    ("sentence_transformers", "sentence-transformers", "Labs 2, 5, 7"),
    ("langchain_huggingface", "langchain-huggingface", "Labs 2, 5, 7"), ("matplotlib", "matplotlib", "Labs 2, 8"),
]
bad = []
for name, dist, where in mods:
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            importlib.import_module(name)
        try: v = metadata.version(dist) if dist else "course kit"
        except Exception: v = ""
        print(f"  \u2714 {name:30} {v:14} {where}")
    except Exception as e:
        bad.append(name); print(f"  \u2718 {name:30} {'MISSING':14} {where}  ({type(e).__name__}: {str(e)[:60]})")
print()
print("  All course libraries import correctly." if not bad else f"  {len(bad)} problem(s): {', '.join(bad)} - re-run: bash setup-course.sh")
sys.exit(1 if bad else 0)
PY
)
VERIFY=$?

# -------------------------------------------------------------------------------------
# 4. Notes
# -------------------------------------------------------------------------------------
[ -f "$HERE/genaiconfig.txt" ] || warn "genaiconfig.txt is missing — your instructor provides it (API key, project OCID, models)."

if [ -n "$KERNEL_PY" ] && [ "$("$KERNEL_PY" -c 'import sys;print(sys.prefix)' 2>/dev/null)" != "$("$PY" -c 'import sys;print(sys.prefix)')" ]; then
  warn "Your Jupyter 'python3' kernel runs $KERNEL_PY, but packages went into $PY."
  warn "Register this Python as a kernel and pick it in JupyterLab:"
  warn "   $PY -m ipykernel install --user --name agenticai --display-name 'Python (Enterprise Agentic AI)'"
fi

echo
[ "$VERIFY" = 0 ] && say "Lab environment ready — Python $PYV ($PY). Restart any running Jupyter kernels." \
                  || die "Setup finished with errors (see the ✘ lines above)."
