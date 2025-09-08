import pandas as pd
from pathlib import Path
import sys

# Cek argumen (input dan output file)
if len(sys.argv) < 3:
    print("Usage: python clean_synonyms.py <input_csv> <output_csv>")
    sys.exit(1)

input_file = Path(sys.argv[1])
output_file = Path(sys.argv[2])

# Baca CSV
df = pd.read_csv(input_file, sep=";")

# Normalisasi label & replace_by
df["label"] = df["label"].astype(str).str.strip().str.lower()
df["replace_by"] = df["replace_by"].astype(str).str.strip()

# Buang duplikat label
df = df.drop_duplicates(subset=["label"], keep="first")

# Buang mapping yang label == replace_by (nggak berguna di thesaurus)
df = df[df["label"] != df["replace_by"].str.lower()]

# Urutkan
df = df.sort_values(["replace_by", "label"], ignore_index=True)

# Pastikan folder output ada
output_file.parent.mkdir(parents=True, exist_ok=True)

# Simpan hasil
df.to_csv(output_file, sep=";", index=False, encoding="utf-8")

print(f"[OK] Thesaurus bersih tersimpan di {output_file}")
