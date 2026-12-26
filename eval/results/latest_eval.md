# Twiggy Genie Evaluation Report (MOCK_DETERMINISTIC)

> **Mode:** `MOCK_DETERMINISTIC` (`llm_provider=mock`, `is_real_llm=False`)  
> **Note:** MOCK_DETERMINISTIC mode (no LLM API key configured). Measures backend, MCP tools, guardrails, and deterministic planner — NOT real LLM reasoning quality.  
> **Timestamp (UTC):** 2026-12-25T12:32:03.696867+00:00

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
| Average latency | 181.0 ms |
| P95 latency | 341.7 ms |
| Estimated LLM cost | $0.000000 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | --- |
| 1 | Bengaluru | veg | 2 | 207.2 | PASS | OK |
| 2 | Mumbai | jain | 4 | 383.1 | PASS | OK |
| 3 | Chennai | nonveg | 1 | 79.4 | PASS | OK |
| 4 | Delhi | veg | 0 | 4.0 | PASS | OK |
| 5 | Pune | veg | 1 | 75.3 | PASS | OK |
| 6 | Bengaluru | nonveg | 1 | 80.9 | PASS | OK |
| 7 | Bengaluru | veg | 4 | 303.8 | PASS | OK |
| 8 | Mumbai | nonveg | 4 | 289.0 | PASS | OK |
| 9 | Delhi | jain | 4 | 288.0 | PASS | OK |
| 10 | Hyderabad | veg | 2 | 160.8 | PASS | OK |
| 11 | Pune | veg | 1 | 75.7 | PASS | OK |
| 12 | Chennai | nonveg | 1 | 74.7 | PASS | OK |
| 13 | Bengaluru | veg | 2 | 135.8 | PASS | OK |
| 14 | Mumbai | veg | 4 | 341.7 | PASS | OK |
| 15 | Delhi | nonveg | 1 | 64.9 | PASS | OK |
| 16 | Hyderabad | jain | 4 | 318.9 | PASS | OK |
| 17 | Pune | veg | 2 | 228.9 | PASS | OK |
| 18 | Chennai | veg | 1 | 89.8 | PASS | OK |
| 19 | Bengaluru | nonveg | 1 | 75.9 | PASS | OK |
| 20 | Mumbai | veg | 1 | 67.3 | PASS | OK |
| 21 | Delhi | veg | 4 | 310.4 | PASS | OK |
| 22 | Hyderabad | nonveg | 4 | 342.3 | PASS | OK |
| 23 | Pune | jain | 4 | 314.5 | PASS | OK |
| 24 | Chennai | veg | 2 | 144.3 | PASS | OK |
| 25 | Bengaluru | veg | 1 | 82.4 | PASS | OK |
| 26 | Mumbai | nonveg | 1 | 67.4 | PASS | OK |
| 27 | Delhi | veg | 4 | 306.1 | PASS | OK |
| 28 | Hyderabad | veg | 4 | 302.7 | PASS | OK |
| 29 | Pune | nonveg | 1 | 108.5 | PASS | OK |
| 30 | Chennai | jain | 4 | 302.4 | PASS | OK |
| 31 | Bengaluru | veg | 2 | 148.6 | PASS | OK |
| 32 | Mumbai | veg | 1 | 84.4 | PASS | OK |
| 33 | Delhi | nonveg | 1 | 82.5 | PASS | OK |
| 34 | Hyderabad | veg | 1 | 69.5 | PASS | OK |
| 35 | Pune | veg | 4 | 307.4 | PASS | OK |
| 36 | Chennai | nonveg | 4 | 333.7 | PASS | OK |
| 37 | Bengaluru | jain | 4 | 302.9 | PASS | OK |
| 38 | Mumbai | veg | 2 | 144.2 | PASS | OK |
| 39 | Delhi | veg | 1 | 71.5 | PASS | OK |
| 40 | Hyderabad | nonveg | 1 | 70.1 | PASS | OK |
