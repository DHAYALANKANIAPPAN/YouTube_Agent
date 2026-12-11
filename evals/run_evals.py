"""Evaluate a running VideoPick Agent against labeled video IDs or channels."""

import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DIRECTORY = Path(__file__).resolve().parent


def search(url: str, query: str) -> dict:
    """Submit a query and honor one retry for the agent's minute rate limit."""
    request = Request(url.rstrip("/") + "/agent/search", method="POST",
                      data=json.dumps({"query": query}).encode(),
                      headers={"Content-Type": "application/json"})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=245) as response:
                return json.load(response)
        except HTTPError as error:
            delay = error.headers.get("Retry-After")
            if error.code == 429 and not attempt and delay and delay.isdigit():
                time.sleep(min(61, int(delay)) + 1)
                continue
            try:
                detail = json.load(error).get("detail", error.reason)
            except ValueError:
                detail = error.reason
            raise RuntimeError(f"HTTP {error.code}: {detail}") from None
    raise RuntimeError("Request attempts exhausted")


def evaluate(url: str, dataset: Path, output: Path) -> int:
    """Write metrics with clear denominators and report partial runs."""
    rows = json.loads(dataset.read_text())
    exact = top_three = labeled = scored = successful = llm = 0
    total = 0.0
    errors = []
    for row in rows:
        try:
            result = search(url, row["query"])
        except (RuntimeError, URLError, TimeoutError) as error:
            errors.append(f"- {row['query']}: {error}")
            continue
        successful += 1
        llm += bool(result["llm_used"])
        if result["scores"] is not None:
            total += result["scores"]["total"]
            scored += 1
        expected = {item.casefold().strip() for item in row["expected"] if not item.startswith("PLACEHOLDER_")}
        if expected:
            labeled += 1
            best = result["best_video"]
            videos = [best, *(item["video"] for item in result["runner_ups"])]
            hits = [bool(video and expected.intersection(
                {video["video_id"].casefold(), video["channel"].casefold()})) for video in videos]
            exact += hits[0]
            top_three += any(hits)

    def rate(count: int, denominator: int) -> str:
        return f"{count / denominator:.1%} ({count}/{denominator})" if denominator else "N/A"

    mean = f"{total / scored:.3f} ({scored} scored results)" if scored else "N/A"
    report = [
        "# VideoPick evaluation", "", f"- Completed queries: {successful}/{len(rows)}",
        f"- Top-1 hit rate: {rate(exact, labeled)}", f"- Top-3 hit rate: {rate(top_three, labeled)}",
        f"- Average total score: {mean}", f"- LLM: {rate(llm, successful)}",
        f"- Fallback: {rate(successful - llm, successful)}",
    ]
    if errors:
        report.extend(["", "## Failed queries", "", *errors])
    text = "\n".join(report) + "\n"
    output.write_text(text)
    print(text, end="")
    return bool(errors)


def main() -> int:
    """Parse evaluation arguments and run the selected dataset."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.getenv("EVAL_AGENT_URL") or "http://localhost:8000")
    parser.add_argument("--dataset", type=Path, default=DIRECTORY / "dataset.json")
    parser.add_argument("--output", type=Path, default=DIRECTORY / "results.md")
    args = parser.parse_args()
    return evaluate(args.url, args.dataset, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
