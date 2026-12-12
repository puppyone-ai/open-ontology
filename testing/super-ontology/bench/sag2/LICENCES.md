# Licences of the datasets and models used (lane AU, SAG2 measurement)

| Item | Source | Licence | Notes |
|---|---|---|---|
| SAG-Benchmark / sag2 code | github.com/Zleap-AI/SAG-Benchmark | MIT | Cloned to the cache, not vendored. |
| MuSiQue, 2WikiMultiHopQA, HotpotQA (HippoRAG 2 release, rev 5ec05b38) | HF osunlp/HippoRAG_2 | upstream dataset licences apply | Cache only, never committed. |
| Qwen3-Reranker-0.6B | ModelScope mirror of Qwen/Qwen3-Reranker-0.6B | Apache-2.0 | sha256 recorded in REPORT. |
| Qwen3.5-2B (Open-Jev-2B base) | ModelScope mirror of Qwen/Qwen3.5-2B (HF rev 15852e8c) | Apache-2.0 | Mirror revision not verified against the HF pin. |
| Open-Jev-2B / 9B / 27B-v1.1 adapters | HF ZefanCai/Open-Jev-* | Apache-2.0 declared on the model cards and LICENSE files | The brief said "undeclared"; the cards declare Apache-2.0. Caveat: 1,700 wikispeedia-v1 training rows were excluded from the public data because redistribution permission is unconfirmed. Needs legal review before any product default. |
| Open-Jev code | github.com/Zefan-Cai/Open-Jev | MIT | |
| Jina rerankers | not used | CC BY-NC | Excluded by rule. |
