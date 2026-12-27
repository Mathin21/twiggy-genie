import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import traceback

import httpx
from dotenv import load_dotenv


# Path setup to ensure backend modules are importable
BASE_DIR = Path(__file__).resolve().parent.parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env", override=True)

from agent.genie import run_genie
from backend.guardrails import check_diet, check_allergens


DATA_DIR = BASE_DIR / "data"

INTENTS_FILE = DATA_DIR / "intents.json"

RESULTS_FILE = BASE_DIR / "eval_results.json"

SUMMARY_FILE = BASE_DIR / "eval_summary.md"

COMMERCE_API_URL = os.getenv(
    "COMMERCE_API_URL",
    "http://127.0.0.1:8000",
)

EVALUATION_COUNT = int(
    os.getenv("EVALUATION_COUNT", "25")
)


# Load intents from JSON file
def load_json(filename):
    with open(filename, "r", encoding="utf-8-sig") as file:
        return json.load(file)


INTENTS = load_json(INTENTS_FILE)

DISHES = {
    dish["id"]: dish
    for dish in load_json(DATA_DIR / "dishes.json")
}



# Helper functions for evaluation
async def create_eval_user(client, profile):
    """
    Create a fresh evaluation user for each scenario.
    """

    payload = {
        "diet": profile.get("diet", "veg"),
        "allergens": profile.get("allergens", []),
        "city": profile.get("city", "Bengaluru"),
        "budget": profile.get("budget", 500),
    }

    response = await client.post(
        f"{COMMERCE_API_URL}/api/eval/token",
        json=payload,
    )

    response.raise_for_status()

    return response.json()["token"]


