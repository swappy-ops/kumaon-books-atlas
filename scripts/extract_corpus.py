"""Extract page-level text from every readable book in the Kumaon Books corpus."""
import glob
import json
import os
import re
import zipfile
import warnings

import pymupdf

warnings.filterwarnings("ignore", category=FutureWarning)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "geo", "corpus.jsonl")
SKIP = ("geo/", "scripts/")


def rel(path):
    return os.path.relpath(path, ROOT).replace("\\", "/")


def clean(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    return text.strip()


def records():
    for path in sorted(glob.glob(os.path.join(ROOT, "**", "*"), recursive=True)):
        if not os.path.isfile(path):
            continue
        r = rel(path)
        if r.startswith(SKIP):
            continue
        ext = os.path.splitext(path)[1].lower()
        if ext == ".pdf":
            try:
                doc = pymupdf.open(path)
                for i, page in enumerate(doc):
                    t = clean(page.get_text("text"))
                    if t:
                        yield {"source": r, "format": "pdf", "page": i + 1, "text": t}
                doc.close()
            except Exception:
                pass
        elif ext == ".zip":
            try:
                with zipfile.ZipFile(path) as z:
                    for n in sorted(x for x in z.namelist() if x.lower().endswith(".txt")):
                        t = clean(z.read(n).decode("utf-8", "replace"))
                        if t:
                            m = re.search(r"(\d+)\.txt$", n)
                            yield {"source": r, "format": "zip-ocr",
                                   "page": int(m.group(1)) + 1 if m else 0,
                                   "leaf": n, "text": t}
            except Exception:
                pass
        elif ext == ".txt":
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                t = clean(f.read())
            if t:
                m = re.search(r"(\d+)\.txt$", r)
                # These loose pages are byte-identical to annas-arch-d0911804c0f2.zip
                # (identifier 319510002276707); attribute them to one logical source
                # so mentions are not double counted.
                src = ("04 Nature and Botany/annas-arch-d0911804c0f2.zip"
                       if "/319510002276707/" in r else r)
                yield {"source": src, "format": "ocr-txt", "leaf": r,
                       "page": int(m.group(1)) + 1 if m else 1, "text": t}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    by_source = {}
    with open(OUT, "w", encoding="utf-8") as out:
        for rec in records():
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            s = by_source.setdefault(rec["source"], {"pages": 0, "chars": 0})
            s["pages"] += 1
            s["chars"] += len(rec["text"])
    with open(os.path.join(ROOT, "geo", "corpus-stats.json"), "w", encoding="utf-8") as f:
        json.dump(by_source, f, indent=2, ensure_ascii=False)
    print("pages:", sum(v["pages"] for v in by_source.values()),
          "chars:", sum(v["chars"] for v in by_source.values()),
          "sources:", len(by_source))


if __name__ == "__main__":
    main()
