import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)

from gallery import CAPTIONS, Gallery, examples
from pipeline import run
from settings import DEFAULT_MIN_GAP, DEFAULT_THRESHOLD, FALLBACK, FOLDERS, MODELS
from style import STYLE, icon


class Worker(QThread):
    event = Signal(str, object)

    def __init__(self, *args, min_gap=DEFAULT_MIN_GAP):
        super().__init__()
        self.args = args
        self.min_gap = min_gap
        self.stop = threading.Event()
        self.error = ""
        self.pending = []
        self.last_progress = None

    def flush(self):
        if self.pending:
            self.event.emit("items", self.pending)
            self.pending = []

    def report(self, kind, *args):
        if kind == "item":
            self.pending.append(args[0])
            if len(self.pending) >= 12:
                self.flush()
            return
        if kind == "status":
            name, done, total = args
            progress = (name, int(500 * done / max(total, 1)))
            if self.last_progress == progress:
                return
            self.last_progress = progress
        self.event.emit(kind, args)

    def run(self):
        try:
            run(*self.args, min_gap=self.min_gap, stop=self.stop, notify=self.report)
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
        finally:
            self.flush()


def label(text, kind="muted"):
    widget = QLabel(text)
    widget.setObjectName(kind)
    return widget


def button(text, kind, action, image=None):
    widget = QPushButton(text)
    widget.setObjectName(kind)
    if image:
        widget.setIcon(icon(image))
        widget.setIconSize(QSize(19, 19))
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


def row(*parts, gap=8):
    layout = QHBoxLayout()
    layout.setSpacing(gap)
    for part in parts:
        if part is None:
            layout.addStretch()
        else:
            layout.addWidget(part)
    return layout


