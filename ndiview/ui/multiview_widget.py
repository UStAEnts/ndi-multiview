"""
Multiview widget – displays all NDI sources in a grid with a clock tile.
"""

import time
import logging
from cyndilib.video_frame import VideoFrameSync
import numpy as np
from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget,
    QGridLayout,
    QLabel,
    QFrame,
    QSizePolicy,
    QVBoxLayout,
)
from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtGui import QPixmap, QImage, QFont, QColor, QPainter, QPen, QBrush

logger = logging.getLogger(__name__)


class SourceTile(QFrame):
    """A single source tile in the multiview grid."""

    def __init__(self, source_name: str, settings, parent=None):
        super().__init__(parent)
        self.source_name = source_name
        self.settings = settings
        self._pixmap = None

        border = settings.get("border_color", "#16213e")
        self.setStyleSheet(f"""
            QFrame {{
                background: #000;
                border: 2px solid {border};
                border-radius: 4px;
            }}
        """)
        self.setMinimumSize(160, 90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        self._video_label = QLabel()
        self._video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._video_label.setStyleSheet("border: none; background: #000;")
        layout.addWidget(self._video_label)

        self._name_label = QLabel(source_name)
        self._name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font_sz = settings.get("font_size_label", 14)
        self._name_label.setStyleSheet(
            f"color: {settings.get('label_color','#fff')}; font-size: {font_sz}px; "
            f"font-weight: bold; background: rgba(0,0,0,160); border: none;"
        )
        self._name_label.setFixedHeight(22)
        layout.addWidget(self._name_label)

    def update_frame(self, frame: VideoFrameSync, width: int, height: int):
        if frame is None:
            return
        # cyndilib BGRX_BGRA → bytes are B,G,R,X  →  Qt RGB888 needs R,G,B
        # rgb = frame[:, :, [2, 1, 0]].copy()
        # img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888)
        # pix = QPixmap.fromImage(img)
        image = QImage(frame, width, height, QImage.Format.Format_RGB32)
        pix = QPixmap.fromImage(image)
        scaled = pix.scaled(
            self._video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        self._video_label.setPixmap(scaled)
        self._pixmap = scaled

    def set_active(self, active: bool):
        color = (
            self.settings.get("active_border_color", "#e94560")
            if active
            else self.settings.get("border_color", "#16213e")
        )
        self.setStyleSheet(f"""
            QFrame {{
                background: #000;
                border: 2px solid {color};
                border-radius: 4px;
            }}
        """)


class ClockTile(QFrame):
    """Clock/date tile for the multiview."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        border = settings.get("border_color", "#16213e")
        self.setStyleSheet(f"""
            QFrame {{
                background: #000818;
                border: 2px solid {border};
                border-radius: 4px;
            }}
        """)
        self.setMinimumSize(160, 90)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        clock_color = settings.get("clock_color", "#00d2ff")
        font_sz = settings.get("font_size_clock", 48)

        self._time_label = QLabel("00:00:00")
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._time_label.setStyleSheet(
            f"color: {clock_color}; font-size: {font_sz}px; "
            f"font-weight: bold; font-family: monospace; border: none;"
        )
        layout.addWidget(self._time_label)

        self._date_label = QLabel("")
        self._date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._date_label.setStyleSheet(f"color: #aaa; font-size: 14px; border: none;")
        layout.addWidget(self._date_label)

        self._name_label = QLabel("CLOCK")
        self._name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._name_label.setStyleSheet(
            f"color: {settings.get('label_color','#fff')}; font-size: {settings.get('font_size_label',14)}px; "
            f"font-weight: bold; background: rgba(0,0,0,160); border: none;"
        )
        self._name_label.setFixedHeight(22)
        layout.addWidget(self._name_label)

        self.update_clock()

    def update_clock(self):
        now = datetime.now()
        self._time_label.setText(
            now.strftime(self.settings.get("clock_format", "%H:%M:%S"))
        )
        self._date_label.setText(
            now.strftime(self.settings.get("clock_date_format", "%A %d %B %Y"))
        )


class MultiviewWidget(QWidget):
    """Grid of source tiles + clock tile."""

    def __init__(self, ndi_manager, settings, parent=None):
        super().__init__(parent)
        self.ndi_manager = ndi_manager
        self.settings = settings
        self._tiles: dict[str, SourceTile] = {}
        self._clock_tile: ClockTile = None

        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(6)

        self._rebuild()

    def _rebuild(self):
        # Clear
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._tiles.clear()

        sources = self.settings.get("selected_sources", [])
        cols = max(1, self.settings.get("multiview_columns", 2))

        # Build tiles list: clock first, then sources
        tiles = []
        self._clock_tile = ClockTile(self.settings)
        tiles.append(("__clock__", self._clock_tile))
        for name in sources:
            tile = SourceTile(name, self.settings)
            self._tiles[name] = tile
            tiles.append((name, tile))

        for i, (name, tile) in enumerate(tiles):
            row = i // cols
            col = i % cols
            self._layout.addWidget(tile, row, col)
            # Make rows/cols stretch equally
            self._layout.setRowStretch(row, 1)
            self._layout.setColumnStretch(col, 1)

    def on_ndi_frame(self, source_name: str, frame: np.ndarray, width, height):
        tile = self._tiles.get(source_name)
        if tile:
            tile.update_frame(frame, width, height)

    def update_clock(self):
        if self._clock_tile:
            self._clock_tile.update_clock()

    def get_output_frame(self) -> np.ndarray:
        """Render the entire multiview widget to a numpy BGRA frame."""
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return None
        img = QImage(w, h, QImage.Format.Format_RGBX8888)
        img.fill(QColor(self.settings.get("background_color", "#1a1a2e")))
        painter = QPainter(img)
        self.render(painter)
        painter.end()
        ptr = img.bits()
        ptr.setsize(img.sizeInBytes())
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()
        # Qt RGBX8888 → R=0,G=1,B=2,X=3  →  swap to BGRX for cyndilib Sender
        out = arr[:, :, [2, 1, 0, 3]]
        return out
