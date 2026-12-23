# Learning path

Work in order. Each lesson introduces one idea. The matching notebook makes you measure it on Acme's customer-care data.

Read [basics.md](basics.md) for the explanation. Open the notebook only after that section makes sense. If a notebook cell fails, the Notes section at the bottom of that notebook is the troubleshooting list. Re-run the Part 1 setup cell after every kernel restart.

## Day 1 — foundations, models, prompts, and ReAct

### Session 1. Introduction to agentic AI

**Learn:** A language model is fluent. An agent is a model in a loop with tools. Chatbots, copilots, RAG, scripts, and agents sit on one ladder. More autonomy costs more calls, tokens, and time.

**Practice:** [Lab 1 — Explore an Agentic AI Playground](../labs/lab_1/Lab%201%20Explore%20an%20Agentic%20AI%20Playground.ipynb) (about 35 minutes)

| Part | You do |
| --- | --- |
| 1 | Ask the model where order `AC-1042` is, with no tools. Watch it refuse or invent an answer. |
| 2 | Answer the same question five ways: chatbot, copilot, RAG, a script, and an agent. Score them. |
| 3 | Read a trace and find reasoning, planning, action, and feedback. |
| 4 | Compare four patterns: router, tool-calling loop, plan-and-execute, reflection. |
| 5 | Use a rubric to choose an agent, RAG, or a script. |

**Checkpoint:** Given a new request, you can say which rung it needs and what that choice costs.

Deck: [Session 1 Introduction to Agentic AI.pdf](../Session%201%20Introduction%20to%20Agentic%20AI.pdf)

### Session 2. LLM and generative AI foundations

**Learn:** Tokens are the unit you pay for and the unit that fills the context window. Temperature, top-p, max tokens, and stop sequences change how usable an agent step is. Chat, embedding, and reranking models do different jobs.

**Practice:** [Lab 2 — Explore Models and Inference Controls](../labs/lab_2/Lab%202%20Explore%20Models%20and%20Inference%20Controls.ipynb) (about 35 minutes)

| Part | You do |
| --- | --- |
| 1 | Confirm which chat model your key can call. |
| 2 | Count tokens in a system prompt, tool schemas, and a customer question. Estimate how a loop grows. |
| 3 | Change temperature, top-p, and stop sequences and compare the outputs. |
| 4 | Use an embedding model and a reranker for retrieval, not for answering. |
| 5 | Name failure modes: invention, runaway length, ignored stop sequences. |

**Checkpoint:** You can point at a request and say which part is expensive, and which knob you would turn for a tool-calling step.

Deck: [Session 2 LLM and Generative AI Foundations.pdf](../Session%202%20LLM%20and%20Generative%20AI%20Foundations.pdf)

### Session 3. Prompt engineering for intelligent agents

**Learn:** Instructions are layered. Examples change accuracy and token cost. A schema plus a retry is stronger than asking the model to "reply in JSON". Context you put in the prompt is the only enterprise knowledge the model has on that call. Untrusted text in that context can try to override the instructions.

**Practice:** [Lab 3 — Design and Test Agent Prompts](../labs/lab_3/Lab%203%20Design%20and%20Test%20Agent%20Prompts.ipynb) (about 40 minutes)

| Part | You do |
| --- | --- |
| 1 | Score a loose prompt on a labelled set: accuracy, tokens, and time. |
| 2 | Compare layered instructions and zero-shot, one-shot, and few-shot triage. |
| 3 | Enforce a Pydantic schema. If the output is invalid, retry. |
| 4 | Ask the model to pick tools and compare three ways of packing context. |
| 5 | Ground an answer in a source, try a prompt-injection attack, and shrink a prompt that is more expensive than it needs to be. |

**Checkpoint:** You can change one sentence of a prompt, re-run the same questions, and say whether accuracy or cost moved.

Deck: [Session 3 Prompt Engineering for Intelligent Agents.pdf](../Session%203%20Prompt%20Engineering%20for%20Intelligent%20Agents.pdf)

### Session 4. Building AI agents with ReAct

**Learn:** ReAct (Yao et al., 2022) interleaves a thought and an action. Your program parses that text, runs one tool, and returns an observation. The model never executes the tool itself. Planning, retries, and loop guards are ordinary code around that loop.

**Practice:** [Lab 4 — Build a ReAct-Based Intelligent Agent](../labs/lab_4/Lab%204%20Build%20a%20ReAct-Based%20Intelligent%20Agent.ipynb) (about 40 minutes)

| Part | You do |
| --- | --- |
| 1 | Register Acme's tools and write the ReAct system prompt. |
| 2 | Parse one step. Reject text that is not a thought plus an action. |
| 3 | Run `react()` and read the trace: thought, action, input, observation, tokens in. |
| 4 | Plan first, then act, and re-plan when an observation changes the facts. |
| 5 | Retry only transient errors, degrade when SwiftShip is down, and stop repeated calls. |

**Checkpoint:** You can walk one customer question from the first thought to the final answer and show where your code, not the model, stopped the loop.

Deck: [Session 4 Building AI Agents with ReAct.pdf](../Session%204%20Building%20AI%20Agents%20with%20ReAct.pdf)

## Day 2 — tools, frameworks, memory, and reliability

Day 2 assumes the Day 1 loop. The course outline covers four more sessions. The notebooks for Labs 5–8 are not in this repository snapshot. The ideas are listed here so you know what the basics are preparing you for. `labs/requirements.txt` already names the libraries those labs import.

### Session 5. Equipping agents with tools

Function calling returns a structured tool call instead of text you have to parse. You add search, a calculator, business functions, a retrieval tool (loaders, splitters, embeddings, a vector store), and a text-to-SQL tool with safety checks.

Lab 5 in the full workshop: Build a Multi-Tool Intelligent Agent.

### Session 6. Agent frameworks: LangChain and Oracle WayFlow

You rebuild the same agent with LangChain `create_agent`, with a LangGraph built from state, nodes, and edges, and with Oracle WayFlow. RAG becomes a chain with a retriever and cited sources. The loop you wrote in Lab 4 is the thing these frameworks package.

Lab 6 in the full workshop: Build Your First Agent with LangChain or WayFlow.

### Session 7. Agent memory and stateful intelligence

A stateless agent forgets the customer on the next turn. Short-term memory is the conversation. Long-term memory is what you deliberately store and retrieve later. Conversational RAG is judged with the RAG triad: the question, the retrieved context, and the answer.

Lab 7 in the full workshop: Build a Stateful Customer Support Agent.

### Session 8. Agent reliability and architecture patterns

You name failure modes, add retries and graceful degradation, and decide which steps must stay deterministic. Role-based tool access and human approval sit in front of actions that move money or change an order. The course ends by serving the agent in a small Streamlit UI and reviewing the architecture.

Lab 8 in the full workshop: Build and Demonstrate a Reliable Intelligent Agent.

## How to know you learned the basics

You can explain, without opening a notebook:

1. Why the model alone cannot see order `AC-1042`.
2. Why a five-step agent costs more tokens than one chat reply.
3. Why "answer in JSON" is weaker than a schema and a retry.
4. What your code does between `Action` and `Observation`.
5. When a script or RAG is the better design.
