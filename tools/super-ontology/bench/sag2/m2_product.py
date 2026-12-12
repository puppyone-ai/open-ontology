#!/usr/bin/env python3
"""M2: score the product's shipped /v1/docs/search on a Drive with one file per passage.

  m2_product.py --dataset musique|2wikimultihopqa|hotpotqa [--limit N] --work DIR --out OUT.json
  m2_product.py --chinese --work DIR --out OUT.json     (the frozen Chinese supplement)
Starts one labelled Postgres container, runs the ignored `sag2_search` test, scores with SAG2's rule.
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools/oo-test")); sys.dont_write_bytecode = True
import super_ontology_l2 as l2  # noqa: E402
SAG2 = os.path.expanduser("~/.cache/super-ontology-bench/sag-benchmark/sag2")
sys.path.insert(0, SAG2 + "/scripts")
l2.LANE = "oo.lane=super-ontology-au"


def score(rows):
    n = len(rows); out = {}
    for k in (1, 2, 5, 10):
        out[f"R@{k}"] = round(100 * sum(len(set(g) & set(r[:k])) / len(set(g)) for g, r in rows) / n, 2)
        out[f"AE@{k}"] = round(100 * sum(set(g) <= set(r[:k]) for g, r in rows) / n, 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--chinese", action="store_true")
    ap.add_argument("--limit", type=int); ap.add_argument("--work", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    work = Path(a.work); docs = work / "docs"; docs.mkdir(parents=True, exist_ok=True)
    qs = []
    if a.chinese:
        base = REPO / "testing/super-ontology"
        for rel in (REPO / "testing/super-ontology/bench/sag2/chinese/corpus-files.txt").read_text().split("\n"):
            if rel:
                (docs / (rel.replace("/", "__") + ("" if rel.endswith(".md") else ".md"))).write_text((base / rel).read_text())
        for l in (base / "bench/sag2/chinese/questions.jsonl").read_text().splitlines():
            r = json.loads(l)
            gold = [p.replace("/", "__") + ("" if p.endswith(".md") else ".md") for p in r["supporting"]]
            qs.append({"id": r["id"], "text": r["question"], "gold": gold})
    else:
        from benchmark_data import DatasetLoader
        ld = DatasetLoader(a.dataset, SAG2 + "/dataset")
        dl = ld.get_docs(); pid = {d: f"d{i}.md" for i, d in enumerate(dl)}
        for d in dl:
            t, _, x = d.partition("\n"); (docs / pid[d]).write_text(f"# {t}\n\n{x}\n")
        for r in ld.get_question_records()[: a.limit]:
            qs.append({"id": r["id"], "text": r["question"], "gold": [pid[g] for g in r["gold_docs"]]})
    qf = work / "q.jsonl"; qf.write_text("\n".join(json.dumps({"id": q["id"], "text": q["text"]}, ensure_ascii=False) for q in qs) + "\n")
    raw = work / "raw.json"
    run_id = time.strftime("%Y%m%d-%H%M%S")
    ev = l2.Evidence(work / "evidence", run_id); pg = l2.Postgres(ev, run_id)
    try:
        pg.start()
        env = dict(os.environ, OO_DOCS_TEST_PG_PORT=str(pg.port), OO_SAG2_DOCS=str(docs), OO_SAG2_QUESTIONS=str(qf), OO_SAG2_OUT=str(raw))
        p = subprocess.run(["cargo", "test", "-p", "oo-docs", "--locked", "--test", "sag2_search", "--", "--ignored", "--nocapture", "--test-threads=1"],
                           cwd=REPO, env=env, capture_output=True, text=True)
        if p.returncode: print((p.stdout + p.stderr)[-2000:]); raise SystemExit("test failed")
    finally:
        pg.stop()
    res = json.loads(raw.read_text())
    byid = {r["id"]: r for r in res["rows"]}
    rows, empty, trunc = [], 0, 0
    for q in qs:
        r = byid[q["id"]]
        seen = list(dict.fromkeys(Path(x).name for x in r["paths"]))
        empty += not seen; trunc += bool(r["truncated"])
        rows.append((q["gold"], seen))
    out = {"n": len(qs), "files": res["files"], "runs": 1, "ingest_s": round(res["ingest_seconds"], 1),
           "ms_per_question": round(1000 * res["query_seconds"] / len(qs), 1), "questions_with_no_hit": empty,
           "truncated_responses": trunc, **score(rows)}
    json.dump(out, open(a.out, "w"), indent=1); print(json.dumps(out))


main()
