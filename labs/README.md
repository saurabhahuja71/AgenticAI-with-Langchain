# Labs

Practice for [Enterprise Agentic AI with LangChain](../README.md). Read the matching section of [docs/basics.md](../docs/basics.md) first.

| Lab | Notebook | Lesson |
| --- | --- | --- |
| 1 | [Explore an Agentic AI Playground](lab_1/Lab%201%20Explore%20an%20Agentic%20AI%20Playground.ipynb) | Chatbot, copilot, RAG, script, agent |
| 2 | [Explore Models and Inference Controls](lab_2/Lab%202%20Explore%20Models%20and%20Inference%20Controls.ipynb) | Tokens, context, temperature, model choice |
| 3 | [Design and Test Agent Prompts](lab_3/Lab%203%20Design%20and%20Test%20Agent%20Prompts.ipynb) | Examples, schemas, grounding, injection |
| 4 | [Build a ReAct-Based Intelligent Agent](lab_4/Lab%204%20Build%20a%20ReAct-Based%20Intelligent%20Agent.ipynb) | The loop, planning, retries, guards |

Each `lab_N/` folder also contains the Acme helpers (`acme_tools.py`, `agentkit.py`, `carrier_api.py`, `seed_acme.py`) and the fictional policies and manuals under `kb/`.

Shared files in this directory:

- `GenAIProperties.py` reads `genaiconfig.txt`
- `labui.py` formats notebook output
- `requirements.txt` and `setup-course.sh` install the workshop libraries
- `genaiconfig.example.txt` is the template. Copy it to `genaiconfig.txt` locally. Do not commit the copy that contains a key.

Setup steps are in [docs/environment-setup.md](../docs/environment-setup.md).
