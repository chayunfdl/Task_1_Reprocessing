import bibtexparser
import pandas as pd
import re, sys
from pathlib import Path

def clean_tex(s):
    if not s: return ''
    s = re.sub(r'[{}\\"]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def kws_to_list(s):
    if not s: return []
    return [k.strip() for k in re.split(r'[;,]', s) if k.strip()]

def bib_to_csv(bibfile, csvfile):
    with open(bibfile, encoding="utf-8") as f:
        bibdb = bibtexparser.load(f)

    rows = []
    for e in bibdb.entries:
        rows.append({
            "title": clean_tex(e.get("title","")),
            "abstract": clean_tex(e.get("abstract","")),
            "keywords": "; ".join(kws_to_list(e.get("keywords","") or e.get("keyword",""))),
            "year": e.get("year",""),
            "doi": e.get("doi","")
        })
    pd.DataFrame(rows).to_csv(csvfile, index=False, encoding="utf-8")
    print("[OK] CSV saved at:", csvfile)

if __name__ == "__main__":
    bib = sys.argv[1]
    out = Path(bib).with_suffix(".csv")
    bib_to_csv(bib, out)
