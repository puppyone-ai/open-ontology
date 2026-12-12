//! Lane AU measurement: the product's shipped full-text search (`GET /v1/docs/search`) over a Drive of one file
//! per passage, queried with benchmark questions (no model). Not an acceptance test.
//!
//! ```text
//! OO_DOCS_TEST_PG_PORT=<port> OO_SAG2_DOCS=<dir of .md> OO_SAG2_QUESTIONS=<jsonl {id,text}> OO_SAG2_OUT=<json> \
//!   cargo test -p oo-docs --locked --test sag2_search -- --ignored --nocapture
//! ```

mod common;
mod sidecar_support;
#[path = "sidecar_support/stack.rs"]
mod stack;

use std::io::BufRead;
use std::path::PathBuf;
use std::time::{Duration, Instant};

use serde_json::{Value, json};
use stack::{Stack, copy_tree};

fn enc(q: &str) -> String {
    q.bytes()
        .map(|b| match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' => (b as char).to_string(),
            _ => format!("%{b:02X}"),
        })
        .collect()
}

#[tokio::test]
#[ignore = "needs OO_DOCS_TEST_PG_PORT, OO_SAG2_DOCS, OO_SAG2_QUESTIONS, OO_SAG2_OUT and docker"]
async fn shipped_search_over_a_passage_drive() {
    let docs = PathBuf::from(std::env::var("OO_SAG2_DOCS").unwrap());
    let qpath = std::env::var("OO_SAG2_QUESTIONS").unwrap();
    let out = PathBuf::from(std::env::var("OO_SAG2_OUT").unwrap());
    let s = Stack::start("sag2_search", 2).await;
    let n = copy_tree(&docs, &s.root);
    let r = s
        .call(
            "POST",
            "/v1/docs/drives",
            Some(&json!({"name": "sag2", "backend": "fs", "model_enabled": false, "config": {"root": s.root.to_str().unwrap()}})),
        )
        .await;
    assert_eq!(r.status, 201, "{}", String::from_utf8_lossy(&r.body));
    let t0 = Instant::now();
    let mut quiet = 0;
    while quiet < 5 && t0.elapsed() < Duration::from_secs(14_400) {
        tokio::time::sleep(Duration::from_secs(2)).await;
        let st = s.states().await;
        let open: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM _oo_docs.job WHERE state IN ('queued', 'running') AND kind IN ('parse', 'extract_rules', 'publish')",
        )
        .fetch_one(&s.pool)
        .await
        .unwrap();
        let moving = st.values().any(|(state, _)| {
            matches!(state.as_str(), "stored" | "queued" | "parsing" | "parsed" | "extracting" | "outdated")
        });
        quiet = if st.len() >= n && open == 0 && !moving { quiet + 1 } else { 0 };
    }
    let ingest = t0.elapsed().as_secs_f64();
    let f = std::fs::File::open(qpath).unwrap();
    let mut rows = Vec::new();
    let t1 = Instant::now();
    for line in std::io::BufReader::new(f).lines() {
        let q: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let text = q["text"].as_str().unwrap();
        let resp = s
            .call("GET", &format!("/v1/docs/search?limit=10&q={}", enc(text)), None)
            .await
            .json();
        let paths: Vec<String> = resp["items"]
            .as_array()
            .map(|a| a.iter().filter_map(|i| i["evidence"][0]["path"].as_str().or_else(|| i["path"].as_str()).map(String::from)).collect())
            .unwrap_or_default();
        let kinds: Vec<String> = resp["items"].as_array().map(|a| a.iter().filter_map(|i| i["kind"].as_str().map(String::from)).collect()).unwrap_or_default();
        rows.push(json!({"id": q["id"], "paths": paths, "kinds": kinds, "truncated": resp["truncated"]}));
    }
    let summary = json!({"files": n, "ingest_seconds": ingest, "query_seconds": t1.elapsed().as_secs_f64(), "rows": rows});
    std::fs::write(out, serde_json::to_string(&summary).unwrap()).unwrap();
}
