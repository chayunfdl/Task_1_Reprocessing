from pathlib import Path

path = Path("data/vosviewer/synonyms_thesaurus.txt")

lines = path.read_text(encoding="utf-8").splitlines()
if lines and "replace_by" in lines[0].lower():
    lines[0] = "label;replace by"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("[OK] Header diperbaiki:", path)
else:
    print("[INFO] Header sudah benar atau file kosong")
