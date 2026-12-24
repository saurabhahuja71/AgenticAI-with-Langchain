# Environment setup

The notebooks call a chat model through an OpenAI-compatible endpoint. In the workshop that endpoint is OCI Generative AI. Any endpoint that accepts the same chat-completions call works, as long as `labs/genaiconfig.txt` points at it.

You need Python 3.11, 3.12, or 3.13. LangChain 1.x does not support older Python. `labs/requirements.txt` is the full install: the OpenAI client for every lab, plus LangChain, LangGraph, WayFlow, FAISS, a local embedding model, and Streamlit for Day 2.

## 1. Create a virtual environment

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r labs/requirements.txt
python -m pip install jupyterlab
```

The first install downloads local embedding and reranker models later, when you run `labs/setup-course.sh` or when Lab 2 or Lab 5 imports them. That step needs a network connection once.

## 2. Add your model key

```bash
cp labs/genaiconfig.example.txt labs/genaiconfig.txt
```

Edit `labs/genaiconfig.txt`:

- `base_url` is the OpenAI-compatible root, without a trailing slash. The client calls `{base_url}/chat/completions`.
- `genai_api_key` is the secret key. On OCI it starts with `sk-`. An OCID is not the key.
- `chat_model` is the model id your key is allowed to call. It needs tool calling from Lab 5 onward.
- `meta_model` is the fallback chat model in Lab 8. Set it to a second model your key can call.
- Leave `langchain_key` and `vector_store_id` empty unless you turn on LangSmith tracing. The labs do not require them.

`labs/genaiconfig.txt` is listed in `.gitignore`. Do not commit it.

## 3. Check that the notebooks can import the helpers

The notebooks do `from GenAIProperties import ...` and `from labui import ...`. Those modules live in `labs/`. Start Jupyter with `labs/` on the Python path:

```bash
cd labs
export PYTHONPATH="$PWD:${PYTHONPATH:-}"
jupyter lab
```

Or run the workshop setup script, which installs requirements into the Python your Jupyter kernel uses and checks the imports:

```bash
cd labs
bash setup-course.sh
```

`bash setup-course.sh --check` only verifies. It installs nothing.

## 4. Open the labs in order

1. `labs/lab_1/Lab 1 Explore an Agentic AI Playground.ipynb`
2. `labs/lab_2/Lab 2 Explore Models and Inference Controls.ipynb`
3. `labs/lab_3/Lab 3 Design and Test Agent Prompts.ipynb`
4. `labs/lab_4/Lab 4 Build a ReAct-Based Intelligent Agent.ipynb`
5. `labs/lab_5/Lab 5 Build a Multi-Tool Intelligent Agent.ipynb`
6. `labs/lab_6/Lab 6 Build Your First Agent with LangChain or Wayflow.ipynb`
7. `labs/lab_7/Lab 7 Build a Stateful Customer Support Agent.ipynb`
8. `labs/lab_8/Lab 8 Build and Demonstrate a Reliable Intelligent Agent.ipynb`

Run the Part 1 setup cell before later parts. Labs 4 and 5 start a small local carrier API. If the port is already in use, run `stop_carrier_api()` or restart the kernel.

Lab 8 writes `care_app.py` in the notebook's working directory when you run the Streamlit section. That file is generated. It is listed in `.gitignore`.

## If a call is rejected

- **401 or 403 from the model:** the key is missing, expired, or not allowed to use `chat_model`.
- **404 or model not found:** `chat_model` or `base_url` does not match the region.
- **`ModuleNotFoundError: GenAIProperties`:** Jupyter was not started from `labs/`, or `PYTHONPATH` does not include that directory. Run `bash setup-course.sh` once.
- **`sqlite3.OperationalError: database is locked`:** another notebook still has `acme.db` open. Close it or restart that kernel.

A corporate web proxy can also block a notebook download and show `403 VirusFound` in Jupyter. That message comes from the proxy, not from the model. Opening Jupyter through an SSH tunnel to `127.0.0.1` avoids the proxy scan.
