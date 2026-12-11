# VideoPick evaluations

The dataset contains 15 test queries. Replace each `PLACEHOLDER_…` with one to three acceptable YouTube video IDs or exact channel display names. Use the part after `v=` in a YouTube watch URL for the video ID. Review each video before labeling it. A channel label matches any result from that channel.

Start the agent, then run from the repository root.

```sh
python3 evals/run_evals.py --url http://localhost:8000
```

The runner writes `evals/results.md`. Top-1 and top-3 rates cover successful queries with real labels. Placeholder-only rows still contribute to average score and LLM usage. Failures appear separately and make the command exit nonzero.

A cold run can use 15 new search slots. Set `DAILY_SEARCH_CAP=15` or higher in the root `.env` before starting the agent and allow for searches already made today. The runner honors the agent's minute rate limit once per query. Live evaluation uses YouTube and can consume model quota.
