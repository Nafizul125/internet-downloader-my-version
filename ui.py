"""Layout and themes. Change colors here."""
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

THEMES = {
    "dark": dict(bg="#0f172a", card="#1e293b", text="#e2e8f0", line="#334155", side="#111c33"),
    "light": dict(bg="#f1f5f9", card="#ffffff", text="#0f172a", line="#cbd5e1", side="#e2e8f0"),
}

STYLE = """
QWidget {{ background: {bg}; color: {text}; font-size: 14px; }}
#side {{ background: {side}; }}
#side QWidget {{ background: {side}; }}
#card, #card QLabel, #card QCheckBox {{ background: {card}; }}
#card {{ border: 1px solid {line}; border-radius: 12px; }}
#heading {{ font-size: 22px; font-weight: bold; }}
QLineEdit, QComboBox, QDateTimeEdit {{ background: {card}; border: 1px solid {line};
    border-radius: 8px; padding: 8px; }}
QPushButton {{ background: {card}; border: 1px solid {line}; border-radius: 8px; padding: 9px 16px; }}
QPushButton:hover {{ border-color: #3b82f6; }}
QPushButton:disabled {{ color: #7c8798; }}
QPushButton#primary:enabled {{ background: #2563eb; color: white; border: 0; font-weight: bold; }}
#side QPushButton {{ border: 0; text-align: left; padding: 12px 16px; }}
#side QPushButton:checked {{ background: #2563eb; color: white; }}
QTableWidget {{ background: {card}; border: 1px solid {line}; border-radius: 8px; }}
QHeaderView::section {{ background: {side}; border: 0; padding: 8px; }}
QCheckBox::indicator {{ width: 15px; height: 15px; border: 2px solid #64748b; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: #2563eb; border-color: #60a5fa; }}
QProgressBar {{ background: {line}; border: 0; border-radius: 6px; text-align: center; }}
QProgressBar::chunk {{ background: #22c55e; border-radius: 6px; }}
"""


def apply_theme(name):
    QSettings("MyDownloader", "app").setValue("theme", name)
    QApplication.instance().setStyle("Fusion")
    QApplication.instance().setStyleSheet(STYLE.format(**THEMES[name]))


def card(*items):
    frame = QFrame(objectName="card")
    box = QVBoxLayout(frame)
    for item in items:
        if isinstance(item, (list, tuple)):
            row = QHBoxLayout()
            for widget in item:
                row.addWidget(widget)
            box.addLayout(row)
        else:
            box.addWidget(item)
    return frame


def build(w, actions):
    """Arrange the widgets of the main window: menu on the left, three pages."""
    w.pages = QStackedWidget()
    w.nav = QButtonGroup(w)
    side = QFrame(objectName="side")
    side.setFixedWidth(170)
    menu = QVBoxLayout(side)
    for index, text in enumerate(("🏠  Home", "⬇  Downloads", "⚙  Settings")):
        button = QPushButton(text, checkable=True, checked=index == 0)
        w.nav.addButton(button, index)
        menu.addWidget(button)
    menu.addStretch()
    theme = QPushButton("🌓  Dark / Light")
    menu.addWidget(theme)
    theme.clicked.connect(lambda: apply_theme(
        "light" if QSettings("MyDownloader", "app").value("theme", "dark") == "dark" else "dark"))
    w.nav.idClicked.connect(w.pages.setCurrentIndex)

    def page(title, *items):
        widget = QWidget()
        box = QVBoxLayout(widget)
        box.addWidget(QLabel(title, objectName="heading"))
        for item, stretch in items:
            box.addWidget(item, stretch)
        w.pages.addWidget(widget)
        return box

    w.download_button.setObjectName("primary")
    w.check_button.setObjectName("primary")
    page("Download anything",
         (card((w.link, w.check_button), w.playlist), 0),
         (card(w.thumbnail, w.title), 1),
         (card(w.quality, (w.later, w.start_time), w.download_button), 0))

    buttons = QWidget()
    row = QHBoxLayout(buttons)
    for text, action in actions:
        button = QPushButton(text)
        button.clicked.connect(action)
        row.addWidget(button)
    page("Downloads", (w.table, 1), (buttons, 0))

    settings = page("Settings",
                    (card((w.folder_label, w.folder_button), w.limit, w.sort, w.catch), 0))
    settings.addStretch()
    w.folder_button.setMaximumWidth(150)
    w.thumbnail.setMinimumHeight(220)

    right = QVBoxLayout()
    right.addWidget(w.pages, 1)
    w.status.setAlignment(Qt.AlignLeft)
    right.addWidget(w.status)
    root = QHBoxLayout(w)
    root.setContentsMargins(0, 0, 10, 8)
    root.addWidget(side)
    root.addLayout(right, 1)

    def show_page(index):
        w.pages.setCurrentIndex(index)
        w.nav.button(index).setChecked(True)

    w.show_page = show_page
    apply_theme(QSettings("MyDownloader", "app").value("theme", "dark"))