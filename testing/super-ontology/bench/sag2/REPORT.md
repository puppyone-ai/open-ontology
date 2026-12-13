# SAG2 measurement, lane AU: report

Environment: Apple M4 Max 128 GB, macOS 27.2, torch 2.14.1 (MPS, bf16), transformers 5.20.1, Python 3.13. Every row is one run. Paper values are not ours.

## 1. Zero-model retrieval, full 1000 questions per dataset (M2)

| Method | Dataset | R@2 | R@5 | R@10 | AE@10 | ms/question |
|---|---|---|---|---|---|---|
| oo-docs bm25/1 channel | MuSiQue | 34.7 | 45.73 | 52.5 | 15.5 | 1.03 |
| bm25/1 + passage-entity graph walk | MuSiQue | 36.43 | 47.92 | 55.08 | 18.2 | 1.03 |
| Product `/v1/docs/search` as shipped | MuSiQue | 0.0 | 0.0 | 0.0 | 0.0 | 19.8 |
| oo-docs bm25/1 channel | 2Wiki | 55.98 | 66.12 | 71.28 | 41.2 | 0.46 |
| bm25/1 + passage-entity graph walk | 2Wiki | 55.98 | 67.42 | 71.97 | 42.4 | 0.46 |
| Product `/v1/docs/search` as shipped | 2Wiki | 0.0 | 0.0 | 0.0 | 0.0 | 15.0 |
| oo-docs bm25/1 channel | HotpotQA | 57.05 | 74.1 | 87.0 | 75.1 | 0.71 |
| bm25/1 + passage-entity graph walk | HotpotQA | 55.5 | 73.2 | 87.3 | 75.0 | 0.71 |
| Product `/v1/docs/search` as shipped | HotpotQA | 0.05 | 0.05 | 0.05 | 0.0 | 17.7 |

Product search: AND semantics over up to 16 terms and a 300-file scan cap. Over a one-file-per-passage Drive it returned no hit for 1000/1000 (MuSiQue), 1000/1000 (2Wiki) and 999/1000 (HotpotQA) questions, with the truncation flag set on 991, 1000 and 994 responses. Ingest of 11,656 files took 273 s. Its R@10 is therefore about 0; the product has no usable passage-level retrieval for natural-language questions as shipped. The paper's BM25 baseline (not ours) is MuSiQue R@10 54.41, 2Wiki 71.50, HotpotQA 86.90, so the bm25/1 channel is equivalent to plain BM25. The graph walk (capitalized names as anchors, the only 'ontology element' search available on master without a model) adds +2.6 R@10 on MuSiQue, +0.7 on 2Wiki and +0.3 on HotpotQA.

## 2. M1 reproduction with open local discriminators (our reproduction, not the paper's value; 1 run each, bf16, MPS, concurrency 1, default SAG2 parameters, no tuning)

| Discriminator | Dataset (N = first N questions) | R@2 | R@5 | R@10 | AE@10 | BM25 R@10 (same questions) | wall / question | peak RSS |
|---|---|---|---|---|---|---|---|---|
| Qwen3-Reranker-0.6B (Apache-2.0) | MuSiQue (100) | 35.4 | 57.4 | 72.2 | 43.0 | 48.4 | 139 s | 3.6 GB |
| Qwen3-Reranker-0.6B (Apache-2.0) | 2Wiki (100) | 64.0 | 90.2 | 96.2 | 89.0 | 69.2 | 123 s | 3.9 GB |
| Qwen3-Reranker-0.6B (Apache-2.0) | HotpotQA (100) | 73.0 | 95.5 | 100.0 | 100.0 | 87.5 | 110 s | 3.4 GB |
| Open-Jev-2B (declared Apache-2.0), timing only | MuSiQue (5) | 16.7 | 33.3 | 43.3 | 20.0 | 56.7 | 682 s | 6.9 GB |
| Qwen3-Reranker-0.6B, smoke | MuSiQue (10) | 21.7 | 31.7 | 55.0 | 20.0 | 43.3 | 101 s | 1.56 GB |
| Paper JEV (1000 questions, NOT ours) | MuSiQue / 2Wiki / HotpotQA | 62.18 / 85.50 / 93.60 | 80.68 / 97.35 / 98.45 | 86.62 / 97.43 / 99.00 | - | - | - | - |

