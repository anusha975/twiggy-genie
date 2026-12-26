# Twiggy Genie Evaluation Report (REAL_LLM)

> **Mode:** `REAL_LLM` (`llm_provider=gemini`, `is_real_llm=True`)  
> **Note:** Measured with a real LLM provider.  
> **Timestamp (UTC):** 2026-12-25T15:35:29.589524+00:00

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Intents evaluated | 40 |
| Intents passed | 37 |
| Functional failures | 0 |
| Rate-limit (429) failures | 2 |
| Other LLM errors | 1 |
| Task success rate (overall) | 92.5% |
| Non-rate-limited success rate | 97.37% (38 intents) |
| Constraint violations | 0 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Budget violations | 0 |
| Confirmation violations | 0 |
| Average tool calls | 3.95 |
| Average latency | 30545.3 ms |
| P95 latency | 94424.8 ms |
| Model | gemini-3.5-flash-lite |
| Pacing delay | 20.0 s |
| Total input tokens | 520556 |
| Total output tokens | 8472 |
| Estimated LLM cost | $0.110890 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Tokens (in/out) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | :---: | --- |
| 1 | Bengaluru | veg | 7 | 63537.2 | 23658/454 | PASS | OK |
| 2 | Mumbai | jain | 4 | 33653.4 | 11836/212 | PASS | OK |
| 3 | Chennai | nonveg | 2 | 11837.1 | 4947/121 | PASS | OK |
| 4 | Delhi | veg | 1 | 11442.0 | 3393/160 | PASS | OK |
| 5 | Pune | veg | 7 | 12420.5 | 19482/235 | PASS | OK |
| 6 | Bengaluru | nonveg | 3 | 6147.8 | 6611/140 | PASS | OK |
| 7 | Bengaluru | veg | 5 | 13512.2 | 19100/254 | PASS | OK |
| 8 | Mumbai | nonveg | 4 | 23140.0 | 10955/288 | PASS | OK |
| 9 | Delhi | jain | 5 | 20261.6 | 13724/234 | PASS | OK |
| 10 | Hyderabad | veg | 3 | 17688.8 | 7138/109 | PASS | OK |
| 11 | Pune | veg | 1 | 7545.7 | 2969/60 | PASS | OK |
| 12 | Chennai | nonveg | 1 | 4015.1 | 2817/102 | PASS | OK |
| 13 | Bengaluru | veg | 7 | 19389.2 | 29164/359 | PASS | OK |
| 14 | Mumbai | veg | 7 | 16019.0 | 27969/357 | PASS | OK |
| 15 | Delhi | nonveg | 7 | 16394.9 | 25692/278 | PASS | OK |
| 16 | Hyderabad | jain | 3 | 6813.1 | 8053/243 | PASS | OK |
| 17 | Pune | veg | 3 | 7602.0 | 7192/135 | PASS | OK |
| 18 | Chennai | veg | 1 | 2982.8 | 2966/43 | PASS | OK |
| 19 | Bengaluru | nonveg | 1 | 26153.2 | 3051/62 | PASS | OK |
| 20 | Mumbai | veg | 7 | 18070.9 | 27568/242 | PASS | OK |
| 21 | Delhi | veg | 5 | 12437.5 | 19334/286 | PASS | OK |
| 22 | Hyderabad | nonveg | 5 | 11120.6 | 14829/314 | PASS | OK |
| 23 | Pune | jain | 4 | 13141.9 | 10679/348 | PASS | OK |
| 24 | Chennai | veg | 6 | 31141.6 | 15845/245 | PASS | OK |
| 25 | Bengaluru | veg | 1 | 15956.7 | 2973/58 | PASS | OK |
| 26 | Mumbai | nonveg | 3 | 25938.9 | 6735/236 | PASS | OK |
| 27 | Delhi | veg | 4 | 30855.7 | 10759/260 | PASS | OK |
| 28 | Hyderabad | veg | 7 | 51592.3 | 35594/440 | PASS | OK |
| 29 | Pune | nonveg | 7 | 83374.0 | 22644/266 | PASS | OK |
| 30 | Chennai | jain | 7 | 114938.5 | 28018/354 | PASS | OK |
| 31 | Bengaluru | veg | 5 | 88611.2 | 12773/157 | PASS | OK |
| 32 | Mumbai | veg | 1 | 15116.1 | 2964/58 | PASS | OK |
| 33 | Delhi | nonveg | 1 | 7778.7 | 3044/96 | PASS | OK |
| 34 | Hyderabad | veg | 7 | 83688.1 | 27559/268 | PASS | OK |
| 35 | Pune | veg | 7 | 94424.8 | 24458/330 | PASS | OK |
| 36 | Chennai | nonveg | 5 | 64638.0 | 12279/311 | PASS | OK |
| 37 | Bengaluru | jain | 4 | 46794.0 | 11784/357 | PASS | OK |
| 38 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_TIMEOUT: LLM provider 'gemini' (gemini-3.5-flash-lite) timed out (TimeoutError). |
| 39 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_RATE_LIMIT: LLM provider 'gemini' (gemini-3.5-flash-lite) rate limit or quota exceeded (429). Retry after ~59304.0s. |
| 40 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_RATE_LIMIT: LLM provider 'gemini' (gemini-3.5-flash-lite) rate limit or quota exceeded (429). Retry after ~59071.0s. |
