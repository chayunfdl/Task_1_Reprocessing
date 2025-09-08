#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from pathlib import Path

INP  = Path("data/vosviewer/synonyms_thesaurus_clean.txt")
OUT  = Path("data/vosviewer/synonyms_thesaurus_final.txt")

CANON = {
    "large language model": {
        "llm", "llms", "large-language-model",
        "large language models", "large language model application"
    },
    "gift": {
        "gift giving", "gifts", "gifting", "tips", "donations"
    },
}

def main():
    if not INP.exists():
        print(f"[ERR] Not found: {INP}"); return

    lines = [ln.strip() for ln in INP.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # header paksa benar
    out = ["label;replace by"]
    body = lines[1:] if lines[0].lower().startswith("label;") else lines

    # buang baris terbalik, lalu tambahkan mapping yang benar
    keep = []
    for ln in body:
        if ";" not in ln: continue
        lab, rep = [p.strip().lower() for p in ln.split(";", 1)]
        # buang kalau kanonik muncul di kiri (kebalik)
        if lab in CANON:
            continue
        keep.append((lab, rep))

    # tambahkan kanonik mapping yang benar (hindari duplikat)
    seen = set(keep)
    for canon, variants in CANON.items():
        for v in variants:
            pair = (v, canon)
            if pair not in seen:
                keep.append(pair); seen.add(pair)

    # tulis ulang
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out + [f"{a};{b}" for a,b in keep]))
    print(f"[OK] Thesaurus fixed → {OUT} (rules: {len(keep)})")

if __name__ == "__main__":
    main()
