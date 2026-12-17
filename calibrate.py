"""Fit the confidence mapping only on predictions for held-out files."""
from collections import Counter

import numpy as np
from scipy.optimize import minimize
from sklearn.model_selection import StratifiedKFold
from threadpoolctl import threadpool_limits

from classifier import Classifier, Reference, decide
from settings import DEFAULT_THRESHOLD, FALLBACK, FOLDERS, LABELS, MODELS


def splits(labels, seed=27):
    split = StratifiedKFold(5, shuffle=True, random_state=seed)
    return split.split(labels, labels)


def fit(vectors, labels, text):
    if any(np.sum(labels == name) < 5 for name in FOLDERS):
        raise ValueError("校准需要每个示例文件夹至少 5 张图片")
    targets = (labels[:, None] == np.array(LABELS)).astype(float)
    features = np.zeros((len(labels), len(LABELS), 5))
    for train, test in splits(labels):
        ref = Reference(vectors[train], labels[train], text)
        features[test], _ = ref.features(vectors[test])

    def loss(weights):
        logits = features @ weights
        return (np.logaddexp.reduce(np.c_[logits, np.zeros(len(labels))], axis=1).sum()
                - (targets * logits).sum() + 0.5 * np.sum(weights[1:]**2))

    result = minimize(loss, np.zeros(features.shape[-1]), method="L-BFGS-B",
                      bounds=[(None, None)] + [(0, None)] * (features.shape[-1] - 1))
    if not result.success:
        raise RuntimeError(result.message)
    return result.x


def validate():
    with np.load(MODELS / "examples.npz") as data, np.load(MODELS / "prompts.npz") as prompts:
        vectors, labels, text = data["vectors"], data["labels"], prompts["vectors"]
    held_out = []
    repetitions = 5
    for seed in range(repetitions):
        for train, test in splits(labels, seed):
            weights = fit(vectors[train], labels[train], text)
            ref = Reference(vectors[train], labels[train], text)
            model = Classifier(ref, weights)
            held_out.extend(zip(labels[test], model.scores(vectors[test])))
    print("Repeated 5-fold evaluation:", repetitions, "runs,", len(held_out), "predictions")
    print("Held-out top-1, excluding normal:",
          sum(y == LABELS[np.argmax(s)] for y, (s, _) in held_out), "/",
          repetitions * sum(labels != FALLBACK))
    for threshold in sorted({20, 25, 30, 35, 40, 45, 50, 60, 65, 70, 75, 80, 85, 90, 95, DEFAULT_THRESHOLD}):
        predictions = [(y, decide(s, sim, threshold)) for y, (s, sim) in held_out]
        accept = [(y, r.label) for y, r in predictions if r.label != FALLBACK]
        correct = sum(a == b for a, b in accept)
        print(f"{threshold}%: {correct}/{len(accept)} precision {correct/max(len(accept), 1):.1%}",
              "false accepts from normal", sum(a == FALLBACK for a, _ in accept))
        if threshold == DEFAULT_THRESHOLD:
            print(Counter(accept))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        validate()
