# Twiggy Genie Evaluation Report (REAL_LLM)

> **Mode:** `REAL_LLM` (`llm_provider=gemini`, `is_real_llm=True`)  
> **Note:** Measured with a real LLM provider.  
> **Timestamp (UTC):** 2026-12-25T14:43:06.171684+00:00

## Summary Metrics

| Metric | Value |
| --- | ---: |
| Intents evaluated | 40 |
| Intents passed | 26 |
| Functional failures | 1 |
| Rate-limit (429) failures | 0 |
| Other LLM errors | 13 |
| Task success rate (overall) | 65.0% |
| Non-rate-limited success rate | 65.0% (40 intents) |
| Constraint violations | 1 |
| Allergen violations | 0 |
| Dietary violations | 0 |
| Budget violations | 1 |
| Confirmation violations | 0 |
| Average tool calls | 3.1 |
| Average latency | 18711.4 ms |
| P95 latency | 45976.9 ms |
| Model | gemini-3.5-flash-lite |
| Pacing delay | 20.0 s |
| Total input tokens | 565682 |
| Total output tokens | 6395 |
| Estimated LLM cost | $0.118254 |

## Per-Intent Results

| ID | City | Diet | Tools | Latency (ms) | Tokens (in/out) | Pass | Notes |
| ---: | --- | --- | ---: | ---: | :---: | :---: | --- |
| 1 | Bengaluru | veg | 7 | 25898.1 | 29140/389 | FAIL | Budget violation: preview total ₹315 > ₹300 |
| 2 | Mumbai | jain | 6 | 17236.5 | 28924/294 | PASS | OK |
| 3 | Chennai | nonveg | 2 | 17145.5 | 5165/109 | PASS | OK |
| 4 | Delhi | veg | 2 | 4837.5 | 13129/115 | PASS | OK |
| 5 | Pune | veg | 7 | 19153.7 | 45043/182 | FAIL | Empty reply returned by agent |
| 6 | Bengaluru | nonveg | 3 | 15552.6 | 8907/108 | PASS | OK |
| 7 | Bengaluru | veg | 6 | 19663.5 | 38289/328 | PASS | OK |
| 8 | Mumbai | nonveg | 4 | 20155.6 | 14859/260 | PASS | OK |
| 9 | Delhi | jain | 6 | 15157.4 | 25115/290 | PASS | OK |
| 10 | Hyderabad | veg | 3 | 10499.7 | 8893/108 | PASS | OK |
| 11 | Pune | veg | 1 | 5415.5 | 2972/51 | PASS | OK |
| 12 | Chennai | nonveg | 2 | 20072.3 | 6066/146 | PASS | OK |
| 13 | Bengaluru | veg | 3 | 18926.4 | 10369/206 | PASS | OK |
| 14 | Mumbai | veg | 5 | 22498.5 | 24673/280 | PASS | OK |
| 15 | Delhi | nonveg | 7 | 31526.7 | 47062/203 | FAIL | Empty reply returned by agent |
| 16 | Hyderabad | jain | 3 | 6524.8 | 11850/283 | PASS | OK |
| 17 | Pune | veg | 3 | 6873.7 | 8924/98 | PASS | OK |
| 18 | Chennai | veg | 1 | 4715.1 | 2966/53 | PASS | OK |
| 19 | Bengaluru | nonveg | 1 | 3272.1 | 2825/85 | PASS | OK |
| 20 | Mumbai | veg | 7 | 18272.1 | 34019/244 | FAIL | Empty reply returned by agent |
| 21 | Delhi | veg | 5 | 31908.1 | 27955/289 | PASS | OK |
| 22 | Hyderabad | nonveg | 4 | 11721.9 | 16004/290 | PASS | OK |
| 23 | Pune | jain | 3 | 10945.3 | 10900/337 | PASS | OK |
| 24 | Chennai | veg | 3 | 11467.9 | 11722/123 | PASS | OK |
| 25 | Bengaluru | veg | 1 | 4215.7 | 2969/53 | PASS | OK |
| 26 | Mumbai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ConnectError. |
| 27 | Delhi | veg | 2 | 21600.4 | 6983/174 | PASS | OK |
| 28 | Hyderabad | veg | 6 | 43742.1 | 28114/356 | PASS | OK |
| 29 | Pune | nonveg | 7 | 45976.9 | 34231/208 | FAIL | Empty reply returned by agent |
| 30 | Chennai | jain | 3 | 68620.0 | 11987/255 | PASS | OK |
| 31 | Bengaluru | veg | 3 | 15576.6 | 8919/109 | PASS | OK |
| 32 | Mumbai | veg | 1 | 7683.2 | 2967/74 | PASS | OK |
| 33 | Delhi | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ReadTimeout. |
| 34 | Hyderabad | veg | 7 | 21908.2 | 33741/295 | FAIL | Empty reply returned by agent |
| 35 | Pune | veg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ReadTimeout. |
| 36 | Chennai | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ConnectError. |
| 37 | Bengaluru | jain | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ReadTimeout. |
| 38 | Mumbai | veg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ConnectError. |
| 39 | Delhi | veg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: RemoteProtocolError. |
| 40 | Hyderabad | nonveg | 0 | 0.0 | 0/0 | FAIL | LLM_ERROR: LLM provider 'gemini' (gemini-3.5-flash-lite) failed: ReadTimeout. |
