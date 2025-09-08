# tools/phrase_matcher.py
import spacy
from spacy.matcher import PhraseMatcher

def build_phrase_matcher(phrases: dict):
    """
    Membangun PhraseMatcher spaCy untuk frasa multi-kata.
    Parameter
    ---------
    phrases : dict
        Mapping frasa -> token pengganti (misal:
        {"large language model": "llm", "virtual gift": "virtual_gift"}).

    Return
    ------
    (nlp, matcher, phrases) : tuple
        nlp blank en, objek PhraseMatcher, dan dict phrases itu sendiri.
    """
    # gunakan model kosong → ringan & cepat
    nlp = spacy.blank("en")
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")

    # buat pattern dari frasa-frasa (LOWER = case-insensitive)
    patterns = [nlp.make_doc(p) for p in phrases.keys()]
    if patterns:
        matcher.add("PHRASES", patterns)
    return nlp, matcher, phrases

def apply_phrase_matcher(text: str, nlp, matcher, phrases: dict) -> str:
    """
    Terapkan PhraseMatcher pada sebuah teks:
      - temukan frasa multi-kata,
      - merge jadi satu token dengan LEMMA = token pengganti,
      - kembalikan string hasil dengan lemma (agar rapi untuk tahap berikutnya).

    Contoh:
      "We study large language model and virtual gifts"
      → "we study llm and virtual_gift"
    """
    doc = nlp(text.lower())
    matches = matcher(doc)
    if matches:
        spans = [doc[start:end] for _, start, end in matches]
        # merge dari kiri ke kanan: urutkan dgn start index agar non-overlap aman
        spans = spacy.util.filter_spans(spans)
        with doc.retokenize() as retok:
            for span in spans:
                replacement = phrases.get(span.text, span.text.replace(" ", "_"))
                retok.merge(span, attrs={"LEMMA": replacement})
    # pakai lemma jika ada; jika tidak, pakai text
    return " ".join([t.lemma_ if t.lemma_ else t.text for t in doc])
