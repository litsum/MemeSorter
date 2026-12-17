"""Rebuild the local example index after editing the example library."""
import tempfile
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from calibrate import fit

from encoder import Encoder
from images import SUPPORTED, prepare_image, sample_frames
from settings import EXAMPLES, FOLDERS, MODELS


def main():
    encoder = Encoder()
    entries = [(label, p) for label in FOLDERS
               for p in sorted((EXAMPLES / label).iterdir())
               if p.is_file() and p.suffix.lower() in SUPPORTED]
    vectors = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(0, len(entries), 16):
            batch = []
            for j, (_, path) in enumerate(entries[i:i+16], i):
                image, _, _ = prepare_image(path, Path(tmp), j)
                batch.append(sample_frames(image))
            vectors.append(encoder.encode(batch))
    out = MODELS / "examples.tmp.npz"
    vectors = np.concatenate(vectors)
    labels = np.array([label for label, _ in entries])
    with np.load(MODELS / "prompts.npz") as text, threadpool_limits(limits=2):
        weights = fit(vectors, labels, text["vectors"])
    np.savez_compressed(out, vectors=vectors, labels=labels, weights=weights)
    out.replace(MODELS / "examples.npz")
    print(encoder.device, len(entries), "examples")


if __name__ == "__main__":
    main()
