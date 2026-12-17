"""Run a two-pass batch. The staging area and the final copies share a filesystem."""
import csv
import os
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import UnidentifiedImageError

from images import SUPPORTED, prepare_image, sample_frames
from settings import DEFAULT_MIN_GAP, DEFAULT_THRESHOLD, FOLDERS

MARKER = ".meme-classification"


@dataclass(frozen=True)
class Result:
    source: Path
    path: Path | None
    label: str
    candidate: str = ""
    score: float | None = None
    reason: str = ""


def scan(folder, recursive, stop):
    def fail(error):
        raise error

    files = []
    for parent, dirs, names in os.walk(folder, onerror=fail):
        if stop.is_set():
            break
        root = Path(parent)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and
                         not (root / d / MARKER).exists() and
                         not (root / d).is_symlink() and
                         not getattr(root / d, "is_junction", lambda: False)())
        files.extend(root / name for name in sorted(names)
                     if Path(name).suffix.lower() in SUPPORTED)
        if not recursive:
            break
    return files


def new_output(parent):
    stem = datetime.now().strftime("分类结果_%Y%m%d_%H%M%S")
    for i in range(10000):
        output = parent / (stem if not i else f"{stem}_{i}")
        try:
            output.mkdir(parents=True)
        except FileExistsError:
            continue
        (output / MARKER).touch()
        for name in FOLDERS:
            (output / name).mkdir()
        return output
    raise FileExistsError("无法创建新结果目录")


def _unique_path(folder, stem, ext):
    path = folder / (stem + ext)
    i = 1
    while path.exists():
        i += 1
        path = folder / f"{stem} ({i}){ext}"
    return path


def _cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def run(source, parent=None, threshold=DEFAULT_THRESHOLD, recursive=True, *,
        min_gap=DEFAULT_MIN_GAP, notify=lambda *args: None, stop=None, device="auto"):
    from classifier import Classifier
    from encoder import Encoder

    stop = stop or threading.Event()
    source = Path(source).resolve()
    parent = Path(parent).resolve() if parent else source
    if not source.is_dir():
        raise ValueError("请选择有效的图片文件夹")
    if not 0 <= threshold <= 100:
        raise ValueError("置信度阈值必须在 0 到 100 之间")
    if not 0 <= min_gap <= 100:
        raise ValueError("最小分差必须在 0 到 100 个百分点之间")
    notify("status", "正在扫描文件夹", 0, 0)
    files = scan(source, recursive, stop)
    if stop.is_set():
        return None
    if not files:
        raise ValueError("没有找到支持的图片，请检查路径及子文件夹选项")
    total = len(files)
    notify("status", "正在加载本地模型", 0, total * 2)
    classifier, encoder = Classifier.load(), Encoder(device)
    notify("device", encoder.device)
    if stop.is_set():
        return None
    output = new_output(parent)
    notify("output", output)
    with (output / "分类明细.csv").open("w", newline="", encoding="utf-8-sig") as report, \
            tempfile.TemporaryDirectory(dir=output, prefix=".stage-") as tmp:
        csv_out = csv.writer(report)
        csv_out.writerow(["源文件", "输出文件", "宽", "高", "分类", "第一候选", "置信度", "阈值", "说明",
                          "最小分差（百分点）"])
        finished = 0

        def record(result, w="", h=""):
            nonlocal finished
            target = result.path.relative_to(output) if result.path else ""
            score = "" if result.score is None else f"{result.score:.2%}"
            csv_out.writerow([_cell(result.source.relative_to(source)), target, w, h, result.label,
                              result.candidate, score, f"{threshold}%", _cell(result.reason), min_gap])
            finished += 1
            notify("item", result)

        prepared = []
        for i, path in enumerate(files, 1):
            if stop.is_set():
                return output
            try:
                prepared.append((path, *prepare_image(path, Path(tmp), i)))
            except UnidentifiedImageError:
                record(Result(path, None, "error", reason="文件损坏或图片格式无法识别"))
            except Exception as exc:
                record(Result(path, None, "error", reason=str(exc)))
            notify("status", "整理尺寸", i, total * 2)

        for start in range(0, len(prepared), 12):
            if stop.is_set():
                return output
            batch, good = [], []
            for entry in prepared[start:start+12]:
                try:
                    batch.append(sample_frames(entry[1]))
                    good.append(entry)
                except Exception as exc:
                    record(Result(entry[0], None, "error", reason=str(exc)))
            if good and not stop.is_set():
                previous = encoder.device
                features = encoder.encode(batch)
                if previous != encoder.device:
                    notify("device", encoder.device)
                for entry, pred in zip(good, classifier.predict(features, threshold, min_gap)):
                    path, staged, w, h = entry
                    dest = _unique_path(output / pred.label, path.stem, staged.suffix)
                    try:
                        staged.replace(dest)
                    except OSError as exc:
                        record(Result(path, None, "error", reason=str(exc)))
                    else:
                        record(Result(path, dest, pred.label, pred.candidate, pred.score, pred.reason), w, h)
            report.flush()
            notify("status", "识别表情", total + finished, total * 2)
    notify("status", "分类完成", total * 2, total * 2)
    return output


if __name__ == "__main__":
    import argparse
    from collections import Counter

    parser = argparse.ArgumentParser(description="本地表情分类")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, help="新结果文件夹的上级目录")
    parser.add_argument("--threshold", default=DEFAULT_THRESHOLD, type=int)
    parser.add_argument("--min-gap", default=DEFAULT_MIN_GAP, type=int, help="前两名最小分差（百分点）")
    parser.add_argument("--top-only", action="store_true")
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda"))
    args = parser.parse_args()
    counts = Counter()

    def log(event, *values):
        if event == "item":
            counts[values[0].label] += 1
        if event == "device":
            print("device", values[0])

    folder = run(args.folder, args.output, args.threshold, not args.top_only,
                 min_gap=args.min_gap, notify=log, device=args.device)
    print(folder, dict(counts))
