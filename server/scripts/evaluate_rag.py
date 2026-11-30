"""Run a small labelled RAG evaluation set against a running local/API deployment.

Dataset: one JSON object per line with question, expected_answer, expected_source.
Example: python scripts/evaluate_rag.py --dataset evaluation_dataset.jsonl
"""
import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from app.evaluation import EvaluationCase, RAGEvaluator


def request_json(api_url, path, payload):
    request = urllib.request.Request(
        f"{api_url.rstrip('/')}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"API returned HTTP {exc.code}: {error_body}"
        ) from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Onboarding Buddy RAG responses")
    parser.add_argument("--dataset", default="evaluation_dataset.jsonl")
    parser.add_argument("--api-url", default=os.getenv("API_BASE_URL", "http://localhost:8080"))
    args = parser.parse_args()

    cases = []
    for line_number, line in enumerate(Path(args.dataset).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            item = json.loads(line)
            cases.append(EvaluationCase(
                question=item["question"],
                expected_answer=item["expected_answer"],
                expected_source=item.get("expected_source"),
            ))
        except (json.JSONDecodeError, KeyError) as exc:
            raise ValueError(f"Invalid evaluation data on line {line_number}: {exc}") from exc

    evaluator = RAGEvaluator()
    results = []
    for index, case in enumerate(cases, 1):
        conversation = request_json(args.api_url, "/conversations", {"convo_name": f"RAG evaluation {index}"})
        conversation_id = conversation["id"]
        try:
            response = request_json(
                args.api_url,
                f"/conversations/{conversation_id}/messages",
                {"content": case.question},
            )
            results.append(evaluator.evaluate_case(case, response))
        finally:
            delete_request = urllib.request.Request(
                f"{args.api_url.rstrip('/')}/conversations/{conversation_id}", method="DELETE"
            )
            try:
                urllib.request.urlopen(delete_request, timeout=30).close()
            except urllib.error.URLError:
                pass

    summary = evaluator.summarize(results)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
