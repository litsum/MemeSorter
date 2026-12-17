from collections import Counter
from functools import lru_cache
from itertools import zip_longest

from PIL import Image, ImageOps
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QAbstractListModel, QModelIndex, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QMovie, QPainter,
                           QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import (QDialog, QLabel, QListView, QPushButton, QStyle,
                               QStyledItemDelegate, QVBoxLayout)

from images import SUPPORTED
from pipeline import Result
from settings import EXAMPLES, FOLDERS, NAMES

COLORS = dict(zip(FOLDERS, ("#F57565", "#8591DF", "#EB83B7", "#F2AF37",
                            "#59A9E7", "#B18CEB", "#969BAA")))
CAPTIONS = {**NAMES, "error": "失败"}


def examples():
    groups = []
    for name in FOLDERS:
        files = sorted(p for p in (EXAMPLES / name).glob("*")
                       if p.is_file() and p.suffix.lower() in SUPPORTED)
        groups.append([Result(p, p, name, reason="示例库中的原始标注") for p in files])
    return [item for row in zip_longest(*groups) for item in row if item]


@lru_cache(maxsize=160)
def thumbnail(path, size=300):
    if path is None:
        return QPixmap(), False
    try:
        with Image.open(path) as im:
            animated = getattr(im, "is_animated", False)
            image = ImageOps.exif_transpose(im).convert("RGBA")
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            return QPixmap.fromImage(ImageQt(image)), animated
    except Exception:
        return QPixmap(), False


class Items(QAbstractListModel):
    def __init__(self, owner):
        super().__init__(owner)
        self.all = []
        self.visible = []
        self.counts = Counter()
        self.category = ""

    def reset(self, items):
        self.all = list(items)
        self.counts = Counter(item.label for item in self.all)
        self.filter("")

    def filter(self, category):
        self.beginResetModel()
        self.category = category
        self.visible = [item for item in self.all if not category or category == item.label]
        self.endResetModel()

    def add(self, items):
        self.all.extend(items)
        self.counts.update(item.label for item in items)
        matching = [r for r in items if not self.category or self.category == r.label]
        if matching:
            n = len(self.visible)
            self.beginInsertRows(QModelIndex(), n, n + len(matching) - 1)
            self.visible.extend(matching)
            self.endInsertRows()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.visible)

    def data(self, index, role):
        if not index.isValid():
            return None
        item = self.visible[index.row()]
        if role == Qt.ItemDataRole.UserRole:
            return item
        if role == Qt.ItemDataRole.ToolTipRole:
            return item.source.name + "\n" + item.reason
        return None


class Card(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, painter, option, index):
        item = index.data(Qt.ItemDataRole.UserRole)
        hover = option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_Selected)
        box = QRectF(option.rect).adjusted(5, 5, -6, -7)
        area = box.adjusted(9, 9, -9, -42)
        pix, animated = thumbnail(item.path)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(QPen(QColor("#9980F5" if hover else "#E6E5F0"), 1.4 if hover else 1))
        painter.setBrush(QColor("white"))
        painter.drawRoundedRect(box, 15, 15)
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(area, 9, 9)
        painter.setClipPath(clip)
        painter.fillRect(area, QColor("#F7F7FB"))
        if not pix.isNull():
            size = pix.size().scaled(area.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF(0, 0, size.width(), size.height())
            target.moveCenter(area.center())
            painter.drawPixmap(target, pix, QRectF(pix.rect()))
        else:
            painter.setPen(QColor("#9292A7"))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "无法预览")
        painter.restore()
        font = QFont("Microsoft YaHei UI")
        if animated:
            badge = QRectF(area.left()+6, area.top()+6, 34, 19)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(35, 34, 55, 175))
            painter.drawRoundedRect(badge, 6, 6)
            font.setPixelSize(11)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor("white"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, "GIF" if
                             item.path.suffix.lower() == ".gif" else "动图")
        row = QRectF(box.left()+13, box.bottom()-42, box.width()-26, 41)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS.get(item.label, "#EA635D")))
        painter.drawEllipse(QRectF(row.left(), row.center().y()-4, 8, 8))
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#34324B"))
        painter.drawText(row.adjusted(15, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter,
                         CAPTIONS[item.label])
        font.setBold(False)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(QColor("#79788E"))
        detail = item.label if item.score is None else f"{item.score:.1%}"
        painter.drawText(row, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, detail)
        painter.restore()


class Gallery(QListView):
    def __init__(self):
        super().__init__()
        self.items = Items(self)
        self.setModel(self.items)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setGridSize(QSize(180, 220))
        self.setItemDelegate(Card(self))
        self.clicked.connect(self.preview)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.viewport().width()
        cell = max(130, (width - 1) // max(3, width // 172))
        self.setGridSize(QSize(cell, cell+33))

    def preview(self, index):
        item = index.data(Qt.ItemDataRole.UserRole)
        dialog = QDialog(self)
        dialog.setWindowTitle(item.source.name)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)
        label = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        label.setFixedSize(420, 380)
        pix, animated = thumbnail(item.path, 512)
        if animated and item.path.suffix.lower() in {".gif", ".webp"}:
            movie = QMovie(str(item.path))
            if movie.isValid():
                movie.setScaledSize(pix.size().scaled(label.size(), Qt.AspectRatioMode.KeepAspectRatio))
                label.setMovie(movie)
                movie.start()
            else:
                animated = False
        else:
            animated = False
        if not animated and not pix.isNull():
            label.setPixmap(pix.scaled(label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(label)
        title = QLabel(f"{CAPTIONS[item.label]}   /   {item.label}")
        title.setObjectName("section")
        layout.addWidget(title)
        note = item.reason
        if item.score is not None:
            note = f"第一候选为{NAMES[item.candidate]}，置信度 {item.score:.2%}。{note}"
        desc = QLabel()
        desc.setTextFormat(Qt.TextFormat.PlainText)
        desc.setWordWrap(True)
        desc.setMaximumWidth(420)
        desc.setText(note + "\n" + item.source.name)
        layout.addWidget(desc)
        button = QPushButton("打开所在文件夹")
        button.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str((item.path or item.source).parent))))
        layout.addWidget(button)
        dialog.exec()
