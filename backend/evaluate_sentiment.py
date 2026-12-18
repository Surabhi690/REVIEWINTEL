"""Measures the sentiment backends against reviews that a person has labelled.

    python evaluate_sentiment.py labelled.csv [--backend lexicon|transformer|both]

The CSV needs a `text` column and a `label` column (positive, negative, neutral or mixed). Nothing here is
a published accuracy: the numbers describe only the file you give it, so use reviews like the ones you
care about, labelled by someone other than the model being tested. Under about 100 reviews, or with fewer
than 20 of a class, the numbers are too noisy to compare backends.
"""
import argparse
import sys

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from app.ai import sentiment
from app.config import get_settings

CLASSES = ["positive", "negative", "neutral", "mixed"]


def run(name: str, texts: list[str], truth: list[str]) -> None:
    get_settings().sentiment_backend = name
    state = sentiment.status()
    if state["active"] != name:
        print(f"\n{name}: SKIPPED. {state['fallback_reason']}")
        return
    predicted = [sentiment.classify(t)["label"] for t in texts]
    labels = [c for c in CLASSES if c in set(truth) | set(predicted)]
    precision, recall, f1, support = precision_recall_fscore_support(truth, predicted, labels=labels, zero_division=0)
    accuracy = sum(p == t for p, t in zip(predicted, truth)) / len(truth)
    print(f"\n{name} ({state['model']}): accuracy {accuracy:.3f} on {len(truth)} reviews, macro F1 {f1.mean():.3f}")
    print(f"  {'class':10}{'precision':>10}{'recall':>8}{'F1':>7}{'n':>6}")
    for row in zip(labels, precision, recall, f1, support):
        print(f"  {row[0]:10}{row[1]:>10.3f}{row[2]:>8.3f}{row[3]:>7.3f}{row[4]:>6}")
    print("  rows = true label, columns = predicted:", labels)
    for label, row in zip(labels, confusion_matrix(truth, predicted, labels=labels)):
        print(f"  {label:10}", *(f"{n:>6}" for n in row))
    if "mixed" not in truth and "mixed" in predicted:
        print("  Note: your labels have no 'mixed' class, so every 'mixed' prediction counts as an error here.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--backend", choices=["lexicon", "transformer", "both"], default="both")
    args = ap.parse_args()
    data = pd.read_csv(args.csv).dropna(subset=["text", "label"])
    data["label"] = data["label"].astype(str).str.strip().str.lower()
    bad = sorted(set(data["label"]) - set(CLASSES))
    if bad:
        print(f"Unknown labels in the file: {bad}. Use {CLASSES}.")
        return 2
    print(f"{len(data)} labelled reviews: {data['label'].value_counts().to_dict()}")
    if len(data) < 100 or data["label"].value_counts().min() < 20:
        print("WARNING: too few reviews for these numbers to mean much.")
    for name in (["lexicon", "transformer"] if args.backend == "both" else [args.backend]):
        run(name, data["text"].astype(str).tolist(), data["label"].tolist())
    return 0


if __name__ == "__main__":
    sys.exit(main())
