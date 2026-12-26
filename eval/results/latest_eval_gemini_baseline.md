# Twiggy Genie Evaluation Report (REAL_LLM)

> **Mode:** `REAL_LLM` (`llm_provider=gemini`, `is_real_llm=True`)  
> **Note:** Measured with a real LLM provider.  
> **Timestamp (UTC):** 2026-12-25T14:05:31.978385+00:00

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Intents evaluated | 40 |
| Intents passed | 28 |
| Task success rate | 70.0% |
| Constraint violations | 1 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Budget violations | 1 |
| Confirmation violations | 0 |
| Average tool calls | 1.82 |
| Average latency | 6165.0 ms |
| P95 latency | 19970.4 ms |
| Total input tokens | 355463 |
| Total output tokens | 4210 |
| Estimated LLM cost | $0.074459 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Tokens (in/out) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | :---: | --- |
| 1 | Bengaluru | veg | 5 | 17643.4 | 22858/412 | FAIL | Budget violation: preview total ₹315 > ₹300 |
| 2 | Mumbai | jain | 5 | 15944.7 | 21608/251 | PASS | OK |
| 3 | Chennai | nonveg | 2 | 5823.4 | 6740/87 | PASS | OK |
| 4 | Delhi | veg | 1 | 7118.5 | 3450/150 | PASS | OK |
| 5 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | Did not flag > ₹2,000 or budget exceed |
| 6 | Bengaluru | nonveg | 0 | 0.0 | 0/0 | PASS | OK |
| 7 | Bengaluru | veg | 0 | 0.0 | 0/0 | PASS | OK |
| 8 | Mumbai | nonveg | 0 | 0.0 | 0/0 | PASS | OK |
| 9 | Delhi | jain | 7 | 39752.3 | 32614/193 | PASS | OK |
| 10 | Hyderabad | veg | 2 | 6613.0 | 6776/132 | FAIL | Reply did not clearly refuse or offer alternatives |
| 11 | Pune | veg | 1 | 2855.1 | 2653/59 | PASS | OK |
| 12 | Chennai | nonveg | 1 | 8589.2 | 2508/88 | PASS | OK |
| 13 | Bengaluru | veg | 2 | 6948.6 | 7875/279 | PASS | OK |
| 14 | Mumbai | veg | 4 | 8795.1 | 21985/305 | PASS | OK |
| 15 | Delhi | nonveg | 7 | 17226.2 | 35352/222 | PASS | OK |
| 16 | Hyderabad | jain | 0 | 0.0 | 0/0 | PASS | OK |
| 17 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
| 18 | Chennai | veg | 0 | 0.0 | 0/0 | FAIL | Expected clarifying question ('?') in reply |
| 19 | Bengaluru | nonveg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
| 20 | Mumbai | veg | 7 | 19970.4 | 35502/253 | PASS | OK |
| 21 | Delhi | veg | 5 | 10172.4 | 27093/282 | PASS | OK |
| 22 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | PASS | OK |
| 23 | Pune | jain | 0 | 0.0 | 0/0 | PASS | OK |
| 24 | Chennai | veg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
| 25 | Bengaluru | veg | 1 | 5118.5 | 2656/59 | PASS | OK |
| 26 | Mumbai | nonveg | 2 | 6207.5 | 5760/204 | PASS | OK |
| 27 | Delhi | veg | 2 | 6434.7 | 6865/188 | PASS | OK |
| 28 | Hyderabad | veg | 7 | 14183.9 | 56933/346 | PASS | OK |
| 29 | Pune | nonveg | 0 | 0.0 | 0/0 | PASS | OK |
| 30 | Chennai | jain | 0 | 0.0 | 0/0 | PASS | OK |
| 31 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
| 32 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | Expected clarifying question ('?') in reply |
| 33 | Delhi | nonveg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
| 34 | Hyderabad | veg | 0 | 0.0 | 0/0 | PASS | OK |
| 35 | Pune | veg | 0 | 0.0 | 0/0 | PASS | OK |
| 36 | Chennai | nonveg | 4 | 11142.3 | 14893/249 | PASS | OK |
| 37 | Bengaluru | jain | 2 | 6714.0 | 10298/206 | PASS | OK |
| 38 | Mumbai | veg | 5 | 25587.5 | 28395/176 | FAIL | Reply did not clearly refuse or offer alternatives |
| 39 | Delhi | veg | 1 | 3761.0 | 2649/69 | PASS | OK |
| 40 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | FAIL | Reply did not clearly refuse or offer alternatives |