N=100 is the first 100 questions of each set (same ids for every method); intervals are wide (a 100-question R@10 has a standard error of about 3 to 4 points), so these rows are indicative, not a 1000-question reproduction. The 0.6B discriminator lifts R@10 over BM25 by 24 (MuSiQue), 27 (2Wiki) and 12.5 (HotpotQA) points on these subsets, but stays well under the paper's JEV at R@2 and R@5 on MuSiQue (35.4/57.4 against 62.18/80.68). The Open-Jev-2B row has N=5 and exists only to time the model: 682 s per question and 6.9 GB, so 100 questions would take about 19 h and 1000 about 190 h per dataset on this machine (reference PyTorch kernels for the linear-attention layers; no flash-linear-attention on MPS). Its 5-question accuracy is not interpretable.

## 3. Chinese supplement (40 frozen questions, 41 passages)

| Method | R@2 | R@5 | R@10 | AE@10 | wall per question |
|---|---|---|---|---|---|
| SAG2 BM25 (jieba) | 58.8 | 89.8 | 96.7 | - | - |
| SAG2 + Qwen3-Reranker-0.6B | 63.7 | 89.6 | 96.2 | 92.5 | 9.6 s |
| SAG2 + Open-Jev-2B (bf16, MPS) | 38.8 | 69.6 | 83.8 | 80.0 | 64.5 s (peak RSS 6.6 GB) |
| oo-docs bm25/1 | 60.83 | 89.38 | 95.21 | 87.5 | - |
| Product search as shipped | 0.0 | 0.0 | 0.0 | 0.0 | - |

The corpus is only 41 passages (golden plus holdout text files), so this checks the Chinese path, not scale. Open-Jev-2B hurts on Chinese (R@10 83.8 against BM25 96.7); it was trained on English-heavy data.

## 4. EnterpriseRAG-Bench, small tiers, zero-model (document R@10, 470 labelled questions)

Tiers are OUR reconstruction (official nested tier lists were not available): all 722 gold documents plus seeded random distractors (seed 20261212) up to 1,144, then up to 3,000 documents. Paper figure for the full 511,962 corpus is 81.10 (not ours); we did not run the full corpus (not attempted: build time and several GB of index; deferred).

| Tier | Method | R@10 | AE@10 |
|---|---|---|---|
| A_1144 (1144 docs) | SAG2 BM25 100 candidates | 95.75 | 93.19 |
| A_1144 | oo-docs bm25/1 | 95.42 | 92.98 |
| A_1144 | bm25/1 + graph walk | 95.03 | 92.55 |
| B_3000 (3000 docs) | SAG2 BM25 100 candidates | 93.9 | 91.28 |
| B_3000 | oo-docs bm25/1 | 93.9 | 91.49 |
| B_3000 | bm25/1 + graph walk | 93.61 | 91.06 |

M1 with a discriminator on the Enterprise tiers was not run (compute, see section 6).

## 5. M4: full ontology build on 200 random MuSiQue passages

Seed 20261212 (`random.Random(seed).sample(range(11656), 200)`, indices in results/m4-sample-seed20261212.json). Default egress model cb/gpt-6.2-sol, model on, 2 extraction workers, real pipeline (`eval_live`). Wall 1536 s; 238 model calls; 30,620 input and 32,792 output tokens; 302 entities, 257 published; 76 object facts (60 published); LLM extraction ran for 19 of 200 files, rules extraction for 198 (2 failed).

Extrapolation to 11,656 passages (linear, x58.3): about 1.78 M input + 1.91 M output = 3.7 M tokens, about 24.9 hours at the same concurrency. Token total is under the 10 M threshold; time exceeds 6 hours at this concurrency (more workers would shorten it, gateway permitting). Linearity is an assumption: only 19 of 200 files reached the model, so the cost depends on the share of passages that pass the model gate.

