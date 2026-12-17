"""Image encoder shared by indexing and inference. No network or model hub."""
import numpy as np

from settings import MODELS


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


class Encoder:
    def __init__(self, device="auto"):
        import torch

        self.torch = torch
        self.auto = device == "auto"
        if self.auto:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        try:
            self._load(device)
        except RuntimeError:
            if not self.auto or device != "cuda":
                raise
            self._load("cpu")

    def _load(self, device):
        torch = self.torch
        self.device = device
        if device == "cpu":
            torch.set_num_threads(min(6, torch.get_num_threads()))
        # The traced patch embedding explicitly consumes float32 on both devices.
        path = MODELS / "siglip2.pt"
        if not path.is_file() or path.stat().st_size <= 1024:
            raise FileNotFoundError("缺少视觉模型，请在项目目录运行 git lfs pull 后重试")
        self.model = torch.jit.load(str(path), map_location=device).float().eval()
        if device == "cuda":
            torch.set_float32_matmul_precision("high")
        self.batch_size = 24 if device == "cuda" else 6

    def encode(self, samples):
        """One normalized feature per file, each frame has equal weight."""
        try:
            return self._encode(samples)
        except RuntimeError:
            if not self.auto or self.device != "cuda":
                raise
        # Exit the exception handler first to release the failed GPU batch.
        del self.model
        self.torch.cuda.empty_cache()
        self._load("cpu")
        return self._encode(samples)

    def _encode(self, samples):
        torch = self.torch
        frames = np.concatenate(samples)
        vectors = []
        with torch.inference_mode():
            for i in range(0, len(frames), self.batch_size):
                x = torch.from_numpy(frames[i:i+self.batch_size]).to(self.device)
                x = x.permute(0, 3, 1, 2).float() / 127.5 - 1
                vectors.append(self.model(x).float().cpu().numpy())
        groups = np.split(unit(np.concatenate(vectors)), np.cumsum(list(map(len, samples)))[:-1])
        pooled = unit(np.stack([g.mean(0) for g in groups]))
        return unit(pooled.reshape(len(groups), -1))
