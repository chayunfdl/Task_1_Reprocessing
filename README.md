# 📊 Task_1_Reprocessing  
**Bibliometric & Text-Mining Pipeline**  


👤 **Nama**  : Chayun Fadila  
🆔 **NRP**   : 6026242011  
📚 **Mata Kuliah** : Pengolahan Data Multimedia  

---

## 🌐 Fitur Utama
- 🔄 **Konversi .bib → .csv** (judul, abstrak, keywords, tahun, doi)  
- 🧹 **Preprocessing NLP**: tokenisasi (NLTK, spaCy, Gensim), stopwords, stemming, lemmatization, synonyms  
- 📈 **Evaluasi**: jumlah token, vocab size, OOV rate  
- 📤 **Ekspor untuk VOSviewer**: `papers_clean.ris` atau `titles_abstracts.csv`, `synonyms_thesaurus.txt`  

---

## 📂 Struktur Folder

```bash
Task_1_Reprocessing/
├─ data/
│ ├─ raw/ # input awal (papers.bib / papers.csv)
│ ├─ interim/ # data sementara
│ ├─ processed/ # hasil preprocessing
│ └─ vosviewer/ # output untuk VOSviewer (CSV, RIS, thesaurus)
├─ config/
│ ├─ domain_and_synonyms.yaml # master config
│ ├─ domain_stopwords.txt # hasil generate
│ └─ synonyms_thesaurus.csv # hasil generate
├─ reports/
│ ├─ figures/ # hasil evaluasi & grafik
│ └─ research_gaps.md
├─ tools/
│ ├─ yaml2config.py # generator config
│ └─ csv2ris_clean.py # konversi CSV → RIS
└─ pipeline.py
```

---

## ⚡ Cara Menjalankan

### 🔧 1. Buat config dari YAML
```bash
python tools/yaml2config.py config/domain_and_synonyms.yaml
```
### 📂 2. Konversi .bib → .csv
```bash
python pipeline.py bib2csv --bib data/raw/papers.bib --csv data/raw/papers.csv
```
### 🧹 3. Preprocessing teks
```bash
python pipeline.py preprocess --input data/raw/papers.csv --outdir data --use_spacy_lemma
```
### 📤 4. Ekspor untuk VOSviewer
```bash
python pipeline.py export-vosviewer --outdir data
```
### 🗂️ 5. convert ke RIS
```bash
python tools/csv2ris_clean.py
```

---

## 📥 File untuk VOSviewer
Data file:
titles_abstracts_clean.csv
atau papers_clean.ris

Thesaurus file:
synonyms_thesaurus.txt (hasil cleaning dari config)

---

## ⚙️ Instalasi Dependensi

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```