## 6. Not run and why

- **M1 full 1000 questions**: measured 110 to 140 s per question for 0.6B (0.63 M scored tokens per question), so about 31 to 38 h per dataset; Open-Jev-2B took 682 s per question on MuSiQue (64.5 s even on the 41-passage Chinese corpus). Shared-prefix caching was **not built**; the Open-Jev-2B first-100 runs are not run (about 19 h per dataset); only a 5-question timing run exists. Cloud GPU runs were excluded by the owner.
- **Qwen3-Reranker-4B / 8B, Open-Jev-9B / 27B, elephant-1, KnowLine, bge-reranker-v2-m3**: not run: download about 1 MB/s plus compute (4B about 4x the 0.6B cost, so roughly 150 h per 1000 questions per dataset; 9B about 15x, over 500 h).
- **Phase 2 (our full ontology path over full MuSiQue, answering via Ask/ontology retrieval)**: not run, by owner decision of 2026-12-12 (no Phase 2, no cloud GPU runs). MuSiQue is short encyclopedia passages, outside our admission scenarios (D94/D96). For reference only, the M4 extrapolation to 11,656 passages is about 3.7 M tokens and about 25 h at the measured concurrency (section 5).
- **M3 (ontology-expanded retrieval)**: limited and unscored: only 1 of 1000 MuSiQue questions has all supporting passages inside the 200-passage ontology sample (89 have at least one), so there is nothing meaningful to measure.
- **Full 512k EnterpriseRAG zero-model run**: not run.

## 7. Licences
See LICENCES.md. Open-Jev adapters declare Apache-2.0 on the Hugging Face cards, not undeclared; the training-data caveat (1,700 wikispeedia-v1 rows excluded as redistribution is unconfirmed) stays for the admission review. Checksums: Qwen3-Reranker-0.6B and Qwen3.5-2B weights (ModelScope mirror) and the Open-Jev-2B adapter match the sha256 published on Hugging Face (Qwen3.5-2B against the current main file hash; the pinned-revision tree was not reachable).

## 8. Conclusions
- **Our system's actual score on this benchmark:** the shipped product search scores about 0 R@10 on MuSiQue, 2Wiki and HotpotQA (AND semantics, 300-file scan cap); the library `bm25/1` channel without any model scores BM25-level, R@10 52.5 / 71.3 / 87.0, against the paper's SAG2 at 86.62 / 97.43 / 99.00. On the EnterpriseRAG small tiers (our reconstruction) it scores 95.4 (1,144 docs) and 93.9 (3,000 docs) document R@10, not comparable to the paper's 81.10 at 512k.
- **Does the ontology help or hurt multi-hop retrieval:** the only ontology-style element available without a model, the passage-entity graph walk, helps slightly on MuSiQue (+2.6 R@10), is neutral on 2Wiki (+0.7) and HotpotQA (+0.3); on Enterprise tiers it is neutral to slightly negative (-0.3 to -0.4). The model-built ontology (M4) could not be tested for retrieval (M3 limited: 1 of 1000 questions fully covered), so no claim is made about it.
- **Gap between open discriminators and JEV:** on 100-question subsets, Qwen3-Reranker-0.6B inside SAG2 reaches R@10 72.2 / 96.2 / 100.0 against the paper's JEV 86.62 / 97.43 / 99.00: a 14-point gap on MuSiQue, near parity on 2Wiki and HotpotQA, where BM25 candidates already contain most evidence. Larger Qwen rerankers and Open-Jev 9B/27B were not run.
- **Which discriminator merits the licence/admission review:** Qwen3-Reranker (Apache-2.0, no adapter or training-data caveat) is the only one with usable evidence here. Open-Jev-2B is declared Apache-2.0 but carries the wikispeedia training-data caveat, was worse than BM25 on Chinese (R@10 83.8 against 96.7) and costs 11 min per MuSiQue question on this hardware; it does not merit priority.
- **Phase 2 cost estimate from M4:** about 3.7 M tokens and about 25 h (reference only; Phase 2 is not run).
