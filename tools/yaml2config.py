import sys, yaml, csv
from pathlib import Path

yml = Path(sys.argv[1])          # e.g., config/domain_and_synonyms.yaml
out_dir = Path("config"); out_dir.mkdir(parents=True, exist_ok=True)

data = yaml.safe_load(open(yml, encoding="utf-8"))

# domain_stopwords.txt
with open(out_dir/"domain_stopwords.txt", "w", encoding="utf-8", newline="\n") as f:
    for w in (data.get("domain_stopwords") or []):
        f.write(str(w).strip().lower()+"\n")

# synonyms_thesaurus.csv
with open(out_dir/"synonyms_thesaurus.csv", "w", encoding="utf-8", newline="\n") as f:
    wr = csv.writer(f, delimiter=";")
    wr.writerow(["label","replace_by"])
    syn = data.get("synonyms") or {}
    for k, v in syn.items():
        wr.writerow([str(k).strip().lower(), str(v).strip().lower()])

print("[OK] Wrote config/domain_stopwords.txt & config/synonyms_thesaurus.csv")
