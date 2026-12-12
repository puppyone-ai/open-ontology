#!/usr/bin/env python3
"""Run upstream SAG2's own runner with Open-Jev as the local discriminator (no upstream file is edited).

  run_open.py <run_sag2_benchmark.py args...> --model-path <open-jev checkpoint dir>
Only `--mode local` is meaningful; the upstream LocalReranker/LocalScorer are swapped for ours.
Env: HF_HOME and HF_HUB_OFFLINE must point at the cache holding the Qwen3.5 base; PYTHONPATH must contain the Open-Jev checkout.
"""
import os, sys
SAG2 = os.path.expanduser("~/.cache/super-ontology-bench/sag-benchmark/sag2")
sys.path.insert(0, SAG2 + "/scripts")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import local_reranker, open_scorers  # noqa: E402
local_reranker.LocalReranker = open_scorers.OpenJevEngine
local_reranker.LocalScorer = open_scorers.OpenJevScorer
import run_sag2_benchmark  # noqa: E402
run_sag2_benchmark.main()
