#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re, sys
from pathlib import Path

def dedupe_repeats(s: str, max_ng=5) -> str:
    if not s: return s
    text = s
    # hapus “X X” untuk n-gram 2..5 (kata/hyphen)
    for n in range(5, 1, -1):
        # (\w+(?:[- ]\w+){n-1}) \s+ \1  →  \1
        pat = re.compile(rf"\b(\w+(?:[- ]\w+){{{n-1}}})\s+\1\b", flags=re.IGNORECASE)
        while True:
            new = pat.sub(r"\1", text)
            if new == text: break
            text = new
    return text

def clean_csv(csv_in: Path, csv_out: Path):
    import pandas as pd
    df = pd.read_csv(csv_in)
    for col in df.columns:
        if col.lower() in ("title","abstract","author keywords","keywords"):
            df[col] = df[col].astype(str).map(dedupe_repeats)
    df.to_csv(csv_out, index=False, encoding="utf-8")
    print(f"[OK] CSV cleaned → {csv_out}")

def clean_ris(ris_in: Path, ris_out: Path):
    txt = Path(ris_in).read_text(encoding="utf-8")
    # hanya bersihkan di baris TI, AB, KW (RIS)
    def repl(m):
        tag, val = m.group(1), m.group(2)
        return f"{tag}- {dedupe_repeats(val)}"
    txt = re.sub(r"^(TI|T1|AB|KW)\- (.*)$", repl, txt, flags=re.MULTILINE)
    Path(ris_out).write_text(txt, encoding="utf-8")
    print(f"[OK] RIS cleaned → {ris_out}")

if __name__ == "__main__":
    # default: bersihkan RIS hasil csv2ris
    inp_csv = Path("data/vosviewer/titles_abstracts.csv")
    out_csv = Path("data/vosviewer/titles_abstracts_clean.csv")
    inp_ris = Path("data/vosviewer/papers_from_csv.ris")
    out_ris = Path("data/vosviewer/papers_fixed.ris")

    if inp_csv.exists():
        clean_csv(inp_csv, out_csv)
    if inp_ris.exists():
        clean_ris(inp_ris, out_ris)
