# VideoPick Agent project report

## 1. Summary

VideoPick Agent is a web app for finding a YouTube video about something you want to learn. You type a request, such as “Go concurrency for beginners,” and the app recommends one video, shows how it scored, and lists up to two alternatives. LangGraph controls the search and ranking steps. LangChain handles calls to AI models when a provider is available. The app can still rank videos using YouTube information and keyword matching when model scoring is unavailable.

## 2. What has been set up

The project uses one repository for all its services.

| Folder or file | Role |
| --- | --- |
| `agent/` | Python, FastAPI, LangGraph, and LangChain run the search and ranking workflow. |
| `api/` | Node.js, Express, and TypeScript connect the website to the agent and write search history to MongoDB. |
| `web/` | React, Vite, and Tailwind provide the search box, recommendations, score breakdown, and run inspector. |
| `evals/` | An evaluation dataset and runner measure recommendation quality once expected results are labeled. |
| `jenkins/` and `Jenkinsfile` | Jenkins provides a repeatable pipeline for tests, builds, and optional live evaluation. |

Docker Compose can start MongoDB, the agent, the API, the website, and Jenkins with `docker compose up --build`.

| Service | Current local address or port |
| --- | --- |
| Website | `http://localhost:5173`. Port 5174 was used temporarily earlier. |
| API | `http://localhost:4001`. The API listens on port 4000 inside its container. |
| Agent | Port 8000 on the container network and `http://localhost:8000` on the host. |
| Jenkins | `http://localhost:8080` for the web interface. |
| MongoDB | Port 27017 on the container network, with no published host port. |

The **LangGraph run inspector** appears after a search. Select a step to see what happened, such as the query used, how many candidates passed the filters, and how many received a model score or used keyword matching. A cached result may show its original trace. Older cached results may have no recorded trace.

Automated tests cover provider failover, scoring and retry branches, and API validation. They use simulated dependencies and run without real API keys.

