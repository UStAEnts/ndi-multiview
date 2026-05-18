"""Horizontal bar of view-switching buttons."""

from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QLabel, QSizePolicy
from PyQt6.QtCore import pyqtSignal


class ViewSelectorBar(QWidget):
    view_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(44)
        self.setStyleSheet("background: #0f0f1a; border-bottom: 1px solid #16213e;")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 4, 8, 4)
        self._layout.setSpacing(6)
        self._buttons: list[QPushButton] = []

        title = QLabel("NDI MULTIVIEW")
        title.setStyleSheet("color: #e94560; font-weight: bold; font-size: 13px; letter-spacing: 2px;")
        self._layout.addWidget(title)
        self._layout.addSpacing(16)

        self._btn_area = QHBoxLayout()
        self._btn_area.setSpacing(4)
        self._layout.addLayout(self._btn_area)
        self._layout.addStretch()

        hint = QLabel("Use 1-9 keys or Companion HTTP to switch views")
        hint.setStyleSheet("color: #555; font-size: 11px;")
        self._layout.addWidget(hint)

    def set_views(self, names: list[str], active: int = 0):
        # Clear old buttons
        for btn in self._buttons:
            self._btn_area.removeWidget(btn)
            btn.deleteLater()
        self._buttons.clear()

        for i, name in enumerate(names):
            btn = QPushButton(f"{i+1}: {name}")
            btn.setCheckable(True)
            btn.setChecked(i == active)
            btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
            idx = i  # closure capture
            btn.clicked.connect(lambda _, x=idx: self.view_selected.emit(x))
            self._btn_area.addWidget(btn)
            self._buttons.append(btn)

    def set_active(self, index: int):
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == index)
