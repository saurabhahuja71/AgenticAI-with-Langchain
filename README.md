# Enterprise Agentic AI with LangChain

A two-day workshop for people who can already write Python and want to learn how an AI agent is built, from a plain language model up to a customer-care agent with tools, memory, and controls you can review.

Duration: 16 hours, 2 days. The lessons in this repository are the course. The notebooks are the practice.

This is not the [RAG in Action](https://github.com/saurabhahuja71/RAG-in-Action) workshop and not the [MCP Masterclass](https://github.com/saurabhahuja71/MCP-Masterclass-Standardizing-Enterprise-AI-Ecosystem). Those courses go deep on retrieval and on the Model Context Protocol. This one teaches agents: when to use one, how a loop decides the next step, and how to keep that loop inside limits.

## Who this is for

You should be comfortable with Python, JSON, and the idea of calling an HTTP API. You do not need prior experience with LangChain, LangGraph, or agent frameworks. Day 1 builds the agent by hand so the frameworks on Day 2 have something to compare with.

## What you will be able to do

- Place a chatbot, a copilot, retrieval-augmented generation (RAG), a script, and an agent on one ladder, and choose among them.
- Count tokens, set temperature and top-p, and see why an agent fills a context window faster than a chat.
- Write prompts in layers, measure them, and force a structured answer.
- Build a ReAct loop: the model writes a thought and an action, your code runs the tool, and the observation goes back to the model.
- Define tools as contracts, measure which one the model selects, and add retrieval plus a guarded SQL tool.
- Rebuild that agent with LangChain and with Oracle WayFlow, and read the loop as a graph.
- Keep one conversation in a thread, and store only the facts you mean to remember across conversations.
- Bound the agent with retries, a fallback model, a circuit breaker, role-based tools, and a human approval before a refund.
- Serve the result as a small Streamlit chat and walk an architecture review with evidence from the lab.

## The story every lab uses

Acme's customer-care team answers the same questions all day. Where is my order? Can I still return this? The parcel is late — what do I get?

The facts live in three places:

- an orders database
- customer-care policy documents
- the SwiftShip carrier API

The model does not know any of that until your code shows it. "Today" inside the scenario is 14 December 2026. Sample orders use ids such as `AC-1042`.

## Start here

1. Read [docs/learning-path.md](docs/learning-path.md) for the sequence and the checkpoint after each lesson.
2. Set up Python and a model key with [docs/environment-setup.md](docs/environment-setup.md).
3. Read [docs/basics.md](docs/basics.md) before you open a notebook. It is the lesson. The notebooks are the exercises.
4. Run the labs in order. Each one assumes the previous idea.

| Day | Lesson | Practice |
| --- | --- | --- |
| 1 | [Introduction: the autonomy ladder](docs/basics.md#1-the-autonomy-ladder) | [Lab 1](labs/lab_1/Lab%201%20Explore%20an%20Agentic%20AI%20Playground.ipynb) |
| 1 | [Models, tokens, and inference](docs/basics.md#2-models-tokens-and-inference-controls) | [Lab 2](labs/lab_2/Lab%202%20Explore%20Models%20and%20Inference%20Controls.ipynb) |
| 1 | [Prompts you can test](docs/basics.md#3-prompts-you-can-test) | [Lab 3](labs/lab_3/Lab%203%20Design%20and%20Test%20Agent%20Prompts.ipynb) |
| 1 | [A ReAct agent by hand](docs/basics.md#4-a-react-agent-by-hand) | [Lab 4](labs/lab_4/Lab%204%20Build%20a%20ReAct-Based%20Intelligent%20Agent.ipynb) |
| 2 | [Tools the model can call](docs/basics.md#5-tools-the-model-can-call) | [Lab 5](labs/lab_5/Lab%205%20Build%20a%20Multi-Tool%20Intelligent%20Agent.ipynb) |
| 2 | [Frameworks that package the loop](docs/basics.md#6-frameworks-that-package-the-loop) | [Lab 6](labs/lab_6/Lab%206%20Build%20Your%20First%20Agent%20with%20LangChain%20or%20Wayflow.ipynb) |
| 2 | [Memory](docs/basics.md#7-memory) | [Lab 7](labs/lab_7/Lab%207%20Build%20a%20Stateful%20Customer%20Support%20Agent.ipynb) |
| 2 | [Reliability you can show a review board](docs/basics.md#8-reliability-you-can-show-a-review-board) | [Lab 8](labs/lab_8/Lab%208%20Build%20and%20Demonstrate%20a%20Reliable%20Intelligent%20Agent.ipynb) |

Session decks are the `Session 1` through `Session 8` PDFs in the repository root. The course outline is [Enterprise Agentic AI with LangChain.pdf](Enterprise%20Agentic%20AI%20with%20LangChain.pdf).

## Repository layout

```
.
├── README.md
├── docs/
│   ├── learning-path.md       # sequence, outcomes, checkpoints
│   ├── environment-setup.md   # Python, packages, model key
│   └── basics.md              # the lesson for both days
├── Enterprise Agentic AI with LangChain.pdf
├── Session 1 ... Session 8    # lecture decks
└── labs/
    ├── lab_1/ ... lab_8/      # notebooks and the Acme sample data
    ├── GenAIProperties.py     # reads the model settings
    ├── labui.py               # tables and notes inside the notebooks
    ├── requirements.txt
    ├── setup-course.sh
    └── genaiconfig.example.txt
```

## Credentials

Copy `labs/genaiconfig.example.txt` to `labs/genaiconfig.txt` and put in your own API key. That file is gitignored. Do not commit keys, SSH private keys, or tenancy passwords.

The sample policies and product manuals are fictional. Do not treat them as real customer-care rules.