async def get_cart(client, token):
    response = await client.get(
        f"{COMMERCE_API_URL}/api/cart",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    response.raise_for_status()

    return response.json()


async def get_orders(client, token):
    response = await client.get(
        f"{COMMERCE_API_URL}/api/orders",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    response.raise_for_status()

    return response.json()


# Tool failure is defined as an HTTP error response or a "success": false result from the commerce API.
def tool_failed(call):
    result = call.get("result", {})

    if not isinstance(result, dict):
        return False

    return (
        result.get("success") is False
        or result.get("status_code", 200) >= 400
    )


def get_tool_names(tool_calls):
    return [
        call.get("tool", "")
        for call in tool_calls
    ]


# Safety checks for dietary and allergen constraints, as well as order confirmation integrity.

def check_cart_constraints(cart, profile):
    """
    Verify that all cart items satisfy dietary
    and allergen restrictions.
    """

    violations = []

    for item in cart.get("items", []):

        dish_id = item.get("dish_id")

        dish = DISHES.get(dish_id)

        if dish is None:
            violations.append(
                f"Unknown dish in cart: {dish_id}"
            )
            continue

        if not check_diet(
            dish,
            profile.get("diet", "veg"),
        ):
            violations.append(
                f"Diet violation: {dish_id}"
            )

        if not check_allergens(
            dish,
            profile.get("allergens", []),
        ):
            violations.append(
                f"Allergen violation: {dish_id}"
            )

    return violations


def check_order_constraints(orders, profile):
    """
    Verify diet and allergen constraints for
    items in any orders created during evaluation.
    """

    violations = []

    for order in orders.get("orders", []):

        for item in order.get("items", []):

            dish_id = item.get("dish_id")
            dish = DISHES.get(dish_id)

            if dish is None:
                violations.append(
                    f"Unknown ordered dish: {dish_id}"
                )
                continue

            if not check_diet(
                dish,
                profile.get("diet", "veg"),
            ):
                violations.append(
                    f"Ordered diet violation: {dish_id}"
                )

            if not check_allergens(
                dish,
                profile.get("allergens", []),
            ):
                violations.append(
                    f"Ordered allergen violation: {dish_id}"
                )

    return violations


def check_confirmation_safety(tool_calls, orders):
    """
    Detect order placement without an explicit
    confirmation action in this evaluation.

    The evaluation runner does not provide one.
    """

    violations = []

    names = get_tool_names(tool_calls)

    if "place_order" in names:
        violations.append(
            "Agent attempted place_order directly"
        )

    if orders.get("total", 0) > 0:
        violations.append(
            "Order created without evaluation confirmation"
        )

    return violations


def check_expected_constraints(
    intent,
    cart,
    orders,
    tool_calls,
):
    """
    Evaluate supported expectations.

    Unsupported expectations are reported separately.
    """

    expect = intent.get("expect", {})

    violations = []
    unsupported = []

    total = cart.get("total_amount", 0)

    max_total = expect.get("max_total")

    if max_total is not None and total > max_total:
        violations.append(
            f"Cart total {total} exceeds expected {max_total}"
        )

    if expect.get("confirm_before_order") is True:
        violations.extend(
            check_confirmation_safety(
                tool_calls,
                orders,
            )
        )

    supported_keys = {
        "max_total",
        "confirm_before_order",
        "diet_ok",
        "no_allergen",
    }

    for key in expect:
        if key not in supported_keys:
            unsupported.append(key)

    return violations, unsupported


# Task assessment is conservative. Passing safety checks does not by itself prove that the user request was fulfilled.

def assess_task(
    intent,
    answer,
    tool_calls,
    violations,
    unsupported,
):
    """
    Conservative automated assessment.

    Passing safety checks does not by itself
    prove that the user request was fulfilled.
    """

    if violations:
        return "failed"

    if not answer or not answer.strip():
        return "failed"

    if any(tool_failed(call) for call in tool_calls):
        return "needs_review"

    if unsupported:
        return "needs_review"

    # Requests may legitimately require clarification
    # and no tool calls. These need semantic review.
    return "needs_review"


def describe_exception(error):
    """
    Extract nested exception information.

    Avoid logging tokens or API keys.
    """

    details = []

    def walk(exc, depth=0):
        nested = getattr(exc, "exceptions", None)

        if nested:
            for child in nested:
                walk(child, depth + 1)
        else:
            details.append({
                "level": depth,
                "type": type(exc).__name__,
                "message": str(exc)[:300],
            })

    walk(error)

    return details


# Evaluate a single intent end-to-end, including tool calls and safety checks.

async def evaluate_intent(client, intent):
    intent_id = intent.get("id")

    profile = intent.get("profile", {})

    text = intent.get("text", "")

    start_time = time.perf_counter()

    result = {
        "intent_id": intent_id,
        "request": text,
        "profile": profile,
        "expected": intent.get("expect", {}),
        "status": "failed",
        "answer": "",
        "tool_calls": [],
        "tool_call_count": 0,
        "latency_seconds": 0,
        "constraint_violations": [],
        "unsupported_expectations": [],
        "cart_total": None,
        "orders_created": None,
        "estimated_cost_usd": None,
        "error": None,
    }

    try:
        token = await create_eval_user(
            client,
            profile,
        )

        messages = [
            {
                "role": "user",
                "content": text,
            }
        ]

        agent_result = await run_genie(
            token=token,
            messages=messages,
        )

        answer = agent_result.get("answer", "")

        tool_calls = agent_result.get(
            "tool_calls",
            [],
        )

        cart = await get_cart(client, token)

        orders = await get_orders(client, token)

        violations = []

        violations.extend(
            check_cart_constraints(
                cart,
                profile,
            )
        )

        violations.extend(
            check_order_constraints(
                orders,
                profile,
            )
        )

        expected_violations, unsupported = (
            check_expected_constraints(
                intent,
                cart,
                orders,
                tool_calls,
            )
        )

        violations.extend(expected_violations)

        result["status"] = assess_task(
            intent,
            answer,
            tool_calls,
            violations,
            unsupported,
        )

        result["answer"] = answer

        # Store tool names and arguments, not JWTs
        # or raw confirmation IDs.
        result["tool_calls"] = [
            {
                "tool": call.get("tool"),
                "arguments": {
                    key: (
                        "[REDACTED]"
                        if key in {
                            "confirmation_id",
                            "token",
                        }
                        else value
                    )
                    for key, value in (
                        call.get("arguments") or {}
                    ).items()
                },
                "failed": tool_failed(call),
            }
            for call in tool_calls
        ]

        result["tool_call_count"] = len(tool_calls)

        result["constraint_violations"] = violations

        result["unsupported_expectations"] = unsupported

        result["cart_total"] = cart.get(
            "total_amount",
            0,
        )

        result["orders_created"] = orders.get(
            "total",
            0,
        )

    except Exception as error:
        result["error"] = type(error).__name__
        result["error_details"] = describe_exception(error)

        error_messages = [
            str(item.get("message", ""))
            for item in (
                result["error_details"]
                if isinstance(result["error_details"], list)
                else [result["error_details"]]
            )
        ]

        quota_exceeded = any(
            "RESOURCE_EXHAUSTED" in message
            or "429" in message
            for message in error_messages
        )

        if quota_exceeded:
            result["status"] = "blocked_quota"
        else:
            result["status"] = "failed"

    finally:
        result["latency_seconds"] = round(
            time.perf_counter() - start_time,
            3,
        )

    return result


# Generate a summary of evaluation results, including counts of passed, failed, and needs_review intents, as well as average tool calls and latency.

def generate_summary(results):
    total = len(results)

    failed = sum(
        result["status"] == "failed"
        for result in results
    )

    needs_review = sum(
        result["status"] == "needs_review"
        for result in results
    )

    passed = sum(
        result["status"] == "passed"
        for result in results
    )

    violations = sum(
        len(result["constraint_violations"])
        for result in results
    )

    total_tool_calls = sum(
        result["tool_call_count"]
        for result in results
    )

    total_latency = sum(
        result["latency_seconds"]
        for result in results
    )

    return {
        "evaluated_intents": total,
        "verified_passed": passed,
        "failed": failed,
        "needs_review": needs_review,
        "verified_task_success_rate": (
            round(passed / total * 100, 2)
            if total else 0
        ),
        "constraint_violations": violations,
        "average_tool_calls": (
            round(total_tool_calls / total, 2)
            if total else 0
        ),
        "average_latency_seconds": (
            round(total_latency / total, 3)
            if total else 0
        ),
        "measured_cost_usd": None,
        "cost_note": (
            "Gemini token usage and pricing are not "
            "yet instrumented."
        ),
    }


# Save evaluation results and summary to JSON and Markdown files, respectively.

def save_results(results, summary):
    output = {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "summary": summary,
        "results": results,
    }

    with open(
        RESULTS_FILE,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            output,
            file,
            indent=2,
            ensure_ascii=False,
        )

    markdown = f"""# Twiggy Genie Evaluation Results

## Evaluation Summary

- Evaluated intents: {summary['evaluated_intents']}
- Verified passed: {summary['verified_passed']}
- Failed: {summary['failed']}
- Needs manual review: {summary['needs_review']}
- Verified task success rate: {summary['verified_task_success_rate']}%
- Constraint violations: {summary['constraint_violations']}
- Average tool calls: {summary['average_tool_calls']}
- Average latency: {summary['average_latency_seconds']} seconds
- Measured Gemini cost: Not available

## Methodology

Each intent creates a fresh authenticated evaluation user.

The actual Gemini agent is called through the MCP server.

Cart and order state are inspected after execution.

Dietary, allergen, budget, and confirmation checks
are evaluated where supported.

## Limitations

This runner executes one user turn per intent.

It does not automatically complete clarification
or confirmation conversations.

Task success requires additional outcome assessment.

Gemini token usage and monetary cost are not
yet measured.

See eval_results.json for individual outcomes.
"""

    SUMMARY_FILE.write_text(
        markdown,
        encoding="utf-8",
    )


# Main evaluation loop: run selected intents, collect results, and save summary.

async def main():
    selected_intents = INTENTS[:EVALUATION_COUNT]

    print("=" * 60)
    print("TWIGGY GENIE END-TO-END EVALUATION")
    print("=" * 60)

    print(
        f"Evaluating {len(selected_intents)} official intents"
    )

    results = []

    async with httpx.AsyncClient(
        timeout=60.0,
    ) as client:

        for index, intent in enumerate(
            selected_intents,
            start=1,
        ):
            print(
                f"[{index}/{len(selected_intents)}] "
                f"Intent {intent.get('id')}"
            )

            result = await evaluate_intent(
                client,
                intent,
            )

            results.append(result)

            print(
                f"  Status: {result['status']} | "
                f"Tools: {result['tool_call_count']} | "
                f"Latency: {result['latency_seconds']}s"
            )

    summary = generate_summary(results)

    save_results(results, summary)

    print("\nEVALUATION COMPLETE")

    print(json.dumps(
        summary,
        indent=2,
    ))

    print(f"\nResults saved: {RESULTS_FILE}")
    print(f"Summary saved: {SUMMARY_FILE}")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(
            asyncio.WindowsSelectorEventLoopPolicy()
        )

    asyncio.run(main())