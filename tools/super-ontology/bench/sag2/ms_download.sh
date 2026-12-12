#!/bin/bash
# Resumable ModelScope download: ms_download.sh <repo> <dest-dir> <file>...
# (Hugging Face transfers stalled on this host; ModelScope mirrors the same Qwen weights.)
set -u
repo="$1"; dest="$2"; shift 2
mkdir -p "$dest"
for f in "$@"; do
  mkdir -p "$dest/$(dirname "$f")"
  for try in $(seq 1 200); do
    curl -sS -L -C - --connect-timeout 20 -y 30 -Y 20000 -o "$dest/$f" \
      "https://www.modelscope.cn/models/$repo/resolve/master/$f" && break
    [ $? -eq 33 ] && rm -f "$dest/$f"
    sleep 3
  done
done
echo done "$repo"
