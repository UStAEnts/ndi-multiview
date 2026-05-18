"""Settings dialog – NDI source selection and app configuration."""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QListWidget, QListWidgetItem, QPushButton,
    QSpinBox, QLineEdit, QCheckBox, QFormLayout, QGroupBox,
    QDialogButtonBox, QComboBox, QColorDialog, QFrame,
    QAbstractItemView
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor


class SettingsDialog(QDialog):
    def __init__(self, ndi_manager, settings, parent=None):
        super().__init__(parent)
        self.ndi_manager = ndi_manager
        self.settings = settings
        self.setWindowTitle("Settings")
        self.setMinimumSize(600, 520)
        self.setStyleSheet("""
            QDialog { background: #1a1a2e; color: #fff; }
            QTabWidget::pane { border: 1px solid #16213e; background: #1a1a2e; }
            QTabBar::tab { background: #16213e; color: #aaa; padding: 8px 18px; border-radius: 4px 4px 0 0; }
            QTabBar::tab:selected { background: #e94560; color: #fff; }
            QGroupBox { border: 1px solid #16213e; border-radius: 4px; margin-top: 8px; padding-top: 12px; color: #aaa; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
            QLineEdit, QSpinBox, QComboBox {
                background: #16213e; color: #fff; border: 1px solid #333;
                border-radius: 3px; padding: 4px 8px;
            }
            QListWidget { background: #16213e; color: #fff; border: 1px solid #333; border-radius: 4px; }
            QListWidget::item:selected { background: #e94560; }
            QPushButton {
                background: #16213e; color: #fff; border: 1px solid #e94560;
                border-radius: 4px; padding: 5px 12px;
            }
            QPushButton:hover { background: #e94560; }
        """)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        tabs.addTab(self._sources_tab(), "NDI Sources")
        tabs.addTab(self._output_tab(), "Output")
        tabs.addTab(self._display_tab(), "Display")
        tabs.addTab(self._companion_tab(), "Companion")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Refresh source list periodically
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(3000)
        self._refresh_timer.timeout.connect(self._refresh_available)
        self._refresh_timer.start()
        self._refresh_available()

    # ── Sources Tab ───────────────────────────────────────────────────────────

    def _sources_tab(self):
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(12, 12, 12, 12)

        # Available
        left = QVBoxLayout()
        left.addWidget(QLabel("Available NDI Sources:"))
        self._available_list = QListWidget()
        self._available_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        left.addWidget(self._available_list)
        refresh_btn = QPushButton("⟳ Refresh")
        refresh_btn.clicked.connect(self._refresh_available)
        left.addWidget(refresh_btn)
        layout.addLayout(left)

        # Arrows
        mid = QVBoxLayout()
        mid.addStretch()
        add_btn = QPushButton("→ Add")
        add_btn.clicked.connect(self._add_sources)
        remove_btn = QPushButton("← Remove")
        remove_btn.clicked.connect(self._remove_sources)
        mid.addWidget(add_btn)
        mid.addSpacing(8)
        mid.addWidget(remove_btn)
        mid.addStretch()
        layout.addLayout(mid)

        # Selected
        right = QVBoxLayout()
        right.addWidget(QLabel("Selected Sources (display order):"))
        self._selected_list = QListWidget()
        self._selected_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        right.addWidget(self._selected_list)

        order_layout = QHBoxLayout()
        up_btn = QPushButton("↑ Up")
        up_btn.clicked.connect(self._move_up)
        down_btn = QPushButton("↓ Down")
        down_btn.clicked.connect(self._move_down)
        order_layout.addWidget(up_btn)
        order_layout.addWidget(down_btn)
        right.addLayout(order_layout)
        layout.addLayout(right)

        # Populate selected
        for name in self.settings.get("selected_sources", []):
            self._selected_list.addItem(name)

        return w

    def _refresh_available(self):
        current_available = set(
            self._available_list.item(i).text()
            for i in range(self._available_list.count())
        )
        discovered = set(self.ndi_manager.get_available_sources())
        new_sources = discovered - current_available
        for name in sorted(new_sources):
            self._available_list.addItem(name)

    def _add_sources(self):
        selected_already = set(
            self._selected_list.item(i).text()
            for i in range(self._selected_list.count())
        )
        for item in self._available_list.selectedItems():
            if item.text() not in selected_already:
                self._selected_list.addItem(item.text())

    def _remove_sources(self):
        for item in self._selected_list.selectedItems():
            self._selected_list.takeItem(self._selected_list.row(item))

    def _move_up(self):
        row = self._selected_list.currentRow()
        if row > 0:
            item = self._selected_list.takeItem(row)
            self._selected_list.insertItem(row - 1, item)
            self._selected_list.setCurrentRow(row - 1)

    def _move_down(self):
        row = self._selected_list.currentRow()
        if row < self._selected_list.count() - 1:
            item = self._selected_list.takeItem(row)
            self._selected_list.insertItem(row + 1, item)
            self._selected_list.setCurrentRow(row + 1)

    # ── Output Tab ────────────────────────────────────────────────────────────

    def _output_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self._output_name = QLineEdit(self.settings.get("output_ndi_name", "NDI Multiview Output"))
        form.addRow("NDI Output Name:", self._output_name)

        self._output_fps = QSpinBox()
        self._output_fps.setRange(1, 60)
        self._output_fps.setValue(self.settings.get("output_fps", 25))
        form.addRow("Output FPS:", self._output_fps)

        self._output_w = QSpinBox()
        self._output_w.setRange(320, 7680)
        self._output_w.setSingleStep(16)
        self._output_w.setValue(self.settings.get("output_width", 1920))
        form.addRow("Output Width:", self._output_w)

        self._output_h = QSpinBox()
        self._output_h.setRange(180, 4320)
        self._output_h.setSingleStep(16)
        self._output_h.setValue(self.settings.get("output_height", 1080))
        form.addRow("Output Height:", self._output_h)

        return w

    # ── Display Tab ───────────────────────────────────────────────────────────

    def _display_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self._mv_cols = QSpinBox()
        self._mv_cols.setRange(1, 8)
        self._mv_cols.setValue(self.settings.get("multiview_columns", 2))
        form.addRow("Multiview Columns:", self._mv_cols)

        self._clock_fmt = QLineEdit(self.settings.get("clock_format", "%H:%M:%S"))
        form.addRow("Clock Format:", self._clock_fmt)

        self._date_fmt = QLineEdit(self.settings.get("clock_date_format", "%A %d %B %Y"))
        form.addRow("Date Format:", self._date_fmt)

        self._font_label = QSpinBox()
        self._font_label.setRange(8, 48)
        self._font_label.setValue(self.settings.get("font_size_label", 14))
        form.addRow("Label Font Size:", self._font_label)

        self._font_clock = QSpinBox()
        self._font_clock.setRange(16, 120)
        self._font_clock.setValue(self.settings.get("font_size_clock", 48))
        form.addRow("Clock Font Size:", self._font_clock)

        form.addRow(QLabel("<i>Restart app after changing display settings.</i>"))
        return w

    # ── Companion Tab ─────────────────────────────────────────────────────────

    def _companion_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        form = QFormLayout()
        self._companion_port = QSpinBox()
        self._companion_port.setRange(1024, 65535)
        self._companion_port.setValue(self.settings.get("companion_port", 8080))
        form.addRow("HTTP Port:", self._companion_port)
        layout.addLayout(form)

        info = QLabel(
            "<b>Bitfocus Companion Setup</b><br><br>"
            "1. Add a <b>Generic HTTP</b> module in Companion.<br>"
            "2. Set Base URL to <code>http://&lt;your-ip&gt;:PORT</code><br>"
            "3. Create buttons with action <b>POST /switch?view=ViewName</b><br>"
            "   or <b>POST /switch?index=0</b><br><br>"
            "<b>Available endpoints:</b><br>"
            "<code>GET  /views</code> – list all views<br>"
            "<code>GET  /status</code> – current view + sources<br>"
            "<code>POST /switch?view=Multiview</code><br>"
            "<code>POST /switch?index=1</code><br>"
            "<code>GET  /sources</code> – available NDI sources<br>"
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background: #16213e; padding: 12px; border-radius: 6px; "
            "color: #ccc; line-height: 1.6;"
        )
        layout.addWidget(info)
        layout.addStretch()
        return w

    # ── Save ──────────────────────────────────────────────────────────────────

    def _save_and_accept(self):
        selected = [
            self._selected_list.item(i).text()
            for i in range(self._selected_list.count())
        ]
        self.settings.set("selected_sources", selected)
        self.settings.set("output_ndi_name", self._output_name.text())
        self.settings.set("output_fps", self._output_fps.value())
        self.settings.set("output_width", self._output_w.value())
        self.settings.set("output_height", self._output_h.value())
        self.settings.set("multiview_columns", self._mv_cols.value())
        self.settings.set("clock_format", self._clock_fmt.text())
        self.settings.set("clock_date_format", self._date_fmt.text())
        self.settings.set("font_size_label", self._font_label.value())
        self.settings.set("font_size_clock", self._font_clock.value())
        self.settings.set("companion_port", self._companion_port.value())

        # Connect newly added / disconnect removed sources
        for name in selected:
            self.ndi_manager.connect_source(name)

        self.accept()
