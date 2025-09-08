#!/usr/bin/env python3
# fix_ris.py
import re, sys
from pathlib import Path
from unidecode import unidecode

SRC = Path("papers.ris") if len(sys.argv) < 2 else Path(sys.argv[1])
DST = SRC.with_name(SRC.stem + "_fixed.ris")

def clean_text(s: str) -> str:
    if not s: return ""
    s = re.sub(r'[{}\\]', ' ', s)
    s = re.sub(r'\$[^$]*\$', ' ', s)
    s = unidecode(s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def parse_entries(lines):
    entry, entries = [], []
    for ln in lines:
        if ln.strip().startswith("TY  -"):
            if entry: entries.append(entry)
            entry = [ln]
        else:
            entry.append(ln)
            if ln.strip().startswith("ER  -"):
                entries.append(entry)
                entry = []
    if entry: entries.append(entry)
    return entries

def split_tag_value(line):
    m = re.match(r'^([A-Z0-9]{2})\s*-\s*(.*)$', line.strip())
    return (m.group(1), m.group(2)) if m else (None, line.strip())

def normalize_entry(entry_lines):
    fields = {}
    lists  = {"KW": []}
    current_tag = None
    for raw in entry_lines:
        ln = raw.rstrip("\n")
        if not ln.strip(): 
            continue
        tag, val = split_tag_value(ln)
        if tag is None:
            if current_tag in ("AB","TI","T1"):
                fields[current_tag] = (fields.get(current_tag, "") + " " + ln.strip())
            continue
        current_tag = tag
        val = val.strip()
        if tag == "T1": tag = "TI"
        if tag == "N2": tag = "AB"
        if tag == "Y1": tag = "PY"
        if tag == "DO": tag = "DI"
        if tag in ("DE","ID"): tag = "KW"
        if tag == "KW":
            parts = re.split(r'[;,/]\s*', val) if ("," in val or ";" in val or "/" in val) else [val]
            for p in parts:
                p = clean_text(p.lower())
                if p: lists["KW"].append(p)
            continue
        if tag in ("TI","AB","PY","DI","TY","ER"):
            if tag in fields and fields[tag]:
                fields[tag] = f"{fields[tag]} {val}"
            else:
                fields[tag] = val
        else:
            fields[tag] = val if val else fields.get(tag,"")
    if "TI" in fields: fields["TI"] = clean_text(fields["TI"])
    if "AB" in fields: fields["AB"] = clean_text(fields["AB"])
    if "PY" in fields:
        m = re.search(r'(\d{4})', fields["PY"])
        fields["PY"] = m.group(1) if m else ""
    kws, seen = [], set()
    for k in lists["KW"]:
        if k and k not in seen:
            kws.append(k); seen.add(k)
    lists["KW"] = kws
    return fields, lists

def format_entry(fields, lists):
    out = []
    out.append(f"TY  - {fields.get('TY','JOUR')}")
    if fields.get("TI"): out.append(f"TI  - {fields['TI']}")
    if fields.get("AB"): out.append(f"AB  - {fields['AB']}")
    for kw in lists.get("KW", []):
        out.append(f"KW  - {kw}")
    if fields.get("PY"): out.append(f"PY  - {fields['PY']}")
    if fields.get("DI"): out.append(f"DI  - {fields['DI']}")
    out.append("ER  -")
    return "\n".join(out) + "\n"

def main():
    if not SRC.exists():
        print(f"[ERR] File tidak ditemukan: {SRC}")
        sys.exit(1)
    lines = SRC.read_text(encoding="utf-8", errors="ignore").splitlines()
    entries = parse_entries(lines)
    fixed = []
    for ent in entries:
        fields, lists = normalize_entry(ent)
        fixed.append(format_entry(fields, lists))
    DST.write_text("".join(fixed), encoding="utf-8", newline="\n")
    print(f"[OK] Wrote cleaned RIS → {DST}")

if __name__ == "__main__":
    main()
