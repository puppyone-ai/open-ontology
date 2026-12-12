//! SAG2 benchmark driver for the oo-docs lexical channel (lane AU, measurement only, not shipped).
//! `--docs docs.jsonl` (one `{"path","text"}` per passage, the passage id is the path); then stdin, one
//! `{"text":..,"k":N}` per line. Each passage is parsed and normalized into `oo.doc-ir/v1` by the engine and
//! indexed whole in `bm25/1`. Answers `{"bm25":[ids],"graph":[ids]}`: plain BM25, and the passage-entity graph walk
//! (capitalized names of the question are anchors) that the other bench lanes use. No model, integer scores only.
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::io::{BufRead, Write};

use oo_docs::parse::markdown::parse_markdown;
use oo_docs::resolve::normalize::norm;
use oo_docs::vector::lexical::{Index, terms};
use oo_docs::vector::walk::{self, Anchor, Graph};
use serde_json::{Value, json};

const ANCHOR_W: i64 = 1 << 19;
const MAX_DF: usize = 400;

fn names(text: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut run: Vec<&str> = Vec::new();
    let flush = |run: &mut Vec<&str>, out: &mut Vec<String>| {
        if !run.is_empty() {
            let s = run.join(" ");
            if s.chars().filter(|c| c.is_alphabetic()).count() >= 3 {
                out.push(s);
            }
            run.clear();
        }
    };
    for raw in text.split_whitespace() {
        let w = raw.trim_matches(|c: char| !c.is_alphanumeric() && c != '\'' && c != '.');
        let w = w.trim_end_matches('.').trim_end_matches("'s");
        let cap = w.chars().next().is_some_and(char::is_uppercase)
            && w.chars().skip(1).any(char::is_lowercase);
        if cap && !terms(w).is_empty() {
            run.push(w);
        } else {
            flush(&mut run, &mut out);
        }
        if raw.ends_with(['.', ',', ';', ':', '!', '?', '"', ')']) {
            flush(&mut run, &mut out);
        }
    }
    flush(&mut run, &mut out);
    out
}


fn main() {
    let args: Vec<String> = std::env::args().collect();
    let docs = args.iter().position(|a| a == "--docs").and_then(|i| args.get(i + 1)).expect("--docs");
    let mut ids: Vec<String> = Vec::new();
    let mut index = Index::new();
    let mut keyed: Vec<Vec<String>> = Vec::new();
    let f = std::fs::File::open(docs).expect("open docs");
    for line in std::io::BufReader::new(f).lines() {
        let v: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let p = v["path"].as_str().unwrap().to_string();
        let text = v["text"].as_str().unwrap_or("");
        let parsed = parse_markdown(text.as_bytes()).expect("parse");
        let body: Vec<&str> = parsed.ir.blocks.iter().map(|b| b.text.as_str()).collect();
        let body = body.join("\n");
        index.add(&body);
        let ks: BTreeSet<String> = names(&body).iter().map(|n| norm(n)).collect();
        keyed.push(ks.into_iter().collect());
        ids.push(p);
    }
    let np = ids.len();
    let mut next = np as u32;
    let mut eid: HashMap<String, u32> = HashMap::new();
    let mut df: Vec<usize> = Vec::new();
    let mut edges: Vec<(u32, u32)> = Vec::new();
    for (pi, ks) in keyed.iter().enumerate() {
        for k in ks {
            let id = *eid.entry(k.clone()).or_insert_with(|| {
                let id = next;
                next += 1;
                df.push(0);
                id
            });
            df[(id as usize) - np] += 1;
            edges.push((pi as u32, id));
        }
    }
    let mut graph = Graph::new(next as usize);
    for (p, e) in &edges {
        graph.add_edge(*p, *e, 0);
    }
    graph.seal();
    eprintln!("loaded {np} passages, {} entities, {} mentions", eid.len(), edges.len());
    let mut out = std::io::stdout().lock();
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        if line.trim().is_empty() {
            continue;
        }
        let q: Value = serde_json::from_str(&line).unwrap();
        let text = q["text"].as_str().unwrap_or("");
        let k = q["k"].as_u64().unwrap_or(10) as usize;
        let hits = index.search(text, 2000);
        let bm25: Vec<&String> = hits.iter().take(k).map(|(i, _)| &ids[*i as usize]).collect();
        let mut anchors = Vec::new();
        for n in names(text) {
            if let Some(&id) = eid.get(&norm(&n)) {
                if df[id as usize - np] <= MAX_DF {
                    anchors.push(Anchor { nodes: vec![id], relations: vec![] });
                }
            }
        }
        let bm: BTreeMap<u32, i64> = hits.into_iter().collect();
        let ranked = walk::rank(&graph, &anchors, |id| (id as usize) < np, &bm, ANCHOR_W, k);
        let g: Vec<&String> = ranked.iter().map(|x| &ids[x.0 as usize]).collect();
        writeln!(out, "{}", json!({"bm25": bm25, "graph": g, "anchors": anchors.len()})).unwrap();
    }
}
