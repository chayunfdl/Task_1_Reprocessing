#!/usr/bin/env python3
# csv2ris.py — robust CSV → RIS for VOSviewer
import csv, re, sys
from pathlib import Path

try:
    from unidecode import unidecode
except Exception:
    unidecode = lambda s: s  # fallback if unidecode not installed

def clean_text(s: str) -> str:
    if not s: return ""
    s = re.sub(r'[{}\\]', ' ', s)         # remove braces/backslashes
    s = re.sub(r'\$[^$]*\$', ' ', s)      # remove inline LaTeX
    s = unidecode(s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def split_keywords(k: str):
    if not k: return []
    parts = re.split(r'[;,\|/]\s*', k.strip())
    out, seen = [], set()
    for p in parts:
        p = clean_text(p).lower()
        if p and p not in seen:
            out.append(p); seen.add(p)
    return out

def normalize_year(y: str) -> str:
    if not y: return ""
    m = re.search(r'(\d{4})', str(y))
    return m.group(1) if m else ""

def pick_col(fieldnames, *cands):
    """case-insensitive, ignore spaces/underscores"""
    if not fieldnames: return None
    norm = { (f or "").strip().lower().replace("_"," ").replace("-"," "): f for f in fieldnames }
    for cand in cands:
        key = cand.strip().lower().replace("_"," ").replace("-"," ")
        if key in norm: return norm[key]
    return None

def autodetect_reader(path: Path):
    txt = path.read_text(encoding="utf-8", errors="ignore")
    sample = txt[:8192]
    dialect = None
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except Exception:
        # fallback: comma
        class D: delimiter = ","
        dialect = D()
    f = open(path, encoding="utf-8", newline="")
    return csv.DictReader(f, dialect=dialect), f, dialect.delimiter

def split_title_abstract(val: str):
    """Attempt to split a combined title+abstract column."""
    if not val: return ("","")
    txt = clean_text(val)
    # heuristik: jika ada "Abstract:" / "ABSTRACT:" / "Abstrak:"
    m = re.search(r'\babstract\s*[:\-]\s*(.+)$', txt, flags=re.I)
    if m:
        title = txt[:m.start()].strip(" -:;")
        abstract = m.group(1).strip()
        return (title, abstract)
    # fallback: jika ada titik panjang (>150 chars) kita belah di titik pertama setelah 8 kata
    if len(txt) > 160:
        parts = re.split(r'(?<=\.)\s+', txt, maxsplit=1)
        if len(parts)==2 and len(parts[0].split())>=8:
            return (parts[0], parts[1])
    # else: anggap semua sebagai Title kalau Abstract kosong
    return (txt, "")

def convert_csv_to_ris(in_csv: Path, out_ris: Path, ty_default="JOUR"):
    if not in_csv.exists():
        raise FileNotFoundError(f"Input CSV not found: {in_csv}")
    out_ris.parent.mkdir(parents=True, exist_ok=True)

    reader, fhandle, delim = autodetect_reader(in_csv)
    try:
        fn = reader.fieldnames or []
        # map berbagai varian header
        col_title = pick_col(fn, "Title", "Document Title", "Article Title", "TI", "title")
        col_ab    = pick_col(fn, "Abstract", "AB", "N2", "abstract")
        col_kw    = pick_col(fn, "Author Keywords", "Keywords", "Author Keywords Plus", "Index Keywords", "DE", "ID", "author_keywords", "author keywords")
        col_year  = pick_col(fn, "Year", "Publication Year", "PY", "Y1", "year", "py")
        col_doi   = pick_col(fn, "DOI", "DI", "Do", "Identifier", "doi", "di")
        col_combo = pick_col(fn, "title_abstract", "Title_abstract", "Title & Abstract", "Title and Abstract")

        if not (col_title or col_ab or col_combo):
            raise ValueError("CSV harus punya minimal kolom Title / Abstract / title_abstract.")

        count = 0
        with open(out_ris, "w", encoding="utf-8", newline="\n") as g:
            for row in reader:
                # ambil Title/Abstract
                TI = clean_text(row.get(col_title, "")) if col_title else ""
                AB = clean_text(row.get(col_ab, "")) if col_ab else ""

                if not TI and not AB and col_combo:
                    TI, AB = split_title_abstract(row.get(col_combo, ""))

                # keywords gabungan
                kws = []
                if col_kw:
                    kws = split_keywords(row.get(col_kw, ""))

                # year & doi
                YR = normalize_year(row.get(col_year, "")) if col_year else ""
                DI = clean_text(row.get(col_doi, "")) if col_doi else ""

                # skip kosong total
                if not any([TI, AB, kws, YR, DI]):
                    continue

                # tulis RIS
                g.write(f"TY  - {ty_default}\n")
                if TI: g.write(f"TI  - {TI}\n")
                if AB: g.write(f"AB  - {AB}\n")
                for kw in kws:
                    g.write(f"KW  - {kw}\n")
                if YR: g.write(f"PY  - {YR}\n")
                if DI: g.write(f"DI  - {DI}\n")
                g.write("ER  -\n")
                count += 1

        print(f"[OK] Delimiter '{delim}' detected. Wrote {count} records → {out_ris}")
    finally:
        fhandle.close()

def main():
    # simple CLI parsing
    args = sys.argv[1:]
    in_csv  = None
    out_ris = None
    ty = "JOUR"
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-i","--in"):
            i += 1; in_csv = Path(args[i])
        elif a in ("-o","--out"):
            i += 1; out_ris = Path(args[i])
        elif a in ("-t","--type"):
            i += 1; ty = args[i].strip().upper()
        else:
            # positional
            if in_csv is None:
                in_csv = Path(a)
            elif out_ris is None:
                out_ris = Path(a)
        i += 1

    if in_csv is None:
        in_csv = Path("data/vosviewer/titles_abstracts.csv")
    if out_ris is None:
        out_ris = Path("data/vosviewer/papers_from_csv.ris")

    convert_csv_to_ris(in_csv, out_ris, ty_default=ty)

if __name__ == "__main__":
    main()