- LangSmith tracing is enabled for the running agent through `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT`. Each search that runs the graph can be recorded in the `videopick` project. A cached response can skip graph execution. [LangGraph tracing documentation](https://docs.langchain.com/langsmith/trace-with-langgraph)

## 3. Current status

A real YouTube search has worked from the local website through the API and agent with only YouTube access configured. The live result returned a recorded sequence of LangGraph steps. Local service health checks, search history persistence, the agent and API test suites, and the frontend lint and build have been verified.

The running service reports all model providers disabled, so the result shows **Fallback (no LLM)** and uses keyword relevance. That is an expected operating mode. Live model-based ranking, a completed Jenkins pipeline run, cloud hosting, and a public share link remain unverified.

LangSmith tracing has been verified. The `videopick` project contains at least one successful LangGraph run. LangSmith Studio requires a compatible Agent Server. The current Compose setup runs the VideoPick FastAPI service, so Studio is outside this setup. [LangSmith Studio documentation](https://docs.langchain.com/langsmith/studio)

## Observability

The built-in LangGraph run inspector appears in VideoPick after a search and shows which steps ran, how many videos passed the filters, and whether a model or keyword matching supplied relevance scores. LangSmith tracing provides a hosted dashboard for reviewing recorded searches and their execution details. When tracing is enabled, the agent sends trace data to LangSmith’s servers, which can include search inputs and workflow outputs. The in-app inspector shows the result’s recorded steps directly in VideoPick. [LangGraph tracing documentation](https://docs.langchain.com/langsmith/trace-with-langgraph)

## 4. How the best video is chosen

The agent requests up to 10 YouTube results per search phrase and removes duplicate video IDs. Videos must have a reported view count and run for at least two minutes. Missing likes and hidden subscriber counts do not exclude a video. The age filter excludes videos older than about 10 years (3,652.5 days), unless the query contains the word “history” or “classic.” If fewer than three candidates remain, LangGraph runs one broader search, combines the results, and filters again.

Every signal is scored from 0 to 1. The app multiplies each one by its weight and adds the contributions.

| Signal | Weight | How it affects ranking |
| --- | ---: | --- |
| Relevance | 30% | A model rates the match using YouTube metadata when a usable rating is available. Otherwise, the score is the share of distinct query words found in the title or description after removing a few common words. More overlap gives a higher score. |
| Recency | 15% | Newer videos score higher. The value falls steadily with age and reaches zero at about 10 years. |
| Like ratio | 20% | More likes per view raise the score. A 12% likes-to-views ratio earns full points for this signal. Higher ratios earn the same points. |
| Engagement | 15% | Higher view counts raise the score on a logarithmic scale, so extra views matter less at higher counts. About 10 million views earns full points. |
| Duration fit | 10% | Videos from 8 to 45 minutes earn full points. Shorter or longer eligible videos earn fewer points. |
| Channel signal | 10% | More public subscribers raise the score on a logarithmic scale. About 10 million subscribers earns full points. A missing or hidden count contributes zero. |

The highest total wins, and the next two, if available, become runner-ups. For an exact tie, the video ID that sorts first wins. If the top total is below `SCORE_THRESHOLD`, which defaults to **0.35 (35%)**, the app shows “No strong match found; this is the closest option.”

The agent uses YouTube metadata, including the title, description, public counts, date, and length. It does not watch the video, listen to it, or read its transcript.

## 5. Questions and answers

**Why does the badge say “Fallback (no LLM)”?**

The ranking step received no usable model relevance scores. The app used keyword overlap for relevance and calculated the other signals from YouTube metadata.

**Under what rules does the agent decide the best video?**

It first checks duration, publication age, and the presence of a view count, then ranks the eligible results by the six weighted signals above. The highest total wins, with a warning if that total falls below the configured threshold.

**Does the agent understand the video’s content?**

It can use the title and description to estimate what the video covers. It has no direct evidence about what is shown or said in the video itself.

**What happens when a Gemini, Groq, or NVIDIA key is added?**

The corresponding model identifier and enable setting must also be configured before the agent can use that provider. On a new search, a working provider can rewrite the query and rate candidate relevance. The ranking uses the same weights, with keyword relevance still available for candidates without a usable rating.

**Can the app be shared with someone far away? What is required?**

Yes, once the website and API have addresses the other person can reach, and the API can reach the agent and database on the hosting side. The current setup listens on local addresses, so sharing its local URL will not work. A public deployment also needs HTTPS and a decision about who should be allowed to use it.

**Does it cost money to run?**

The verified local setup makes no paid model calls and uses YouTube’s API within the available quota. Model providers may charge based on usage, and cloud hosting may incur charges for the server, storage, or network traffic. Check current provider pricing before enabling a paid service. [Amazon EC2 pricing](https://aws.amazon.com/ec2/pricing/)

**Why use AWS for hosting instead of Vercel alone?**

A single AWS EC2 virtual machine can run the existing Docker Compose services together, which is a close match to the local setup. Vercel can serve the website and supports Express and FastAPI as functions, but that route would use a different deployment setup and still need a separate MongoDB service. [Amazon EC2 overview](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html) · [Vercel Express](https://vercel.com/docs/frameworks/backend/express) · [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi)

## 6. What happens when LLM keys are added

- The default order is **Gemini → Groq → NVIDIA → OpenAI**. `PROVIDER_ORDER` can change it. A provider is skipped if its key or model identifier is empty, its enable setting is off, or it is cooling down. OpenAI is disabled by default.
- At the relevance step, the agent sends eligible candidates together in one batch per provider attempt. The expected response contains a list of video IDs, relevance ratings from 0 to 1, and short reasons. Only ratings that match eligible video IDs are used. Query rewriting and the optional final explanation are separate model calls.
- A rate-limit response (HTTP 429) or quota error makes the agent try the next provider. The cooldown is 60 seconds unless the error is recognized as a daily limit, in which case it lasts until midnight UTC. MongoDB stores the cooldown.
- `llm_used` becomes true when the agent gets at least one valid model relevance rating for an eligible candidate. If some candidates have no usable rating, they still use keyword matching.
- The UI shows a label such as **LLM: gemini** when model relevance was used. The label reports the provider that generated the final explanation when that model call succeeds. If the app uses its built-in explanation after model scoring, the label shows the last successful relevance provider. The run inspector’s scoring step shows which provider supplied the relevance ratings. The score breakdown and ranking weights are the same in both modes.

Add the chosen key and model identifier to the local `.env` file. For example, set `GEMINI_API_KEY` and `GEMINI_MODEL`, with `GEMINI_ENABLED` on. Use the corresponding `GROQ_API_KEY`, `GROQ_MODEL`, and `GROQ_ENABLED` or `NVIDIA_API_KEY`, `NVIDIA_MODEL`, and `NVIDIA_ENABLED` for those providers.

From the repository root, run `docker compose up -d agent`, then try a new search. Cached results keep their original scores, provider label, and trace until they expire. The cache lasts 24 hours.

## 7. Remaining work

- [ ] Add and verify one model provider with a new search.
- [ ] Push the local commits to GitHub. The repository owner runs the push.
- [ ] Run the Jenkins pipeline against the pushed code.
- [ ] Decide between one server for the Compose stack and a split deployment.
- [ ] Host the app, add HTTPS, and verify the shared link from another network.
- [ ] Decide whether to require login before sharing search history and model access.

## 8. Hosting notes

With a frontend-only deployment, Vercel serves the React site, while the Express API, Python agent, and MongoDB need hosting elsewhere. Vercel also supports deploying Express and FastAPI as functions, which is a different setup from the current Compose deployment. MongoDB still needs a separate database service in that design. [Vercel Vite](https://vercel.com/docs/frameworks/frontend/vite) · [Vercel Express](https://vercel.com/docs/frameworks/backend/express) · [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi)

A single AWS EC2 instance is the most direct option described here for reusing the existing Compose setup. The shared website and API would still need a public HTTPS entry point, because the current published ports are bound to local addresses. The database and Jenkins can remain private. This is a proposed hosting approach and has not been tested for this project. [Amazon EC2 overview](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html)

Plain HTTP does not encrypt traffic. VideoPick currently has no user login, and its search history is shared between visitors who can reach the app.
