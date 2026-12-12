# SAG2 measurement, lane AU: interim report (INCOMPLETE)

Status: infrastructure and one smoke run only. No benchmark number below is a
full-run result. Environment: Apple M4 Max, 128 GB, macOS 27.2, torch 2.14.1
(MPS), transformers 5.20.1, Python 3.13.

## What ran
- SAG2 upstream pipeline, local-rerank mode, Qwen3-Reranker-0.6B (bf16, MPS), MuSiQue, first 10 questions, 2 expansions, default parameters, 1 run.

| Method | Discriminator | Dataset (N) | R@1 | R@2 | R@5 | R@10 | AE@10 | Wall / question | Peak RSS |
|---|---|---|---|---|---|---|---|---|---|
| SAG2 BM25 only (same 10 q) | none | MuSiQue (10) | 20.0 | 25.0 | 35.8 | 43.3 | - | - | - |
| SAG2 local, our reproduction | Qwen3-Reranker-0.6B | MuSiQue (10) | 15.8 | 21.7 | 31.7 | 55.0 | 20.0 | about 101 s | 1.56 GB |
| Paper, for reference (not ours) | JEV | MuSiQue (1000) | 34.30 | 62.18 | 80.68 | 86.62 | - | - | - |

N=10 is far too small to compare with the 1000-question paper values; the
interval is wide and this is a pipeline sanity check only.

## Findings
1. Compute: one question costs about 0.63 M scored tokens (3 rounds, 10 evidence passages repeated in every prompt). Measured about 6.2 k tokens/s for 0.6B, so about 28 h per 1000 questions per dataset, about 84 h for three datasets. Open-Jev 2B and larger models are slower still. Full 1000-question runs are not feasible without shared-prefix KV caching, and 4B/8B/9B/27B are not feasible on this host in any reasonable time. Subsets with stated N are the realistic route.
2. Licence: Open-Jev adapters declare Apache-2.0 (see LICENCES.md), unlike the brief; the training-data caveat remains.
3. Our product search (`/v1/docs/search`) is Postgres full text with AND semantics, 300-file scan cap and 16 terms; it cannot be expected to work on an 11,656-passage corpus. Not yet measured.
4. Network to Hugging Face stalled; weights come from ModelScope mirrors at about 1 MB/s.

## Not done (and why)
M1 full runs, Open-Jev runs (2B base still downloading, scorer untested on MPS), M2, M3, M4, Chinese supplement, EnterpriseRAG, Phase 2 estimate: not started beyond the above; compute and download time.
