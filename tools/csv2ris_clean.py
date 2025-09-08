#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert cleaned titles_abstracts.csv to RIS format for VOSviewer
Output: data/vosviewer/papers_clean.ris
"""

import pandas as pd
from pathlib import Path

SRC = Path("data/vosviewer/titles_abstracts_clean.csv")  # atau titles_abstracts.csv
OUT = Path("data/vosviewer/papers_clean.ris")

def main():
    if not SRC.exists():
        raise FileNotFoundError(f"File not found: {SRC}")

    df = pd.read_csv(SRC)

    # pastikan kolom minimal ada
    for col in ["Title", "Abstract"]:
        if col not in df.columns:
            raise ValueError(f"Missing column: {col}")

    lines = []
    for _, row in df.iterrows():
        title = str(row.get("Title", "")).strip()
        abstr = str(row.get("Abstract", "")).strip()
        kw = str(row.get("Author Keywords", "")).strip()
        year = str(row.get("Year", "")).strip()
        doi = str(row.get("DOI", "")).strip()

        lines.append("TY  - JOUR")  # tipe dokumen
        if title:
            lines.append(f"TI  - {title}")
        if abstr:
            lines.append(f"AB  - {abstr}")
        if kw:
            for k in kw.split(";"):
                lines.append(f"KW  - {k.strip()}")
        if year:
            lines.append(f"PY  - {year}")
        if doi:
            lines.append(f"DO  - {doi}")
        lines.append("ER  - ")  # end record
        lines.append("")  # baris kosong

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] RIS Cleaned → {OUT} ({len(df)} records)")

if __name__ == "__main__":
    main()
