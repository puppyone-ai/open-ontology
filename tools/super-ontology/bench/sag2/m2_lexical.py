#!/usr/bin/env python3
"""M2 zero-model: score the oo-docs bm25/1 channel (and its passage-entity graph walk) on the SAG2 datasets.

  m2_lexical.py --dataset musique [--limit N] --bin PATH/sag2_corpus --out OUT.json
Uses SAG2's own loader and recall rule (macro R@k over unique source passages, AE@k).
"""
import argparse, json, os, subprocess, sys, time
SAG2 = os.path.expanduser("~/.cache/super-ontology-bench/sag-benchmark/sag2")
sys.path.insert(0, SAG2 + "/scripts")
from benchmark_data import DatasetLoader  # noqa: E402

KS = (1, 2, 5, 10)


def score(rows):
    n = len(rows)
    out = {}
    for k in KS:
        out[f"R@{k}"] = round(100 * sum(len(set(g) & set(r[:k])) / len(set(g)) for g, r in rows) / n, 2)
        out[f"AE@{k}"] = round(100 * sum(set(g) <= set(r[:k]) for g, r in rows) / n, 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--bin", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ld = DatasetLoader(a.dataset, SAG2 + "/dataset")
    docs = ld.get_docs()
    pid = {d: f"d{i}" for i, d in enumerate(docs)}
    recs = ld.get_question_records()[: a.limit]
    tmp = f"/tmp/au_{a.dataset}_docs.jsonl"
    with open(tmp, "w") as f:
        for d in docs:
            title, _, text = d.partition("\n")
            f.write(json.dumps({"path": pid[d], "text": f"# {title}\n\n{text}\n"}, ensure_ascii=False) + "\n")
    t0 = time.perf_counter()
    p = subprocess.Popen([a.bin, "--docs", tmp], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL)
    ready = None
    res = {"bm25": [], "graph": []}
    lat = []
    for r in recs:
        t = time.perf_counter()
        p.stdin.write(json.dumps({"text": r["question"], "k": 10}) + "\n"); p.stdin.flush()
        o = json.loads(p.stdout.readline())
        lat.append(time.perf_counter() - t)
        gold = [pid[g] for g in r["gold_docs"]]
        for m in res:
            res[m].append((gold, o[m]))
    p.stdin.close(); p.wait()
    out = {"dataset": a.dataset, "n": len(recs), "passages": len(docs), "runs": 1,
           "wall_s": round(time.perf_counter() - t0, 1), "ms_per_question": round(1000 * sum(lat) / len(lat), 2),
           **{m: score(res[m]) for m in res}}
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out))


main()
