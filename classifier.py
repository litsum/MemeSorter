"""Six independent sources of positive examples, with a fixed rejection baseline."""
from dataclasses import dataclass

import numpy as np

from settings import DEFAULT_MIN_GAP, DEFAULT_THRESHOLD, FALLBACK, LABELS, MODELS


@dataclass(frozen=True)
class Prediction:
    label: str
    candidate: str
    score: float
    reason: str


def decide(scores, similarity, threshold, min_gap=DEFAULT_MIN_GAP):
    best, second = np.argsort(scores)[-2:][::-1]
    candidate = LABELS[best]
    value = float(scores[best])
    gap = (value - float(scores[second])) * 100
    if not np.isfinite(value):
        raise ValueError("模型返回了无效分数")
    if similarity < 0.65:
        reason = "与示例库的视觉相似度过低"
    elif value < threshold / 100:
        reason = "第一候选的置信度低于阈值"
    elif gap == 0:
        reason = "前两名同分，无法确定第一候选"
    elif gap + 1e-10 < min_gap:
        reason = f"领先第二名 {gap:.2f} 个百分点，未达到 {min_gap} 个百分点"
    else:
        return Prediction(candidate, candidate, value, "达到置信度要求")
    return Prediction(FALLBACK, candidate, value, reason)


class Reference:
    """Learn a regularized linear predictor on the reference set.

    normal samples carry zero positive targets. They never get an emotion vector.
    """
    def __init__(self, vectors, labels, text):
        self.vectors = vectors.astype(np.float64)
        self.labels = labels
        # The first half of a feature is aligned with the text encoder.
        self.text = text.mean(1) * np.sqrt(2)
        self.width = self.text.shape[1]
        targets = (labels[:, None] == np.array(LABELS)).astype(float)
        self.mean = self.vectors.mean(0)
        self.bias = targets.mean(0)
        centered = self.vectors - self.mean
        gram = centered @ centered.T
        self.coef = centered.T @ np.linalg.solve(
            gram + 0.5 * np.eye(len(gram)), targets - self.bias)
        self.baseline = self.mean[:self.width] @ self.text.T

    def features(self, vectors):
        sim = vectors @ self.vectors.T
        nearest = np.stack([sim[:, self.labels == name].max(1) for name in LABELS], 1)
        negative = sim[:, self.labels == FALLBACK].max(1, keepdims=True)
        image = (vectors - self.mean) @ self.coef + self.bias
        text = vectors[:, :self.width] @ self.text.T - self.baseline
        relative = text - text.mean(1, keepdims=True)
        features = np.stack([np.ones_like(image), image * 5, relative * 100,
                             text * 50, (nearest - negative) * 10], axis=-1)
        return features, sim.max(1)


class Classifier:
    def __init__(self, reference, weights):
        self.reference = reference
        self.weights = weights

    @classmethod
    def load(cls):
        with np.load(MODELS / "examples.npz") as data, np.load(MODELS / "prompts.npz") as text:
            if tuple(text["labels"]) != LABELS:
                raise ValueError("文本标签与模型不一致")
            return cls(Reference(data["vectors"], data["labels"], text["vectors"]), data["weights"])

    def scores(self, vectors):
        features, similarities = self.reference.features(vectors)
        # A fixed, zero-logit abstention option allows all six scores to be low.
        evidence = np.exp(np.clip(features @ self.weights, -50, 50))
        scores = evidence / (1 + evidence.sum(axis=1, keepdims=True))
        return zip(scores, similarities)

    def predict(self, vectors, threshold=DEFAULT_THRESHOLD, min_gap=DEFAULT_MIN_GAP):
        return [decide(row, sim, threshold, min_gap) for row, sim in self.scores(vectors)]
