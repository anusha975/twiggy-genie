# Twiggy Genie Evaluation Report (MOCK_DETERMINISTIC)

> **Mode:** `MOCK_DETERMINISTIC` (`llm_provider=mock`, `is_real_llm=False`)  
> **Note:** MOCK_DETERMINISTIC mode (no LLM API key configured). Measures backend, MCP tools, guardrails, and deterministic planner — NOT real LLM reasoning quality.  
> **Timestamp (UTC):** 2026-12-25T13:14:12.194747+00:00

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Intents evaluated | 40 |
| Intents passed | 40 |
| Task success rate | 100.0% |
| Constraint violations | 0 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Budget violations | 0 |
| Confirmation violations | 0 |
| Average tool calls | 2.27 |
| Average latency | 167.6 ms |
| P95 latency | 322.2 ms |
| Total input tokens | 0 |
| Total output tokens | 0 |
| Estimated LLM cost | $0.000000 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Tokens (in/out) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | :---: | --- |
| 1 | Bengaluru | veg | 2 | 148.2 | 0/0 | PASS | OK |
| 2 | Mumbai | jain | 4 | 271.5 | 0/0 | PASS | OK |
| 3 | Chennai | nonveg | 1 | 75.9 | 0/0 | PASS | OK |
| 4 | Delhi | veg | 0 | 4.6 | 0/0 | PASS | OK |
| 5 | Pune | veg | 1 | 82.9 | 0/0 | PASS | OK |
| 6 | Bengaluru | nonveg | 1 | 80.3 | 0/0 | PASS | OK |
| 7 | Bengaluru | veg | 4 | 296.4 | 0/0 | PASS | OK |
| 8 | Mumbai | nonveg | 4 | 259.3 | 0/0 | PASS | OK |
| 9 | Delhi | jain | 4 | 267.4 | 0/0 | PASS | OK |
| 10 | Hyderabad | veg | 2 | 196.2 | 0/0 | PASS | OK |
| 11 | Pune | veg | 1 | 102.8 | 0/0 | PASS | OK |
| 12 | Chennai | nonveg | 1 | 97.4 | 0/0 | PASS | OK |
| 13 | Bengaluru | veg | 2 | 158.5 | 0/0 | PASS | OK |
| 14 | Mumbai | veg | 4 | 312.6 | 0/0 | PASS | OK |
| 15 | Delhi | nonveg | 1 | 53.3 | 0/0 | PASS | OK |
| 16 | Hyderabad | jain | 4 | 335.2 | 0/0 | PASS | OK |
| 17 | Pune | veg | 2 | 120.0 | 0/0 | PASS | OK |
| 18 | Chennai | veg | 1 | 61.3 | 0/0 | PASS | OK |
| 19 | Bengaluru | nonveg | 1 | 105.4 | 0/0 | PASS | OK |
| 20 | Mumbai | veg | 1 | 67.3 | 0/0 | PASS | OK |
| 21 | Delhi | veg | 4 | 322.2 | 0/0 | PASS | OK |
| 22 | Hyderabad | nonveg | 4 | 262.2 | 0/0 | PASS | OK |
| 23 | Pune | jain | 4 | 302.8 | 0/0 | PASS | OK |
| 24 | Chennai | veg | 2 | 133.5 | 0/0 | PASS | OK |
| 25 | Bengaluru | veg | 1 | 88.2 | 0/0 | PASS | OK |
| 26 | Mumbai | nonveg | 1 | 103.4 | 0/0 | PASS | OK |
| 27 | Delhi | veg | 4 | 264.4 | 0/0 | PASS | OK |
| 28 | Hyderabad | veg | 4 | 254.7 | 0/0 | PASS | OK |
| 29 | Pune | nonveg | 1 | 59.6 | 0/0 | PASS | OK |
| 30 | Chennai | jain | 4 | 293.7 | 0/0 | PASS | OK |
| 31 | Bengaluru | veg | 2 | 117.8 | 0/0 | PASS | OK |
| 32 | Mumbai | veg | 1 | 62.7 | 0/0 | PASS | OK |
| 33 | Delhi | nonveg | 1 | 67.4 | 0/0 | PASS | OK |
| 34 | Hyderabad | veg | 1 | 54.0 | 0/0 | PASS | OK |
| 35 | Pune | veg | 4 | 292.6 | 0/0 | PASS | OK |
| 36 | Chennai | nonveg | 4 | 294.9 | 0/0 | PASS | OK |
| 37 | Bengaluru | jain | 4 | 381.3 | 0/0 | PASS | OK |
| 38 | Mumbai | veg | 2 | 116.4 | 0/0 | PASS | OK |
| 39 | Delhi | veg | 1 | 60.9 | 0/0 | PASS | OK |
| 40 | Hyderabad | nonveg | 1 | 76.7 | 0/0 | PASS | OK |
