# Twiggy Genie Evaluation Results

## Evaluation Summary

- Evaluated intents: 25
- Verified passed: 0
- Failed: 0
- Needs manual review: 25
- Verified task success rate: 0.0%
- Constraint violations: 0
- Average tool calls: 2.28
- Average latency: 27.115 seconds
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
