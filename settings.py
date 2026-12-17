from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
EXAMPLES = ROOT / "memes"
LABELS = ("angry", "confused", "cute", "happy", "sad", "shy")
FALLBACK = "normal"
FOLDERS = (*LABELS, FALLBACK)
NAMES = dict(zip(FOLDERS, ("生气", "疑惑", "可爱", "开心", "难过", "害羞", "待确认")))
DEFAULT_THRESHOLD = 30
DEFAULT_MIN_GAP = 5  # percentage points between the two leading candidates
LIMIT = 512
