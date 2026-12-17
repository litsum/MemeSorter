from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICONS = {
    "logo": '<rect x="0" y="0" width="24" height="24" rx="7" fill="#7252E5" stroke="none"/>'
            '<path d="M6 10Q6 7 9 7H15Q18 7 18 10V14Q18 17 15 17H12L8 19V17Q6 17 6 14Z" fill="white" stroke="none"/>'
            '<path d="M9 10.6v.7m6-.7v.7M10.5 13.3q1.5 1.8 3 0" stroke="#7252E5" stroke-width="1.25"/>'
            '<path d="M18 3L18.8 5.2 21 6 18.8 6.8 18 9 17.2 6.8 15 6 17.2 5.2Z" fill="#FFE69B" stroke="none"/>',
    "folder": '<path d="M3 8V6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8h18"/>',
    "choose": '<path d="M2 8V6a2 2 0 0 1 2-2h5l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8h19" fill="#E4DEFF"/><path d="M11.5 11v6m-3-3h6"/>',
    "play": '<path d="M6 4Q6 2 8 3L21 11Q22 12 21 13L8 21Q6 22 6 20Z" fill="white" stroke="none"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2" fill="white" stroke="none"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4 2.4Q12 12.3 12 14m0 2.5v.1"/>',
    "check": '<path d="M5 12l5 5L20 6" stroke-width="3"/>',
}


def icon(name, color="#7160CB", size=20):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"'
           f' stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
           f'{ICONS[name]}</svg>')
    pix = QPixmap(size*2, size*2)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


STYLE = """
* { font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif; font-size: 14px; color: #29273F; }
QMainWindow, QDialog { background: #F6F6FB; }
QFrame#bar { background:white; border-bottom:1px solid #E8E7F1; }
QFrame#panel { background:white; border:1px solid #E6E5F0; border-radius:18px; }
QFrame#line { background: #EEEDF4; max-height: 1px; }
QLabel { background:transparent; }
QLabel#brand { font-size:20px; font-weight:700; }
QLabel#section { font-size:18px; font-weight:700; }
QLabel#field { font-weight:600; }
QLabel#muted { color:#77768E; font-size:12px; }
QLabel#number { color:#6847DF; font-size:17px; font-weight:700; }
QLabel#model { font-size:12px; color:#297962; background:#EAF8F2; border-radius:13px; padding:5px 12px; }
QPushButton { background:white; border:1px solid #E2DFED; border-radius:9px; padding:8px 13px; }
QPushButton:hover { background:#F3F0FF; border-color:#C0AFF7; color:#6445D0; }
QPushButton:disabled { color:#B3B2BC; }
QPushButton#link { color:#6D50D7; border:0; padding:4px 6px; font-size:13px; }
QPushButton#help { color:#69687F; border:0; font-size:13px; }
QPushButton#pick { background:#F9F8FF; border:1px dashed #BCABF4; color:#6749CD; border-radius:12px; font-weight:600; }
QPushButton#pick:hover { background:#F0ECFF; border-color:#7856E2; }
QPushButton#run { background:#7050E2; color:white; border:0; border-radius:12px; font-weight:700; font-size:16px; }
QPushButton#run:hover { background:#6242D4; }
QPushButton#run:disabled { background:#AFA3DC; }
QPushButton#tab { font-size:13px; color:#67667F; padding:7px 11px; border:0; border-radius:10px; background:transparent; }
QPushButton#tab:checked { background:#E8E3FE; color:#6040D2; font-weight:700; }
QPushButton#tab:hover { background:#ECE8FA; }
QLineEdit { background:#FCFCFE; border:1px solid #E5E3EE; border-radius:9px; padding:9px; font-size:13px; selection-background-color:#8061EE; }
QLineEdit:focus { border-color:#937CEE; }
QSpinBox { font-size:13px; color:#5C43BC; }
QCheckBox { spacing:7px; color:#5C5B73; font-size:13px; }
QCheckBox::indicator { width:15px; height:15px; }
QSlider::groove:horizontal { background:#E8E6F1; height:6px; border-radius:3px; }
QSlider::sub-page:horizontal { background:#7F61EB; border-radius:3px; }
QSlider::handle:horizontal { background:white; border:4px solid #7655E3; width:10px; margin:-6px 0; border-radius:9px; }
QProgressBar { border:0; background:#EEEBF7; border-radius:3px; max-height:6px; }
QProgressBar::chunk { background:#775AE3; border-radius:3px; }
QListView { background:transparent; border:none; outline:none; }
QToolTip { color:#302A48; background:white; border:1px solid #E5E1F2; padding:6px; }
QScrollBar:vertical { width:7px; background: transparent; }
QScrollBar::handle:vertical { background:#D3D0E3; border-radius:3px; min-height:35px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent;}
"""
