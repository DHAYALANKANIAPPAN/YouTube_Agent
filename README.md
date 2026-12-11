# VideoPick Agent

Describe what you want to learn and get one YouTube recommendation, a score breakdown, a short explanation, and up to two alternatives. VideoPick uses the official YouTube Data API and can rank results without an LLM. Use the free quotas of your configured providers and leave OpenAI disabled to avoid paid model usage.

## Architecture

```mermaid
flowchart LR
    Web["React + Vite"] --> API["Express API"]
    API --> Agent["FastAPI + LangGraph"]
    API --> DB[("MongoDB")]
    Agent --> DB
    Agent --> YT["YouTube Data API v3"]
    Agent --> Models["Gemini → Groq → NVIDIA NIM → optional OpenAI"]
    CI["Jenkins"] --> Checks["Agent and API tests, web build, optional evals"]
```

The graph rewrites the query, fetches and filters candidates, broadens the search once when fewer than three survive, and ranks the videos. An LLM scores relevance in a single batch. The total combines relevance (30%), recency (15%), like ratio (20%), engagement (15%), duration fit (10%), and channel signal (10%). The UI shows each signal and the weighted total. A score below `SCORE_THRESHOLD` gets a weak-match warning.

## How failover works

Set `PROVIDER_ORDER` to control the order. Providers with missing credentials, missing model IDs, or an off switch are skipped. A transient timeout or server error gets one retry. Rate-limit, authentication, persistent transient, and quota failures move the request to the next provider. MongoDB stores cooldowns and daily call counts. The default cooldown is 60 seconds. Daily-quota errors cool down until midnight UTC.

If the agent cannot obtain relevance judgments, it ranks using query overlap and the same numeric signals. The UI labels the result **Fallback (no LLM)**. Search metadata and complete results are cached for 24 hours. A cached final result uses zero YouTube units and zero model calls.

## Quick start

Follow the [setup guide](SETUP.md) to get a YouTube key and configure optional LLM providers. From the repository root:

```sh
cp .env.example .env
# Edit .env with your configuration before starting the stack.
docker compose up --build
```

Open [VideoPick](http://localhost:5173). Health endpoints are available at [API health](http://localhost:4000/api/health) and [agent health](http://localhost:8000/health). The [Jenkins setup steps](SETUP.md#e-first-jenkins-setup) cover the manual pipeline.

## Testing

Run pytest in `agent/`, run `npm test` in `api/`, and run `npm run lint` and `npm run build` in `web/`. Automated tests mock external services and run without keys or MongoDB. See [exact commands](SETUP.md#f-run-tests-and-evals-locally).

## Evaluations

The [evaluation guide](evals/README.md) shows how to fill in the labels for the 15-query dataset and measure top-1 and top-3 hit rates, average total score, and model versus fallback usage.

## Design tradeoffs

- The score combines interpretable signals with model-judged or keyword relevance. A low subscriber count or a missing public count lowers the channel signal.
- Cache entries prioritize quota savings. A repeated query can show the same recommendation and provider badge for up to 24 hours.
- The showcase has shared search history and a service-wide daily allowance. The agent's in-process IP limit sees requests made through a single Express instance as coming from the same address. Use the supplied Compose configuration for a local demo.

## Known limitations

- V1 uses official YouTube metadata only. It has no transcript or playback analysis, and never uses unofficial data sources.
- Model availability, provider quotas, and free-tier terms change. Failover keeps the workflow running when models are unavailable.
- YouTube's default daily budget is 10,000 units. VideoPick also defaults to 10 uncached searches per UTC day. Both limits can affect live evaluations.

[License](LICENSE)
