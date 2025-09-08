#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from pathlib import Path
import re, pandas as pd

CANON = "large language model"

VARIANT_PAT = re.compile(
    r"""
    \b(
       l[.]?l[.]?m[.]?s?              # llm / l.l.m / llms
      |large[-\s]?language[-\s]?model # large-language-model / large language model
      |large\s+language\s+models?     # plural 'models'
    )\b
    """, re.I | re.VERBOSE
)

# “LLM … LLM” dengan pemisah spasi/tanda baca/kurung
DUPLEX_PAT = re.compile(
    rf"(?:\b{re.escape(CANON)}\b)(?:[\s\(\)\[\]{{}}:;,\-\/]+)(?=\b{re.escape(CANON)}\b)",
    re.I
)

def norm(s: str) -> str:
    if not isinstance(s, str): return s
    t = VARIANT_PAT.sub(CANON, s)
    prev = None
    while prev != t:
        prev = t
        t = DUPLEX_PAT.sub(" ", t)                                # LLM [sep] LLM → LLM
        t = re.sub(rf"(\b{re.escape(CANON)}\b)\s+\1\b", r"\1", t, flags=re.I)
    return re.sub(r"\s{2,}", " ", t).strip()

def clean_csv(inp="data/vosviewer/titles_abstracts.csv",
              out="data/vosviewer/titles_abstracts_llm.csv"):
    p = Path(inp)
    if not p.exists(): print(f"[SKIP] {inp} not found."); return
    df = pd.read_csv(p)
    for col in df.columns:
        if col.lower() in ("title","abstract","author keywords","keywords"):
            df[col] = df[col].astype(str).map(norm)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"[OK] CSV cleaned → {out}")

def clean_ris(inp="data/vosviewer/papers_from_csv.ris",
              out="data/vosviewer/papers_llm.ris"):
    p = Path(inp)
    if not p.exists(): print(f"[SKIP] {inp} not found."); return
    txt = p.read_text(encoding="utf-8", errors="ignore")
    def repl(m): return f"{m.group(1)}  - {norm(m.group(2))}"
    txt = re.sub(r"^(TI|T1|AB|KW)\s*-\s*(.*)$", repl, txt, flags=re.M)
    Path(out).write_text(txt, encoding="utf-8")
    print(f"[OK] RIS cleaned → {out}")

if __name__ == "__main__":
    clean_csv()
    clean_ris()