def line():
    widget = QFrame()
    widget.setObjectName("line")
    widget.setFixedHeight(1)
    return widget


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.output = None
        self.closing = False
        self.setWindowTitle("表情分拣站")
        self.setWindowIcon(icon("logo", size=48))
        self.setAcceptDrops(True)
        self.setMinimumSize(960, 675)
        self.resize(1170, 785)
        main = QWidget()
        self.setCentralWidget(main)
        page = QVBoxLayout(main)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        bar = QFrame(objectName="bar")
        bar.setFixedHeight(73)
        logo = QLabel()
        logo.setPixmap(icon("logo", size=40).pixmap(40, 40))
        available = all((MODELS / p).is_file() for p in ("siglip2.pt", "examples.npz", "prompts.npz"))
        available = available and (MODELS / "siglip2.pt").stat().st_size > 1024
        self.model_label = label("●   本地模型就绪" if available else "模型文件不完整", "model")
        self.model_label.setFixedHeight(29)
        if not available:
            self.model_label.setStyleSheet("background:#FFF3E0; color:#986218;")
            self.model_label.setToolTip("请在项目目录运行 git lfs pull，获取完整模型。")
        top = row(logo, label("表情分拣站", "brand"), None, self.model_label,
                  button(" 使用说明", "help", self.help, "help"), gap=12)
        top.setContentsMargins(28, 0, 24, 0)
        bar.setLayout(top)
        page.addWidget(bar)
        body = QHBoxLayout()
        body.setContentsMargins(24, 22, 18, 21)
        body.setSpacing(20)
        body.addWidget(self.controls())
        body.addLayout(self.content(), 1)
        page.addLayout(body, 1)
        self.gallery.items.reset(examples())
        if not self.gallery.items.all:
            self.title.setText("分类预览")
            self.hint.hide()
        self.refresh()

    def controls(self):
        panel = QFrame(objectName="panel")
        panel.setFixedWidth(304)
        form = QVBoxLayout(panel)
        form.setContentsMargins(22, 21, 22, 22)
        form.setSpacing(10)
        form.addWidget(label("分类设置", "section"))
        self.settings = QWidget()
        fields = QVBoxLayout(self.settings)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(8)
        fields.addWidget(label("图片文件夹", "field"))
        self.pick = button("  选择或拖入文件夹", "pick", lambda: self.browse(self.source), "choose")
        self.pick.setIconSize(QSize(26, 26))
        self.pick.setMinimumHeight(48)
        fields.addWidget(self.pick)
        self.source = QLineEdit(placeholderText="也可在此粘贴图片路径")
        self.source.setAcceptDrops(False)
        self.source.setClearButtonEnabled(True)
        self.source.textChanged.connect(self.source.setToolTip)
        fields.addWidget(self.source)
        self.recursive = QCheckBox("包含子文件夹")
        self.recursive.setChecked(True)
        fields.addWidget(self.recursive)
        fields.addWidget(line())
        self.destination = QLineEdit(placeholderText="默认在原目录中新建结果文件夹")
        self.destination.setAcceptDrops(False)
        self.destination.setClearButtonEnabled(True)
        self.destination.textChanged.connect(self.destination.setToolTip)
        fields.addLayout(row(label("保存位置", "field"), None,
                             button("选择", "link", lambda: self.browse(self.destination), "folder")))
        fields.addWidget(self.destination)
        fields.addWidget(line())
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(0, 100)
        self.threshold.setValue(DEFAULT_THRESHOLD)
        self.threshold.setMinimumHeight(23)
        self.value = label(f"{DEFAULT_THRESHOLD}%", "number")
        self.threshold.valueChanged.connect(lambda v: self.value.setText(f"{v}%"))
        fields.addLayout(row(label("置信度阈值", "field"), None, self.value))
        fields.addWidget(self.threshold)
        self.min_gap = QSpinBox()
        self.min_gap.setRange(0, 100)
        self.min_gap.setValue(DEFAULT_MIN_GAP)
        self.min_gap.setSuffix(" 个百分点")
        self.min_gap.setMinimumHeight(28)
        self.min_gap.setToolTip("第一名需领先第二名的分数。设为 0 时，只排除并列第一。")
        fields.addLayout(row(label("前两名最小分差", "field"), None, self.min_gap))
        note = label("两项调低会收录更多图片，也更容易误分。\n未达标的图片归入待确认（normal）。")
        fields.addWidget(note)
        form.addWidget(self.settings)
        form.addStretch()
        self.status = label("等比缩放至 512 × 512 以内，保留原图")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        form.addWidget(self.progress)
        self.start = button("  开始分类", "run", self.toggle, "play")
        self.start.setFixedHeight(49)
        form.addWidget(self.start)
        return panel

    def content(self):
        content = QVBoxLayout()
        content.setSpacing(10)
        self.title = label("分类示例", "section")
        self.summary = label("")
        self.open_folder = button(" 打开结果", "open", self.open_output, "folder")
        self.open_folder.hide()
        self.hint = label("点击图片查看详情")
        header = row(self.title, self.summary, None, self.hint, self.open_folder, gap=12)
        header.setContentsMargins(6, 3, 12, 0)
        content.addLayout(header)
        tabs = QHBoxLayout()
        tabs.setContentsMargins(5, 0, 0, 0)
        tabs.setSpacing(3)
        self.filters = QButtonGroup(self)
        self.buttons = {}
        for name in ("", *FOLDERS, "error"):
            tab = button(CAPTIONS.get(name, "全部"), "tab", lambda _, n=name: self.filter(n))
            tab.setCheckable(True)
            self.filters.addButton(tab)
            tabs.addWidget(tab)
            self.buttons[name] = tab
        self.buttons[""].setChecked(True)
        tabs.addStretch()
        content.addLayout(tabs)
        self.gallery = Gallery()
        self.gallery.setAcceptDrops(False)
        content.addWidget(self.gallery, 1)
        self.empty = label("正在准备图片…")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.addWidget(self.empty, 1)
        return content

    def filter(self, name):
        self.gallery.items.filter(name)
        self.gallery.scrollToTop()
        self.refresh()

    def refresh(self):
        model = self.gallery.items
        counts = model.counts
        total = len(model.all)
        if self.output:
            selected = total - counts[FALLBACK] - counts["error"]
            text = f"入选 {selected}   ·   待确认 {counts[FALLBACK]}   ·   失败 {counts['error']}"
        else:
            text = f"共 {total} 张"
        if model.category:
            text += f"    /    {CAPTIONS[model.category]} {len(model.visible)} 张"
        self.summary.setText(text)
        for name, btn in self.buttons.items():
            btn.setToolTip(f"{name or '全部'}  ·  {counts[name] if name else total} 张")
        self.buttons["error"].setVisible(bool(counts["error"]))
        self.gallery.setVisible(bool(model.visible))
        self.empty.setVisible(not model.visible)
        if not self.output and not total:
            self.empty.setText("选择图片文件夹并开始分类，结果将在这里显示")
        elif self.worker and not total:
            self.empty.setText("正在整理图片，分类后会在这里显示")
        else:
            self.empty.setText("这个分类中还没有图片")

    def browse(self, field):
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", field.text() or self.source.text())
        if path:
            field.setText(os.path.normpath(path))

    def dragEnterEvent(self, event):
        if not self.worker and event.mimeData().hasUrls():
            path = event.mimeData().urls()[0].toLocalFile()
            if path and Path(path).is_dir():
                event.acceptProposedAction()

    def dropEvent(self, event):
        if not self.worker:
            self.source.setText(os.path.normpath(event.mimeData().urls()[0].toLocalFile()))
            event.acceptProposedAction()

    def toggle(self):
        if self.worker:
            self.worker.stop.set()
            self.start.setText("正在停止…")
            self.start.setEnabled(False)
            return
        source = self.source.text().strip().strip('"')
        if not source:
            self.browse(self.source)
            source = self.source.text()
            if not source:
                return
        parent = self.destination.text().strip().strip('"')
        self.settings.setEnabled(False)
        self.start.setIcon(icon("stop"))
        self.start.setText("  停止分类")
        self.progress.show()
        self.worker = Worker(source, parent, self.threshold.value(), self.recursive.isChecked(),
                             min_gap=self.min_gap.value())
        self.worker.event.connect(self.receive)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def receive(self, kind, values):
        if kind == "output":
            self.output = values[0]
            self.open_folder.show()
            self.hint.hide()
            self.title.setText("分类结果")
            self.buttons[""].setChecked(True)
            self.gallery.items.reset([])
            self.refresh()
        elif kind == "items":
            self.gallery.items.add(values)
            self.refresh()
        elif kind == "device":
            self.model_label.setText("●   本地模型  ·  " + values[0].upper())
        elif kind == "status":
            name, done, total = values
            self.progress.setRange(0, total)
            self.progress.setValue(done)
            if total and name in ("整理尺寸", "识别表情"):
                count = total // 2
                done = done - count if name == "识别表情" else done
                name += f"    {done} / {count}"
            self.status.setText(name)

    def finished(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        self.start.setEnabled(True)
        self.start.setIcon(icon("play"))
        self.start.setText("  开始分类")
        self.settings.setEnabled(True)
        self.progress.hide()
        self.refresh()
        if self.closing:
            self.close()
        elif worker.error:
            self.status.setText("分类未完成")
            QMessageBox.warning(self, "无法完成分类", worker.error)
        elif worker.stop.is_set():
            self.status.setText("已停止，保留已完成的结果")

    def closeEvent(self, event):
        if self.worker:
            self.closing = True
            self.toggle()
            event.ignore()
        else:
            event.accept()

    def open_output(self):
        if self.output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output)))

    def help(self):
        QMessageBox.information(self, "使用说明",
            "选择或拖入文件夹，点击「开始分类」。图片在本机处理，原文件保持不变。\n\n"
            "支持 JPG、PNG、GIF、WebP、BMP 和单页 TIFF。长边超过 512 像素时等比缩小，"
            "动图保留动画并抽帧识别。\n\n"
            f"默认要求第一名达到 {DEFAULT_THRESHOLD}%，且领先第二名至少 {DEFAULT_MIN_GAP} 个百分点。"
            "想多收录可把阈值调到 20%，最小分差设为 0。并列第一或与示例过于不同的图片仍会进入 normal。"
            "卡片显示第一候选的置信度，点击可查看详情。调整设置后需重新开始分类。\n\n"
            "每次新建带时间戳的结果文件夹，分类明细.csv 记录分数和失败原因。")


def create_app():
    app = QApplication(sys.argv)
    if app.platformName() == "offscreen":
        for name in ("msyh.ttc", "msyhbd.ttc"):
            QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    return app


if __name__ == "__main__":
    app = create_app()
    window = Window()
    window.show()
    sys.exit(app.exec())
