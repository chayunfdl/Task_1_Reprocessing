#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Perapihan VOSviewer thesaurus:
- Pastikan header persis: 'label;replace by'
- Hapus komentar / baris kosong
- Deteksi delimiter (',' atau ';')
- Normalisasi lowercase, trim
- Buang baris label == replace_by
- Buang baris yang LABEL-nya adalah salah satu TARGET (canonical term)
  → canonical term hanya boleh muncul di kolom 'replace by'
- Deduplicate baris
- (Opsional) Tambah aturan minimal untuk LLM & gift jika belum ada
"""

from pathlib import Path
import argparse

def read_rows(path: Path):
    raw = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    raw = [ln for ln in raw if ln and not ln.startswith("#")]
    if not raw: return [], ";"
    delim = ";" if ";" in raw[0].lower() else ","
    return raw, delim

def parse_rows(raw, delim):
    header = raw[0].strip().lower()
    body = raw[1:]
    rows = []
    for ln in body:
        if delim not in ln: continue
        a, b = ln.split(delim, 1)
        lab = a.strip().lower()
        rep = b.strip().lower()
        if lab and rep:
            rows.append((lab, rep))
    return header, rows

def write_out(out_path: Path, rows):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("label;replace by\n")
        for lab, rep in rows:
            f.write(f"{lab};{rep}\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default="data/vosviewer/synonyms_thesaurus.txt")
    ap.add_argument("--out", dest="out", default="data/vosviewer/synonyms_thesaurus_clean.txt")
    ap.add_argument("--add-defaults", action="store_true",
                    help="Tambahkan aturan LLM & gift minimum bila belum ada")
    args = ap.parse_args()

    inp = Path(args.inp)
    if not inp.exists():
        print(f"[ERR] File tidak ditemukan: {inp}")
        return

    raw, delim = read_rows(inp)
    if not raw:
        print("[WARN] File kosong.")
        write_out(Path(args.out), [])
        return

    header, rows = parse_rows(raw, delim)

    # kumpulkan target (canonical)
    targets = {rep for _, rep in rows}

    # 1) buang baris label==rep
    rows = [(lab, rep) for (lab, rep) in rows if lab != rep]

    # 2) buang baris yang LABEL-nya adalah salah satu TARGET (canonical)
    #    → canonical term hanya boleh di kolom 'replace by'
    rows = [(lab, rep) for (lab, rep) in rows if lab not in targets]

    # 3) dedup
    seen = set()
    cleaned = []
    for lab, rep in rows:
        key = (lab, rep)
        if key not in seen:
            seen.add(key)
            cleaned.append((lab, rep))

    # 4) opsional: tambahkan aturan minimal LLM & gift
    if args.add_defaults:
        must_have = [
            ("llm", "large language model"),
            ("llms", "large language model"),
            ("large-language-model", "large language model"),
            ("large language models", "large language model"),
            ("large language model application", "large language model"),
            ("large language model large language model", "large language model"),

            ("gift giving", "gift"),
            ("gifting", "gift"),
            ("gifts", "gift"),
            ("tips", "gift"),
            ("donations", "gift"),
        ]
        for lab, rep in must_have:
            if (lab, rep) not in seen and lab not in targets:
                cleaned.append((lab, rep))
                seen.add((lab, rep))

    outp = Path(args.out)
    write_out(outp, cleaned)
    print(f"[OK] Thesaurus cleaned → {outp}")
    print(f"[INFO] Total rules: {len(cleaned)}")

if __name__ == "__main__":
    main()
