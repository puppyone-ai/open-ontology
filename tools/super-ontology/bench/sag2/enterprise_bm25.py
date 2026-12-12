#!/usr/bin/env python3
"""EnterpriseRAG-Bench small tiers, zero-model: SAG2's BM25 path and the oo-docs bm25/1 channel.

Tiers are OUR reconstruction (official nested tier lists were not available): tier A = every gold document of the 470
labelled questions (722) plus seeded random distractors up to 1,144; tier B = tier A plus more distractors up to 3,000.
Metric: document-level R@10 (macro over questions) and AE@10, one run.
  enterprise_bm25.py --bin sag2_corpus --out OUT.json [--seed N]
"""
import argparse, json, os, random, subprocess, sys, time
from pathlib import Path
import pyarrow.parquet as pq
SAG2 = os.path.expanduser("~/.cache/super-ontology-bench/sag-benchmark/sag2")
sys.path.insert(0, SAG2 + "/scripts")
from sag2 import CorpusIndex  # noqa: E402
E = Path(os.path.expanduser("~/.cache/super-ontology-bench/enterprise"))
TIERS = {"A_1144": 1144, "B_3000": 3000}


def sc(rows):
    n = len(rows)
    return {"R@10": round(100 * sum(len(set(g) & set(r[:10])) / len(set(g)) for g, r in rows) / n, 2),
            "AE@10": round(100 * sum(set(g) <= set(r[:10]) for g, r in rows) / n, 2)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--bin", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261212); a = ap.parse_args()
    qs = [q for q in pq.read_table(E / "questions.parquet").to_pylist() if q["expected_doc_ids"]]
    gold = {d for q in qs for d in q["expected_doc_ids"]}
    f = pq.ParquetFile(E / "documents.parquet")
    ids = []
    for b in f.iter_batches(columns=["doc_id"], batch_size=50000):
        ids += b.column(0).to_pylist()
    rng = random.Random(a.seed)
    others = sorted(set(ids) - gold); rng.shuffle(others)
    chosen = {}
    prev = sorted(gold)
    for name, size in TIERS.items():
        chosen[name] = prev + others[len(prev) - len(gold): size - len(gold)]
        prev = chosen[name]
    want = set(prev); body = {}
    for b in f.iter_batches(columns=["doc_id", "title", "content"], batch_size=2000):
        for r in b.to_pylist():
            if r["doc_id"] in want: body[r["doc_id"]] = (r["title"] or "", r["content"] or "")
    res = {"seed": a.seed, "questions": len(qs), "gold_docs": len(gold), "runs": 1, "tiers": {}}
    for name, lst in chosen.items():
        corpus = [{"title": body[d][0], "text": body[d][1]} for d in lst]
        t0 = time.perf_counter()
        idx = CorpusIndex(Path(f"/tmp/au_ent_{name}.sqlite"), corpus, f"ent-{name}-{a.seed}", 2200, index_workers=1)
        build = time.perf_counter() - t0
        rows, lat = [], []
        for q in qs:
            t = time.perf_counter()
            hits = idx.retrieve(idx.match_query(q["question"]), set(), 100)
            lat.append(time.perf_counter() - t)
            assert all(1 <= h["document_id"] <= len(lst) for h in hits), (len(lst), max(h["document_id"] for h in hits))
            seen = list(dict.fromkeys(lst[h["document_id"] - 1] for h in hits))
            rows.append((q["expected_doc_ids"], seen))
        sag = sc(rows)
        tmp = f"/tmp/au_ent_{name}.jsonl"
        with open(tmp, "w") as fh:
            for d in lst: fh.write(json.dumps({"path": d, "text": f"# {body[d][0]}\n\n{body[d][1]}\n"}) + "\n")
        pr = subprocess.Popen([a.bin, "--docs", tmp], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL)
        out = {"bm25": [], "graph": []}
        for q in qs:
            pr.stdin.write(json.dumps({"text": q["question"], "k": 10}) + "\n"); pr.stdin.flush()
            o = json.loads(pr.stdout.readline())
            for m in out: out[m].append((q["expected_doc_ids"], o[m]))
        pr.stdin.close()
        res["tiers"][name] = {"docs": len(lst), "sag2_bm25_100_candidates": sag, "sag2_index_build_s": round(build, 1),
                              "sag2_ms_per_question": round(1000 * sum(lat) / len(lat), 1),
                              "oo_bm25_1": sc(out["bm25"]), "oo_graph_walk": sc(out["graph"])}
        print(name, json.dumps(res["tiers"][name]), flush=True)
    json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
