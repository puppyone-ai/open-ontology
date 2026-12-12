# SAG2 measurement, lane AU: report (interim, runs still in progress)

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

## 2. M1 reproduction with open local discriminators (our reproduction, not the paper's value)

| Discriminator | Dataset (N, first N questions) | R@2 | R@5 | R@10 | AE@10 | wall per question | peak RSS |
|---|---|---|---|---|---|---|---|
| Qwen3-Reranker-0.6B (Apache-2.0) | MuSiQue (10) | 21.7 | 31.7 | 55.0 | 20.0 | 101 s | 1.56 GB |
| (BM25 candidates of the same run) | MuSiQue (10) | 25.0 | 35.8 | 43.3 | - | - | - |
| Paper JEV (1000, not ours) | MuSiQue | 62.18 | 80.68 | 86.62 | - | - | - |
N=100 results for Qwen3-Reranker-0.6B follow in section 2b when the runs finish.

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

- **M1 full 1000 questions**: measured 100 s per question for 0.6B (0.63 M scored tokens per question), so about 28 h per dataset; Open-Jev-2B took 64.5 s per question even on a 41-passage corpus (reference PyTorch kernels for the linear-attention layers on MPS, no flash-linear-attention), so MuSiQue-sized pools would take well over 10 minutes per question. Shared-prefix caching was **not built**; Open-Jev-2B N=100 per dataset is therefore not run (about 17 h or more per dataset).
- **Qwen3-Reranker-4B / 8B, Open-Jev-9B / 27B, elephant-1, KnowLine, bge-reranker-v2-m3**: not run: download about 1 MB/s plus compute (4B about 4x the 0.6B cost, so roughly 110 h per 1000 questions per dataset; 9B about 15x, over 400 h).
- **M3 (ontology-expanded retrieval)**: limited and unscored: only 1 of 1000 MuSiQue questions has all supporting passages inside the 200-passage ontology sample (89 have at least one), so there is nothing meaningful to measure.
- **Full 512k EnterpriseRAG zero-model run**: not run.

## 7. Licences
See LICENCES.md. Open-Jev adapters declare Apache-2.0 on the Hugging Face cards, not undeclared; the training-data caveat (1,700 wikispeedia-v1 rows excluded as redistribution is unconfirmed) stays for the admission review. Checksums: Qwen3-Reranker-0.6B and Qwen3.5-2B weights (ModelScope mirror) and the Open-Jev-2B adapter match the sha256 published on Hugging Face (Qwen3.5-2B against the current main file hash; the pinned-revision tree was not reachable).

## 8. Conclusions so far
- Our system's score: the shipped product search scores about 0 R@10 on all three benchmarks; the library lexical channel scores BM25-level (MuSiQue 52.5, 2Wiki 71.3, HotpotQA 87.0 R@10), far below the paper's SAG2 (86.62 / 97.43 / 99.00).
- Ontology help: the cheap graph walk helps slightly on MuSiQue (+2.6 R@10), neutral elsewhere; the model-built ontology could not be evaluated (M3 limited).
- Open discriminators versus the paper's JEV: only 0.6B was run at small N; no usable gap estimate yet.
- Licence review: Open-Jev-2B is the only candidate that ran, and it did worse than BM25 on Chinese; no evidence yet that it merits admission over Qwen3-Reranker (Apache-2.0, plain).
