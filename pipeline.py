#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Task_1_Reprocessing: Bibliometric & Text-Mining Pipeline
Topik: Prediktif Pengaruh Viralitas terhadap Gift pada Streamer TikTok
       Menggunakan LLM & Spatial Attention Graph

Sub-commands:
  - bib2csv           : .bib → .csv + validasi + dedup
  - preprocess        : tokenisasi, stopword, stemming/lemma, synonyms
  - export-vosviewer  : ekspor CSV & thesaurus untuk VOSviewer
  - full              : jalankan berurutan (bib2csv → preprocess → export)

Contoh cepat:
  python pipeline.py full --bib data/raw/papers.bib --outdir data --min_papers 50 \
      --use_spacy_lemma --stemmer snowball --fuzzy_dedup
"""
from __future__ import annotations

import argparse, re, csv, hashlib, logging
from pathlib import Path
from typing import List, Dict, Tuple
import pandas as pd
import numpy as np
from tqdm import tqdm
from unidecode import unidecode

# NLP libs (offline)
import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer, SnowballStemmer, WordNetLemmatizer
from difflib import SequenceMatcher

import spacy
from tools.phrase_matcher import build_phrase_matcher, apply_phrase_matcher
from gensim.utils import simple_preprocess
import bibtexparser
import emoji

# ---------------- Logging ----------------
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
log = logging.getLogger("Task_1_Reprocessing")

# ---------------- Utils ----------------
def ensure_outdirs(root: Path):
    (root/'interim').mkdir(parents=True, exist_ok=True)
    (root/'processed').mkdir(parents=True, exist_ok=True)
    (root/'vosviewer').mkdir(parents=True, exist_ok=True)
    (Path('reports')/'figures').mkdir(parents=True, exist_ok=True)

def normalize_unicode(text: str) -> str:
    return unidecode(text or "")

def strip_tex(s: str) -> str:
    if not s: return ""
    s = re.sub(r'[{}\\"]', ' ', s)
    s = re.sub(r'\$[^$]*\$', ' ', s)     # remove inline math
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def clean_text_fields(title: str, abstract: str) -> Tuple[str, str]:
    t = normalize_unicode(strip_tex(title))
    a = normalize_unicode(emoji.replace_emoji(strip_tex(abstract), replace=' '))
    return t, a

def kw_split(s: str) -> List[str]:
    if not s: return []
    parts = re.split(r'[;,]\s*', s)
    return [p.strip() for p in parts if p.strip()]

def title_key(t: str) -> str:
    t = t.lower()
    t = re.sub(r'[^a-z0-9]+', ' ', t)
    t = re.sub(r'\b(the|a|an|of|and|for|to|on|in|with)\b', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t

# ---------------- .bib → DataFrame ----------------
def read_bib(path: Path) -> pd.DataFrame:
    with open(path, 'r', encoding='utf-8') as f:
        bibdb = bibtexparser.load(f)
    rows = []
    for e in bibdb.entries:
        title = e.get('title','')
        abstract = e.get('abstract','')
        keywords = e.get('keywords','') or e.get('keyword','')
        year = e.get('year','')
        doi = e.get('doi','')
        t, a = clean_text_fields(title, abstract)
        rows.append({
            'title': t,
            'abstract': a,
            'keywords': '; '.join(kw_split(keywords)),
            'year': year,
            'doi': doi
        })
    return pd.DataFrame(rows)

def write_csv(df: pd.DataFrame, out_csv: Path):
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False, encoding='utf-8')
    log.info("CSV saved: %s", out_csv)

# ---------------- Validasi & Dedup ----------------
def validate_df(df: pd.DataFrame) -> pd.DataFrame:
    required = ['title','abstract']
    for r in required:
        if r not in df.columns:
            raise ValueError(f"Missing column '{r}' in input")
    df['title'] = df['title'].fillna('').astype(str)
    df['abstract'] = df['abstract'].fillna('').astype(str)
    if 'keywords' not in df.columns:
        df['keywords'] = ''
    return df

def deduplicate_df(df: pd.DataFrame, fuzzy: bool=False, fuzzy_threshold: float=0.93) -> pd.DataFrame:
    keys = df['title'].map(title_key)
    df = df.copy()
    df['_key'] = keys
    df = df.drop_duplicates('_key', keep='first')  # exact key dedup
    if fuzzy:
        kept, seen = [], []
        for i, row in df.iterrows():
            k = row['_key']
            if any(SequenceMatcher(None, k, sj).ratio() >= fuzzy_threshold for sj in seen):
                continue
            kept.append(i); seen.append(k)
        df = df.loc[kept]
    df = df.drop(columns=['_key']).reset_index(drop=True)
    return df

# ---------------- YAML config (gabungan stopwords+synonyms) ----------------
def load_yaml_config(yaml_path: str | Path = "config/domain_and_synonyms.yaml"):
    """
    Return dict {"domain_stopwords": [...], "synonyms": {label: replace_by, ...}}
    If YAML not exists/invalid, return None (so we fallback).
    """
    try:
        import yaml
    except Exception:
        return None

    p = Path(yaml_path)
    if not p.exists():
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        # normalize
        dom = cfg.get("domain_stopwords") or []
        syn = cfg.get("synonyms") or {}
        dom = [str(x).strip().lower() for x in dom if str(x).strip()]
        syn = {str(k).strip().lower(): str(v).strip().lower()
               for k, v in syn.items() if str(k).strip() and str(v).strip()}
        return {"domain_stopwords": dom, "synonyms": syn}
    except Exception as e:
        log.warning("YAML config not loaded (%s). Fallback to txt/csv.", e)
        return None

# ---------------- Stopwords & Synonyms (prioritas YAML) ----------------
def load_stopwords(lang='en', include_spacy=True, yaml_path: str | Path = "config/domain_and_synonyms.yaml") -> set:
    nltk.download('stopwords', quiet=True)
    sw = set(stopwords.words('english')) if lang=='en' else set()
    if include_spacy:
        nlp_tmp = spacy.blank('en')
        sw |= set(nlp_tmp.Defaults.stop_words)

    cfg = load_yaml_config(yaml_path)
    if cfg and cfg.get("domain_stopwords"):
        sw |= set(cfg["domain_stopwords"])
        return sw

    dpath = Path('config/domain_stopwords.txt')
    if dpath.exists():
        with open(dpath, 'r', encoding='utf-8') as f:
            dom = {ln.strip().lower() for ln in f if ln.strip()}
            sw |= dom
    return sw

def load_synonyms(csv_path='config/synonyms_thesaurus.csv', yaml_path: str | Path = "config/domain_and_synonyms.yaml") -> Dict[str,str]:
    cfg = load_yaml_config(yaml_path)
    if cfg and cfg.get("synonyms"):
        return cfg["synonyms"]

    # fallback CSV
    m = {}
    p = Path(csv_path)
    if p.exists():
        with open(p, 'r', encoding='utf-8') as f:
            header = f.readline().strip().lower()
            delim = ';' if ';' in header else ','
            f.seek(0)
            rdr = csv.DictReader(f, delimiter=delim)
            for r in rdr:
                lab = (r.get('label') or '').strip().lower()
                rep = (r.get('replace_by') or r.get('replace by') or '').strip().lower()
                if lab and rep:
                    m[lab] = rep
    return m

# ------- Phrase mapping (mengatasi frasa & duplikasi "large language model") ------
def build_phrase_patterns(synmap: Dict[str, str]):
    """Return list of (regex_pattern, replacement) for multi-word labels."""
    pats = []
    # sort descending length to avoid partial overshadowing
    labels = sorted([k for k in synmap.keys() if ' ' in k or '-' in k], key=len, reverse=True)
    for lab in labels:
        rep = synmap[lab]
        # word boundary, allow hyphen or space variants
        token = re.escape(lab).replace(r'\-', '[- ]')
        pat = re.compile(rf'\b{token}\b', flags=re.IGNORECASE)
        pats.append((pat, rep))
    # explicit catcher for duplicated phrases like "X X"
    for lab in list(synmap.keys()):
        if ' ' in lab:
            doubled = f"{lab} {lab}"
            pats.append((re.compile(rf"\b{re.escape(doubled)}\b", re.IGNORECASE), synmap.get(lab, lab)))
    return pats

def phrase_replace(text: str, patterns) -> str:
    out = text
    for pat, rep in patterns:
        out = pat.sub(rep, out)
    return out

# ---------------- Tokenizers ----------------
def tok_nltk(text: str) -> List[str]:
    nltk.download('punkt', quiet=True)
    from nltk import word_tokenize
    return [t for t in word_tokenize(text)]

def tok_spacy(nlp, text: str) -> List[str]:
    doc = nlp(text);  return [t.text for t in doc]

def tok_gensim(text: str) -> List[str]:
    return list(simple_preprocess(text, deacc=True, min_len=2))

# ---------------- Normalization ----------------
def remove_stop(tokens: List[str], stopset: set) -> List[str]:
    return [t for t in tokens if t not in stopset and not t.isdigit() and len(t)>1]

def stem_tokens(tokens: List[str], method='snowball') -> List[str]:
    st = PorterStemmer() if method=='porter' else SnowballStemmer('english')
    return [st.stem(t) for t in tokens]

def lemma_tokens(tokens: List[str], use_spacy=False, nlp=None) -> List[str]:
    if use_spacy and nlp is not None:
        doc = nlp(' '.join(tokens))
        return [t.lemma_ if t.lemma_!='-PRON-' else t.text for t in doc]
    nltk.download('wordnet', quiet=True)
    lem = WordNetLemmatizer()
    return [lem.lemmatize(t) for t in tokens]

def apply_syn(tokens: List[str], synmap: Dict[str,str]) -> List[str]:
    # map synonyms
    mapped = [synmap.get(t, t) for t in tokens]
    # hilangkan duplikat berurutan (contoh: "llm llm" → "llm")
    dedup = []
    for tok in mapped:
        if not dedup or dedup[-1] != tok:
            dedup.append(tok)
    return dedup

# ---------------- Metrics ----------------
def metric_row(name: str, token_lists: List[List[str]]) -> Dict[str, float]:
    total = sum(len(tks) for tks in token_lists)
    vocab = set(t for lst in token_lists for t in lst)
    avg_len = np.mean([len(lst) for lst in token_lists]) if token_lists else 0.0
    return {'name': name, 'total_tokens': int(total), 'vocab_size': int(len(vocab)), 'avg_len': float(avg_len)}

def compute_oov(reference_vocab: set, token_lists: List[List[str]]) -> float:
    all_tokens = [t for lst in token_lists for t in lst]
    oov = [t for t in all_tokens if t not in reference_vocab]
    return round(100.0*len(oov)/max(1,len(all_tokens)), 4)

# ---------------- Core stages ----------------
def stage_bib2csv(bib: Path, csv_out: Path, min_papers=50, fuzzy_dedup=False, fuzzy_thr=0.93) -> Path:
    log.info("Reading .bib: %s", bib)
    df = read_bib(bib)
    log.info("Loaded entries: %d", len(df))
    df = validate_df(df)

    # quality flags
    df['title_len'] = df['title'].str.len()
    df['abstract_len'] = df['abstract'].str.len()
    missing_abs = (df['abstract_len'] < 30).sum()
    if missing_abs > 0:
        log.warning("Abstract sangat pendek/absen pada %d entri. (boleh lanjut, tapi VOSviewer kurang optimal)", missing_abs)

    # dedup
    before = len(df)
    df = deduplicate_df(df, fuzzy=fuzzy_dedup, fuzzy_threshold=fuzzy_thr)
    after = len(df)
    log.info("Deduplicated: %d → %d (removed %d)", before, after, before-after)

    if len(df) < min_papers:
        log.warning("Jumlah paper %d < min_papers %d (lanjut tetap dibuat).", len(df), min_papers)

    write_csv(df, csv_out)
    return csv_out

def stage_preprocess(input_csv: Path, outdir: Path, language='en', stemmer='snowball', use_spacy_lemma=True) -> Dict[str, Path]:
    ensure_outdirs(outdir)
    df = pd.read_csv(input_csv)
    df = validate_df(df)

    # Prepare fields
    df['keywords'] = df['keywords'].fillna('')
    df['text_full'] = (df['title'].fillna('') + '. ' + df['abstract'].fillna('')
                       + np.where(df['keywords'].str.len()>0, '. '+df['keywords'], ''))

    log.info("Loading spaCy model...")
    try:
        nlp = spacy.load('en_core_web_sm', disable=['ner','parser','textcat'])
    except OSError:
        log.error("spaCy model 'en_core_web_sm' belum terpasang. Jalankan: python -m spacy download en_core_web_sm")
        raise

    # load stopwords & synonyms (YAML first)
    stopset = load_stopwords(language, include_spacy=True)
    synmap = load_synonyms()

    # phrase-level normalization before tokenization
    patterns = build_phrase_patterns(synmap)

    tok_nltk_all, tok_spacy_all, tok_gen_all = [], [], []
    for txt in tqdm(df['text_full'], desc="Tokenizing"):
        base = phrase_replace(txt.lower(), patterns)
        tok_nltk_all.append(tok_nltk(base))
        tok_spacy_all.append(tok_spacy(nlp, base))
        tok_gen_all.append(tok_gensim(base))

    # Stopword removal
    t_nltk_sw = [remove_stop(t, stopset) for t in tok_nltk_all]
    t_spacy_sw = [remove_stop(t, stopset) for t in tok_spacy_all]
    t_gen_sw   = [remove_stop(t, stopset) for t in tok_gen_all]

    # Normalization
    stemmed      = [stem_tokens(t, method=stemmer) for t in t_spacy_sw]
    lemmatized   = [lemma_tokens(t, use_spacy=use_spacy_lemma, nlp=nlp) for t in t_spacy_sw]

    # Synonym mapping (token level) — setelah phrase normalization
    stemmed_map  = [apply_syn(t, synmap) for t in stemmed]
    lemma_map    = [apply_syn(t, synmap) for t in lemmatized]

    # Save token-level table (prefer parquet, fallback CSV)
    token_df = pd.DataFrame({
        'tokens_nltk': t_nltk_sw,
        'tokens_spacy': t_spacy_sw,
        'tokens_gensim': t_gen_sw,
        'stemmed': stemmed_map,
        'lemmatized': lemma_map
    })
    token_path = None
    try:
        token_parquet = outdir/'processed'/'cleaned_tokens.parquet'
        token_df.to_parquet(token_parquet, index=False)
        token_path = token_parquet
        log.info("Token data saved to %s", token_parquet)
    except Exception as e:
        token_csv = outdir/'processed'/'cleaned_tokens.csv'
        token_df.to_csv(token_csv, index=False, encoding='utf-8')
        token_path = token_csv
        log.warning("Parquet not available (%s). Saved as CSV instead: %s", e, token_csv)

    # Save text joined
    def join(lst): return " ".join(lst)
    out_text_csv = outdir/'processed'/'cleaned_text.csv'
    pd.DataFrame({
        'title': df['title'],
        'abstract': df['abstract'],
        'keywords': df['keywords'],
        'text_stemmed': [join(x) for x in stemmed_map],
        'text_lemma': [join(x) for x in lemma_map],
        'year': df.get('year',''),
        'doi': df.get('doi','')
    }).to_csv(out_text_csv, index=False, encoding='utf-8')

    # Metrics
    mets = pd.DataFrame([
        metric_row('NLTK(stop)', t_nltk_sw),
        metric_row('spaCy(stop)', t_spacy_sw),
        metric_row('Gensim(stop)', t_gen_sw),
        metric_row(f'Stemming({stemmer})', stemmed_map),
        metric_row('Lemmatization(spaCy)' if use_spacy_lemma else 'Lemmatization(WordNet)', lemma_map)
    ])
    lemma_vocab = set(t for lst in lemma_map for t in lst)
    mets['oov_vs_lemma_%'] = [
        compute_oov(lemma_vocab, t_nltk_sw),
        compute_oov(lemma_vocab, t_spacy_sw),
        compute_oov(lemma_vocab, t_gen_sw),
        compute_oov(lemma_vocab, stemmed_map),
        0.0
    ]
    mets_csv = Path('reports/figures/token_metrics.csv')
    mets.to_csv(mets_csv, index=False)
    log.info("Metrics saved: %s", mets_csv)

    return {'token_path': token_path, 'clean_text_csv': out_text_csv}

def export_vos_thesaurus(src='config/synonyms_thesaurus.csv',
                         out='data/vosviewer/synonyms_thesaurus.txt') -> Path:
    """
    Ekspor thesaurus untuk VOSviewer.
    Wajib header: 'label;replace by' (lowercase, pakai spasi).
    """
    outp = Path(out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(src, 'r', encoding='utf-8') as fsrc, \
         open(outp, 'w', encoding='utf-8', newline='\n') as fout:

        lines = fsrc.read().splitlines()
        fout.write("label;replace by\n")             # header sesuai VOSviewer

        if lines and lines[0].lower().startswith('label;'):
            lines = lines[1:]                        # buang header CSV asal

        for ln in lines:
            ln = ln.strip()
            if not ln: continue
            parts = [p.strip().lower() for p in ln.split(';')]
            if len(parts) >= 2:
                label, replace_by = parts[0], parts[1]
                fout.write(f"{label};{replace_by}\n")

    log.info("VOSviewer thesaurus exported: %s", outp)
    return outp

def stage_export_vosviewer(outdir: Path, from_csv: Path|None=None) -> Tuple[Path, Path]:
    ensure_outdirs(outdir)
    vos_csv = outdir/'vosviewer'/'titles_abstracts.csv'
    if (outdir/'processed'/'cleaned_text.csv').exists():
        df = pd.read_csv(outdir/'processed'/'cleaned_text.csv')
        base = pd.DataFrame({
            'Title': df['title'],
            'Abstract': df['abstract'],
            'Author Keywords': df['keywords'],
            'Year': df.get('year',''),
            'DOI': df.get('doi','')
        })
    elif from_csv:
        raw = pd.read_csv(from_csv)
        raw = validate_df(raw)
        base = pd.DataFrame({
            'Title': raw['title'],
            'Abstract': raw['abstract'],
            'Author Keywords': raw.get('keywords',''),
            'Year': raw.get('year',''),
            'DOI': raw.get('doi','')
        })
    else:
        raise FileNotFoundError("Tidak menemukan sumber untuk ekspor VOSviewer.")
    base.to_csv(vos_csv, index=False, encoding='utf-8')
    log.info("VOSviewer CSV exported: %s", vos_csv)

    th_path = export_vos_thesaurus()
    return vos_csv, th_path

# ---------------- CLI ----------------
def main():
    ap = argparse.ArgumentParser(prog="pipeline.py", description="Task_1_Reprocessing Pipeline")
    sub = ap.add_subparsers(dest='cmd', required=True)

    # bib2csv
    sp1 = sub.add_parser('bib2csv', help='Convert .bib to .csv with validation & dedup')
    sp1.add_argument('--bib', required=True)
    sp1.add_argument('--csv', required=True)
    sp1.add_argument('--min_papers', type=int, default=50)
    sp1.add_argument('--fuzzy_dedup', action='store_true')
    sp1.add_argument('--fuzzy_thr', type=float, default=0.93)

    # preprocess
    sp2 = sub.add_parser('preprocess', help='Run NLP preprocessing pipeline')
    sp2.add_argument('--input', required=True, help='.csv (hasil bib2csv atau manual)')
    sp2.add_argument('--outdir', default='data')
    sp2.add_argument('--language', default='en')
    sp2.add_argument('--stemmer', choices=['porter','snowball'], default='snowball')
    sp2.add_argument('--use_spacy_lemma', action='store_true')

    # export-vosviewer
    sp3 = sub.add_parser('export-vosviewer', help='Export CSV & thesaurus for VOSviewer')
    sp3.add_argument('--outdir', default='data')
    sp3.add_argument('--from_csv', default=None)

    # full
    sp4 = sub.add_parser('full', help='Run: bib2csv → preprocess → export-vosviewer')
    sp4.add_argument('--bib', required=True)
    sp4.add_argument('--outdir', default='data')
    sp4.add_argument('--min_papers', type=int, default=50)
    sp4.add_argument('--language', default='en')
    sp4.add_argument('--stemmer', choices=['porter','snowball'], default='snowball')
    sp4.add_argument('--use_spacy_lemma', action='store_true')
    sp4.add_argument('--fuzzy_dedup', action='store_true')
    sp4.add_argument('--fuzzy_thr', type=float, default=0.93)

    args = ap.parse_args()

    if args.cmd == 'bib2csv':
        stage_bib2csv(Path(args.bib), Path(args.csv),
                      min_papers=args.min_papers,
                      fuzzy_dedup=args.fuzzy_dedup,
                      fuzzy_thr=args.fuzzy_thr)

    elif args.cmd == 'preprocess':
        stage_preprocess(Path(args.input), Path(args.outdir),
                         language=args.language,
                         stemmer=args.stemmer,
                         use_spacy_lemma=args.use_spacy_lemma)

    elif args.cmd == 'export-vosviewer':
        stage_export_vosviewer(Path(args.outdir),
                               Path(args.from_csv) if args.from_csv else None)

    elif args.cmd == 'full':
        outdir = Path(args.outdir)
        ensure_outdirs(outdir)
        csv_out = outdir/'raw'/'papers.csv'
        stage_bib2csv(Path(args.bib), csv_out,
                      min_papers=args.min_papers,
                      fuzzy_dedup=args.fuzzy_dedup,
                      fuzzy_thr=args.fuzzy_thr)
        stage_preprocess(csv_out, outdir,
                         language=args.language,
                         stemmer=args.stemmer,
                         use_spacy_lemma=args.use_spacy_lemma)
        stage_export_vosviewer(outdir, from_csv=csv_out)

if __name__ == '__main__':
    main()
