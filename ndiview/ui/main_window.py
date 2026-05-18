"""Main application window."""

import logging
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QStackedWidget,
    QSizePolicy,
    QToolBar,
    QStatusBar,
    QMenuBar,
    QMenu,
    QFrame,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QMetaObject, Q_ARG
from PyQt6.QtGui import QAction, QIcon, QFont, QColor

from ndiview.ui.multiview_widget import MultiviewWidget
from ndiview.ui.single_view_widget import SingleViewWidget
from ndiview.ui.settings_dialog import SettingsDialog
from ndiview.ui.view_selector_bar import ViewSelectorBar

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    # Signal to switch view from any thread
    switch_view_signal = pyqtSignal(int)

    def __init__(self, ndi_manager, settings):
        super().__init__()
        self.ndi_manager = ndi_manager
        self.settings = settings
        self._views = []  # list of (name, widget)
        self._current_index = 0

        self.setWindowTitle("NDI Multiview")
        self.resize(1280, 720)
        self._apply_stylesheet()
        self._build_ui()
        self._build_views()

        # Connect NDI events
        ndi_manager.on_sources_changed(self._on_sources_changed)
        ndi_manager.on_frame(self._on_ndi_frame)

        # Output timer – composite and send to NDI
        # self._output_timer = QTimer()
        # self._output_timer.setInterval(1000 // self.settings.get("output_fps", 25))
        # self._output_timer.timeout.connect(self._push_output_frame)
        # self._output_timer.start()

        # Clock timer
        self._clock_timer = QTimer()
        self._clock_timer.setInterval(500)
        self._clock_timer.timeout.connect(self._update_clock_views)
        self._clock_timer.start()

        self.switch_view_signal.connect(self._do_switch_view)

    # ── UI Construction ───────────────────────────────────────────────────────

    def _apply_stylesheet(self):
        bg = self.settings.get("background_color", "#1a1a2e")
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {bg}; color: #ffffff; }}
            QPushButton {{
                background: #16213e; color: #ffffff; border: 1px solid #e94560;
                border-radius: 4px; padding: 6px 14px; font-size: 13px;
            }}
            QPushButton:hover {{ background: #e94560; }}
            QPushButton:checked {{ background: #e94560; }}
            QStatusBar {{ background: #0f0f1a; color: #888; font-size: 11px; }}
            QMenuBar {{ background: #0f0f1a; color: #ccc; }}
            QMenuBar::item:selected {{ background: #e94560; }}
            QMenu {{ background: #16213e; color: #fff; border: 1px solid #e94560; }}
            QMenu::item:selected {{ background: #e94560; }}
        """)

    def _build_ui(self):
        # Menu
        menubar = self.menuBar()
        file_menu = menubar.addMenu("File")
        settings_action = QAction("Settings…", self)
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self._open_settings)
        file_menu.addAction(settings_action)
        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = menubar.addMenu("View")
        fullscreen_action = QAction("Fullscreen", self)
        fullscreen_action.setShortcut("F11")
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        view_menu.addAction(fullscreen_action)

        help_menu = menubar.addMenu("Help")
        companion_action = QAction("Companion Setup…", self)
        companion_action.triggered.connect(self._show_companion_help)
        help_menu.addAction(companion_action)

        # Central area
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # View selector bar
        self._selector_bar = ViewSelectorBar()
        self._selector_bar.view_selected.connect(self._do_switch_view)
        layout.addWidget(self._selector_bar)

        # Stacked view container
        self._stack = QStackedWidget()
        layout.addWidget(self._stack)

        # Status bar
        self._status_label = QLabel("Ready")
        self._companion_label = QLabel(
            f"Companion: http://0.0.0.0:{self.settings.get('companion_port', 8080)}"
        )
        self._companion_label.setStyleSheet("color: #00d2ff; font-size: 11px;")
        self.statusBar().addWidget(self._status_label)
        self.statusBar().addPermanentWidget(self._companion_label)

    def _build_views(self):
        """Build multiview + single views from current selected sources."""
        # Clear existing
        while self._stack.count():
            w = self._stack.widget(0)
            self._stack.removeWidget(w)
        self._views.clear()

        sources = self.settings.get("selected_sources", [])

        # 1. Multiview
        mv = MultiviewWidget(self.ndi_manager, self.settings)
        self._add_view("Multiview", mv)

        # 2. One single view per source
        for name in sources:
            sv = SingleViewWidget(self.ndi_manager, name, self.settings)
            self._add_view(name, sv)

        # Rebuild selector bar
        self._selector_bar.set_views([n for n, _ in self._views], self._current_index)
        logger.info(f"Built {len(self._views)} views")

    def _add_view(self, name: str, widget: QWidget):
        self._views.append((name, widget))
        self._stack.addWidget(widget)

    # ── View Switching ────────────────────────────────────────────────────────

    def get_view_names(self):
        return [n for n, _ in self._views]

    def current_view_name(self):
        if self._views:
            return self._views[self._current_index][0]
        return ""

    def current_view_index(self):
        return self._current_index

    def switch_to_view_by_name(self, name: str) -> bool:
        for i, (n, _) in enumerate(self._views):
            if n.lower() == name.lower():
                self.switch_view_signal.emit(i)
                return True
        return False

    def switch_to_view_by_index(self, index: int) -> bool:
        if 0 <= index < len(self._views):
            self.switch_view_signal.emit(index)
            return True
        return False

    def _do_switch_view(self, index: int):
        if 0 <= index < len(self._views):
            self._current_index = index
            self._stack.setCurrentIndex(index)
            self._selector_bar.set_active(index)
            name = self._views[index][0]
            self._status_label.setText(f"View: {name}")
            logger.info(f"Switched to view {index}: {name}")

    # ── NDI Callbacks ─────────────────────────────────────────────────────────

    def _on_sources_changed(self, sources):
        self._status_label.setText(f"NDI sources: {len(sources)} available")

    def _on_ndi_frame(self, source_name, frame, width, height):
        # Forward to active view widgets
        for _, widget in self._views:
            if hasattr(widget, "on_ndi_frame"):
                widget.on_ndi_frame(source_name, frame, width, height)

    def _push_output_frame(self):
        """Grab current view's rendered frame and push to NDI sender."""
        if not self._views:
            return
        _, widget = self._views[self._current_index]
        if hasattr(widget, "get_output_frame"):
            frame = widget.get_output_frame()
            if frame is not None:
                self.ndi_manager.set_output_frame(frame)

    def _update_clock_views(self):
        for _, widget in self._views:
            if hasattr(widget, "update_clock"):
                widget.update_clock()

    # ── Misc ──────────────────────────────────────────────────────────────────

    def _open_settings(self):
        dlg = SettingsDialog(self.ndi_manager, self.settings, self)
        if dlg.exec():
            self._build_views()
            self._apply_stylesheet()

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _show_companion_help(self):
        from PyQt6.QtWidgets import QMessageBox

        port = self.settings.get("companion_port", 8080)
        msg = f"""<b>Companion / StreamDeck Setup</b><br><br>
Use <b>Generic HTTP</b> module in Companion.<br><br>
<b>Base URL:</b> http://&lt;this-pc-ip&gt;:{port}<br><br>
<b>Switch by view name:</b><br>
&nbsp;&nbsp;POST /switch?view=Multiview<br>
&nbsp;&nbsp;POST /switch?view=Demo+Source+1<br><br>
<b>Switch by index (0-based):</b><br>
&nbsp;&nbsp;POST /switch?index=0<br><br>
<b>Get all views:</b><br>
&nbsp;&nbsp;GET /views<br><br>
<b>Get current status:</b><br>
&nbsp;&nbsp;GET /status"""
        QMessageBox.information(self, "Companion Setup", msg)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_F11:
            self._toggle_fullscreen()
        # Number keys 1-9 switch views
        elif Qt.Key.Key_1 <= key <= Qt.Key.Key_9:
            idx = key - Qt.Key.Key_1
            self.switch_to_view_by_index(idx)
        super().keyPressEvent(event)
