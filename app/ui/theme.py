"""Common desktop controls and colour palette."""
STYLE = """
QMainWindow, QDialog, QWidget#page { background: #f3f6fa; }
QLabel, QGroupBox, QCheckBox { color: #23354a; }
QLabel#heading { font-size: 20px; font-weight: 700; }
QLabel#muted { color: #52657b; }
QLabel#error { color: #a43828; }
QGroupBox, QFrame#card, QScrollArea, QTableView {
    background: white; border: 1px solid #d6dfe9; border-radius: 8px;
}
QGroupBox { font-weight: 600; padding-top: 16px; }
QGroupBox::title { subcontrol-origin: padding; subcontrol-position: top left; left: 10px; top: 5px; }
QTabWidget::pane { border: none; padding-top: 5px; }
QTabBar::tab { padding: 7px 15px; color: #506177; border-bottom: 2px solid #dce4ec; }
QTabBar::tab:selected { color: #096960; border-bottom: 3px solid #08786d; font-weight: 600; }
QDoubleSpinBox { color: #23354a; background: white; min-height: 25px; padding-left: 5px; }
QComboBox QAbstractItemView { background: white; color: #23354a; selection-background-color: #086c62; selection-color: white; }
QLineEdit, QComboBox, QPushButton {
    color: #23354a; background: white; border: 1px solid #c5d1dd;
    border-radius: 5px; padding: 4px 7px; min-height: 17px;
    selection-background-color: #096960; selection-color: white;
}
QPushButton { padding: 5px 11px; font-weight: 500; }
QPushButton:hover, QTabBar::tab:hover { background: #e4efef; }
QPushButton#primary { background: #086c62; color: white; border-color: #086c62; }
QPushButton#primary:hover { background: #05554e; }
QPushButton#danger { color: #a43828; }
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#danger:disabled {
    color: #798797; background: #edf1f5; border-color: #dae1e9;
}
QLineEdit:focus, QComboBox:focus, QPushButton:focus { border-color: #079581; }
QTableView { color: #20344a; alternate-background-color: #f7f9fc;
    selection-background-color: #caeee6; selection-color: #06453e; }
QHeaderView::section { background: #e8eef5; color: #42576e; font-weight: 600; padding: 7px; border: none; }
QSlider::groove:horizontal { height: 5px; background: #dce4ec; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #08786d; }
QSlider::handle:horizontal { width: 15px; margin: -5px 0; border-radius: 7px; background: #08786d; }
"""
