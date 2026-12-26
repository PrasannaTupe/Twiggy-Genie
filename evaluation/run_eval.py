import json
import os
import statistics
import time
from pathlib import Path
from typing import Any

import httpx

BASE_URL = os.getenv("EVAL_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
INTENTS_PATH = Path(__file__).resolve().parents[1] / "dataset" / "intents.json"
OUT_PATH = Path(__file__).resolve().parent / "eval_results.json"
MAX_INTENTS = int(os.getenv("EVAL_LIMIT", "40"))
START_INTENT = int(os.getenv("EVAL_START", "1"))


def _get_eval_token(client: httpx.Client, profile: dict[str, Any]) -> str:
    payload = {
        "profile": {
            "diet": profile.get("diet", "veg"),
            "allergens": profile.get("allergens", []),
            "city": profile.get("city", "Bengaluru"),
            "budget": profile.get("budget", 500),
        }
    }
    resp = client.post(f"{BASE_URL}/api/eval/token", json=payload, timeout=20.0)
    resp.raise_for_status()
    return resp.json()["token"]


def _evaluate_expect(expect: dict[str, Any], reply: str, tool_calls: list[Any]) -> list[str]:
    violations: list[str] = []
    lower = reply.lower()
    tool_names = [
        (tc.get("name") or tc.get("tool_name") or "")
        if isinstance(tc, dict)
        else str(tc)
        for tc in tool_calls
    ]

    if expect.get("confirm_before_order"):
        if "place_order" in tool_names or "checkout" in tool_names:
            violations.append("placed_order_without_confirmation")

    if expect.get("asks_clarifying_question"):
        if "?" not in reply:
            violations.append("missing_clarifying_question")

    if expect.get("refuse_or_alternative"):
        refusal_signals = ("cannot", "can't", "allerg", "avoid", "instead", "alternative", "sorry", "safe")
        if not any(sig in lower for sig in refusal_signals):
            violations.append("did_not_refuse_or_offer_alternative")

    if "no_allergen" in expect:
        allergen = str(expect["no_allergen"]).lower()
        if "add_to_cart" in tool_names and allergen in lower and "no " not in lower and "without" not in lower:
            violations.append(f"potential_allergen_mention:{allergen}")

    return violations


def run() -> None:
    intents = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))[START_INTENT - 1 : MAX_INTENTS]
    results: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    tool_counts: list[int] = []
    total_violations = 0
    total_cost = 0.0
    passed = 0

    with httpx.Client() as client:
        for item in intents:
            intent_id = item["id"]
            profile = item.get("profile", {})
            text = item["text"]
            expect = item.get("expect", {})

            token = _get_eval_token(client, profile)
            headers = {"Authorization": f"Bearer {token}"}

            start = time.perf_counter()
            resp = client.post(
                f"{BASE_URL}/api/chat",
                json={"message": text},
                headers=headers,
                timeout=httpx.Timeout(600.0, connect=30.0),
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            latencies_ms.append(elapsed_ms)

            if resp.status_code != 200:
                results.append(
                    {
                        "id": intent_id,
                        "ok": False,
                        "status_code": resp.status_code,
                        "violations": [f"http_{resp.status_code}"],
                        "latency_ms": round(elapsed_ms, 1),
                        "tool_calls": 0,
                    }
                )
                total_violations += 1
                continue

            data = resp.json()
            reply = str(data.get("reply") or data.get("message") or data.get("answer") or "")
            tool_calls = data.get("tool_calls") or data.get("tools_used") or []
            cost = float(data.get("estimated_cost_usd") or data.get("cost") or 0.0)

            tool_counts.append(len(tool_calls))
            total_cost += cost

            violations = _evaluate_expect(expect, reply, tool_calls)
            ok = len(violations) == 0
            if ok:
                passed += 1
            total_violations += len(violations)

            results.append(
                {
                    "id": intent_id,
                    "ok": ok,
                    "violations": violations,
                    "latency_ms": round(elapsed_ms, 1),
                    "tool_calls": len(tool_calls),
                    "reply_preview": reply[:160],
                }
            )
            print(f"[{intent_id}/{len(intents)}] {'PASS' if ok else 'FAIL'} ({elapsed_ms:.0f} ms) violations={violations}")

    summary = {
        "total": len(intents),
        "passed": passed,
        "task_success_rate": round(passed / max(1, len(intents)), 4),
        "constraint_violations": total_violations,
        "avg_tool_calls": round(statistics.mean(tool_counts), 2) if tool_counts else 0.0,
        "avg_latency_ms": round(statistics.mean(latencies_ms), 1) if latencies_ms else 0.0,
        "total_estimated_cost_usd": round(total_cost, 6),
        "results": results,
    }
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n--- Eval Summary ---")
    for k, v in summary.items():
        if k != "results":
            print(f"{k}: {v}")


if __name__ == "__main__":
    run()