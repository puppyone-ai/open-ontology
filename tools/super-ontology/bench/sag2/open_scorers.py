"""Pluggable local scorers for the SAG2 benchmark (lane AU).

SAG2 (Zleap-AI/SAG-Benchmark, MIT) asks a discriminator for P(passage supplies
evidence needed to answer the question). Upstream ships a "local" mode with
Qwen3-Reranker. This module adds two more local engines behind the same
LocalReranker/LocalScorer seam, without editing the upstream checkout:

  * OpenJevScorer: Open-Jev (Qwen3.5 base + LoRA + decision head) fed with the
    exact System-One payload SAG2's JevClient builds (state + noul questions).
  * the upstream Qwen engine is used unchanged for Qwen3-Reranker 0.6B/4B/8B.

Nothing here calls a remote API. Scores are probabilities in [0, 1].
"""
import asyncio
import hashlib
import json
import os
import resource
import time
from pathlib import Path

from sag2 import CRITERION, EVIDENCE_SCORE_NOTE, compact_json


class _OfflineTokens:
    """tiktoken substitute: JevClient only needs a rough size estimate."""

    def encode(self, text, disallowed_special=()):
        return range(len(text) // 3)


class OpenJevEngine:
    """Loads an Open-Jev checkpoint and scores System-One requests in-process."""

    model = "open-jev"

    def __init__(self, path, model, backend, device, batch_size):
        import torch

        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        from jev.serving import load_predictor  # Open-Jev checkout on sys.path

        self.device = "mps" if device == "auto" and torch.backends.mps.is_available() else (
            "cpu" if device == "auto" else device)
        self.path = Path(path).resolve(strict=True)
        max_len = int(os.environ.get("SO_BENCH_JEV_MAX_LEN", "16384"))
        t0 = time.perf_counter()
        self.predictor = load_predictor(
            checkpoint=self.path, device=self.device, max_length=max_len,
            batch_size=batch_size, prefix_cache=os.environ.get("SO_BENCH_JEV_PREFIX", "0") == "1",
        )
        self.load_seconds = time.perf_counter() - t0
        self.lock = asyncio.Lock()
        self.config = {
            "model": "open-jev", "checkpoint_dir": self.path.name, "device": self.device,
            "batch_size": batch_size, "max_length": max_len,
            "prefix_cache": self.predictor.prefix_cache,
            "dtype": os.environ.get("JEV_TORCH_DTYPE") or "bfloat16",
            "provenance": {k: v for k, v in self.predictor.provenance.items()},
            "temperature": self.predictor.temperature,
        }

    def predict(self, payload):
        return self.predictor.predict(payload)


def _state_and_questions(query, candidates, evidence):
    """Mirror of sag2.JevClient.score (no-context path): same state, same questions."""
    state_data = {
        "original_question": query,
        "previously_retrieved_evidence": [
            {
                "title": c["title"],
                "passage": c["content"],
                **({"heading": c["heading"]} if c.get("heading") else {}),
                **({"previous_jev_score": c["previous_jev_score"]}
                   if "previous_jev_score" in c else {}),
            }
            for c in evidence
        ],
    }
    if any("previous_jev_score" in c for c in evidence):
        state_data["evidence_score_note"] = EVIDENCE_SCORE_NOTE
    questions = {}
    for c in candidates:
        q = {
            "type": "noul",
            "instructions": {"question": CRITERION, "candidate_title": c["title"],
                             "candidate_passage": c["content"]},
            "criteria": {
                "true": "This candidate itself supplies a necessary fact in a supported answer chain, with the required entity identities and relationships.",
                "false": "The candidate is merely related background, refers to the wrong entity or relationship, or the useful fact occurs only in other context passages.",
            },
        }
        if c.get("heading"):
            q["instructions"]["candidate_heading"] = c["heading"]
        questions[f"candidate_{c['id']}"] = q
    return compact_json(state_data), questions


class OpenJevScorer:
    """Drop-in for upstream LocalScorer: score(query, candidates, evidence)."""

    def __init__(self, engine, directory, protocol="sag2"):
        self.engine, self.directory, self.protocol = engine, Path(directory), protocol

    async def score(self, query, candidates, evidence):
        state, questions = _state_and_questions(query, candidates, evidence)
        ids = list(questions)
        async with self.engine.lock:
            start = time.perf_counter()
            # Chunk so one forward never carries more than batch_size sequences' worth
            # of memory; the predictor already batches, this only bounds request size.
            answers, tokens = {}, 0
            step = 32
            for i in range(0, len(ids), step):
                part = {k: questions[k] for k in ids[i:i + step]}
                resp = await asyncio.to_thread(
                    self.engine.predict, {"state": state, "questions": part})
                answers.update(resp["answers"])
                tokens += resp["usage"]["input_tokens"]
            seconds = time.perf_counter() - start
        scored = []
        for c in candidates:
            p = answers[f"candidate_{c['id']}"]["noul"]
            if not 0 <= p <= 1:
                raise ValueError("invalid Open-Jev probability")
            scored.append(dict(c, jev_score=p, jev_model="local/open-jev"))
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        detail = {"model": "local/open-jev", "candidate_count": len(candidates),
                  "input_tokens": tokens, "output_tokens": 0, "seconds": seconds,
                  "peak_rss_bytes": peak}
        return scored, {"requests": 1, "judgments": len(candidates), "batches": [detail],
                        "input_tokens": tokens, "output_tokens": 0}
