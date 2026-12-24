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

Day 2 starts from the loop you wrote in Lab 4. The same Acme orders, policies, and SwiftShip API are still the source of truth.

### Session 5. Equipping agents with tools

**Learn:** Function calling returns structured tool calls. You validate them, run the function, and send the result back as a tool message. Descriptions decide which tool the model picks. Search, a sandboxed calculator, business functions, and external APIs are four different contracts. Retrieval and text-to-SQL are tools too, and SQL runs only behind controls in code.

**Practice:** [Lab 5 — Build a Multi-Tool Intelligent Agent](../labs/lab_5/Lab%205%20Build%20a%20Multi-Tool%20Intelligent%20Agent.ipynb) (about 55 minutes)

| Part | You do |
| --- | --- |
| 1 | Start the tool box and the slow SwiftShip API. |
| 2 | Define one tool by hand, then generate schemas from type hints. |
| 3 | Build hybrid search, a safe calculator, business functions, and a validating invoker. |
| 4 | Score tool selection. Replace the descriptions with "Gets data." and score it again. |
| 5 | Compose tools in `MultiToolAgent` and time independent calls run in parallel. |
| 6 | Index the owner's guides and add `run_sql` behind a read-only connection, an authorizer, masked columns, and limits. |

**Checkpoint:** You can point at a tool definition and say what the model is allowed to ask for, what your code will refuse, and which description would make the model pick the wrong tool.

Deck: [Session 5 Equipping Agents with Tools.pdf](../Session%205%20Equipping%20Agents%20with%20Tools.pdf)

### Session 6. Agent frameworks: LangChain and Oracle WayFlow

**Learn:** A framework gives you messages, tools, a runnable interface, and the loop. It does not decide which steps must stay deterministic. LangChain `create_agent` is a LangGraph. WayFlow gives you an Agent and a Flow you can export as Agent Spec. A RAG chain is a retriever, a prompt, a model, and the sources.

**Practice:** [Lab 6 — Build Your First Agent with LangChain or WayFlow](../labs/lab_6/Lab%206%20Build%20Your%20First%20Agent%20with%20LangChain%20or%20Wayflow.ipynb) (about 55 minutes)

| Part | You do |
| --- | --- |
| 1 | Point a LangChain chat model and a WayFlow model at the same endpoint. |
| 2 | Build messages, a prompt, an LCEL chain, structured output, and a RAG chain that returns sources. |
| 3 | Wrap `acme_tools` and run care-agent with `create_agent`. Read the run as a graph. |
| 4 | Build a WayFlow Agent and a triage Flow. Export the flow as Agent Spec. |
| 5 | Compare the abstractions and package `make_care_agent()` for either framework. |
| 6 | Build a LangGraph yourself: state, reducers, the tool loop, and a parallel branch. |

**Checkpoint:** Given a new requirement, you can say whether it should be a chain, an agent, a flow, a graph, or plain code, and you can show where `create_agent` loops.

Deck: [Session 6 Agent Frameworks - LangChain and Oracle Wayflow.pdf](../Session%206%20Agent%20Frameworks%20-%20LangChain%20and%20Oracle%20Wayflow.pdf)

### Session 7. Agent memory and stateful intelligence

**Learn:** The model forgets Priya on the next turn unless you put the thread back in the prompt. Short-term memory is a checkpointer keyed by thread. Long-term memory is a store you write on purpose: semantic facts and episodic case summaries. Trimming and summarisation keep the call inside the context window. Conversational RAG condenses a follow-up before it searches, and the RAG triad scores context, grounding, and the answer separately.

**Practice:** [Lab 7 — Build a Stateful Customer Support Agent](../labs/lab_7/Lab%207%20Build%20a%20Stateful%20Customer%20Support%20Agent.ipynb) (about 55 minutes)

| Part | You do |
| --- | --- |
| 1 | Run care-agent with no memory and watch the second turn fail. |
| 2 | Add a checkpointer, separate two customers by thread, and reopen the thread from SQLite. |
| 3 | Measure token growth. Trim what the model sees, then summarise the prefix. |
| 4 | Store semantic facts and an episodic case summary. Recall them on a later conversation. |
| 5 | Redact PII before it is stored, isolate namespaces, and delete a customer on request. |
| 6 | Build a condense → retrieve → answer-or-abstain graph and score it with the RAG triad. |

**Checkpoint:** You can say where this conversation lives, where a fact from last month lives, and what happens to a card number that Priya types into the chat.

Deck: [Session 7 Agent Memory and Stateful Intelligence.pdf](../Session%207%20Agent%20Memory%20and%20Stateful%20Intelligence.pdf)

### Session 8. Agent reliability and architecture patterns

**Learn:** Reliability is a set of controls around the agent, plus evidence that they work. Dependency, model, reasoning, and safety failures need different controls. Retries are for transient errors. A circuit breaker stops a dead dependency from being called on every turn. Roles, an approval interrupt, and a deterministic refund workflow keep the model away from the payment. Streamlit is only the last step: one thread per browser session, in front of the agent you already tested.

**Practice:** [Lab 8 — Build and Demonstrate a Reliable Intelligent Agent](../labs/lab_8/Lab%208%20Build%20and%20Demonstrate%20a%20Reliable%20Intelligent%20Agent.ipynb) (about 50 minutes)

| Part | You do |
| --- | --- |
| 1 | Assemble care-agent with its tools, its memory, and a recorder of every call. |
| 2 | Inject four failures: SwiftShip down, the model down, a runaway loop, and an unsafe refund. |
| 3 | Add transient retries, a fallback model, a circuit breaker, and an honest degraded answer. |
| 4 | Add call limits, role-based tools, a human approval interrupt, and a deterministic refund workflow. |
| 5 | Score the scenarios, write the reliability report, walk the architecture checklist, and serve `care_app.py`. |

**Checkpoint:** You can show a reviewer what happens when SwiftShip is down and who is allowed to approve a refund, using a trace from this lab rather than a promise in the prompt.

Deck: [Session 8 Agent Reliability and Architecture Patterns.pdf](../Session%208%20Agent%20Reliability%20and%20Architecture%20Patterns.pdf)

## How to know you finished the course

You can explain, without opening a notebook:

1. Why the model alone cannot see order `AC-1042`.
2. Why a five-step agent costs more tokens than one chat reply.
3. Why "answer in JSON" is weaker than a schema and a retry.
4. What your code does between a tool call and the tool message that goes back to the model.
5. When a script, a chain, a flow, or an agent is the better design.
6. Why model-written SQL needs a read-only connection and an authorizer, not only a careful prompt.
7. Where the current conversation is stored, and where a fact from an earlier case is stored.
8. Which failures you retry, which ones open the circuit breaker, and which ones wait for a person.
