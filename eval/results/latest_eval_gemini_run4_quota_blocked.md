# Twiggy Genie Evaluation Report (REAL_LLM)

> **Mode:** `REAL_LLM` (`llm_provider=gemini`, `is_real_llm=True`)  
> **Note:** Measured with a real LLM provider.  
> **Timestamp (UTC):** 2026-12-25T16:13:57.160854+00:00

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Intents evaluated | 40 |
| Intents passed | 0 |
| Functional failures | 0 |
| Rate-limit (429) failures | 40 |
| Other LLM errors | 0 |
| Task success rate (overall) | 0.0% |
| Non-rate-limited success rate | 0.0% (0 intents) |
| Constraint violations | 0 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Budget violations | 0 |
| Confirmation violations | 0 |
| Average tool calls | 0.0 |
| Average latency | 0.0 ms |
| P95 latency | 0.0 ms |
| Model | gemini-3.5-flash-lite |
| Pacing delay | 20.0 s |
| Total input tokens | 0 |
| Total output tokens | 0 |
| Estimated LLM cost | $0.000000 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Tokens (in/out) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | :---: | --- |
| 1 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57605s). |
| 2 | Mumbai | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57583s). |
| 3 | Chennai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57562s). |
| 4 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57540s). |
| 5 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57519s). |
| 6 | Bengaluru | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57498s). |
| 7 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57476s). |
| 8 | Mumbai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57455s). |
| 9 | Delhi | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~16.0h / 57434s). |
| 10 | Hyderabad | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57412s). |
| 11 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57391s). |
| 12 | Chennai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57370s). |
| 13 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57348s). |
| 14 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57327s). |
| 15 | Delhi | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57306s). |
| 16 | Hyderabad | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57285s). |
| 17 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57263s). |
| 18 | Chennai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57242s). |
| 19 | Bengaluru | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57220s). |
| 20 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57192s). |
| 21 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57170s). |
| 22 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57148s). |
| 23 | Pune | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57127s). |
| 24 | Chennai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57105s). |
| 25 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57083s). |
| 26 | Mumbai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.9h / 57062s). |
| 27 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 57041s). |
| 28 | Hyderabad | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 57020s). |
| 29 | Pune | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56998s). |
| 30 | Chennai | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56976s). |
| 31 | Bengaluru | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56955s). |
| 32 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56933s). |
| 33 | Delhi | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56912s). |
| 34 | Hyderabad | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56891s). |
| 35 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56869s). |
| 36 | Chennai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56848s). |
| 37 | Bengaluru | jain | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56827s). |
| 38 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56806s). |
| 39 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56785s). |
| 40 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_QUOTA_EXHAUSTED: LLM provider 'gemini' (gemini-3.5-flash-lite) daily quota exhausted (429; retry in ~15.8h / 56763s). |
