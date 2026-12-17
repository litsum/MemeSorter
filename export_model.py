"""One-time offline conversion of google/siglip2-base-patch16-224."""
import hashlib
from pathlib import Path

import numpy as np
import torch
from transformers import SiglipModel, AutoTokenizer

from settings import LABELS, MODELS, ROOT

CHECKSUM = "612923381c76ec5a9bed335d1c48827e3f2e506ac31b044b63b2031fadee6a0b"
PROMPTS = {
    "angry": ["angry", "annoyed and grumpy", "furious, yelling in anger", "生气发怒", "气鼓鼓的，愤怒地大喊"],
    "confused": ["confused", "puzzled with question marks", "bewildered, surprised and questioning", "疑惑不解", "一脸懵，满头问号"],
    "cute": ["adorable and playful", "acting cute", "sweet and affectionate, cuddling", "可爱卖萌", "撒娇，贴贴，摸摸头"],
    "happy": ["happy", "laughing and smiling", "excited and joyful", "开心快乐", "高兴地笑，欢呼雀跃"],
    "sad": ["sad", "crying with tears", "miserable, upset and disappointed", "伤心难过", "委屈地哭，眼泪汪汪"],
    "shy": ["shy", "embarrassed and blushing", "bashful, flushed cheeks", "害羞脸红", "红着脸，不好意思"],
}


class Vision(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.vision = model.vision_model

    def forward(self, pixels):
        # Preserve local visual information as well as the text-aligned embedding.
        out = self.vision(pixels, output_hidden_states=True, return_dict=True)
        return torch.stack((out.pooler_output, out.hidden_states[7].mean(dim=1)), dim=1)


def check(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            digest.update(chunk)
    if digest.hexdigest() != CHECKSUM:
        raise ValueError("权重校验失败，请检查 .build/model.safetensors")


@torch.no_grad()
def main():
    source = ROOT / ".build"
    check(source / "model.safetensors")
    MODELS.mkdir(exist_ok=True)
    torch.set_num_threads(6)
    model = SiglipModel.from_pretrained(
        source, local_files_only=True, use_safetensors=True, attn_implementation="eager"
    ).eval()
    tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True)
    prompts = []
    for label in LABELS:
        en1, en2, en3, zh1, zh2 = PROMPTS[label]
        prompts.extend([f"a {en1} face", f"a sticker of an anime character who is {en2}",
                        f"a reaction meme, {en3}", f"{zh1}的表情包", f"动漫人物，{zh2}"])
    tokens = tokenizer(prompts, padding="max_length", max_length=64, return_tensors="pt")
    text = torch.nn.functional.normalize(model.get_text_features(**tokens), dim=-1)
    np.savez(MODELS / "prompts.npz", vectors=text.numpy().reshape(len(LABELS), -1, 768),
             labels=LABELS)
    vision = Vision(model).eval()
    traced = torch.jit.trace(vision, torch.zeros(1, 3, 224, 224), check_trace=False)
    batch = torch.rand(3, 3, 224, 224)
    torch.testing.assert_close(traced(batch), vision(batch))
    traced.half().save(str(MODELS / "siglip2.pt"))
    print("Export OK", text.shape)


if __name__ == "__main__":
    main()
