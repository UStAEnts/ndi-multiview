"""
Single view widget – full-frame display of one NDI source with overlay.
"""

import numpy as np
from datetime import datetime
from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QSizePolicy
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QImage, QColor, QPainter, QFont


class SingleViewWidget(QWidget):
    """Displays a single NDI source full-screen with name/clock overlay."""

    def __init__(self, ndi_manager, source_name: str, settings, parent=None):
        super().__init__(parent)
        self.ndi_manager = ndi_manager
        self.source_name = source_name
        self.settings = settings
        self._last_frame: np.ndarray = None

        self.setStyleSheet("background: #000;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Video display
        self._video_label = QLabel()
        self._video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._video_label.setStyleSheet("background: #000;")
        layout.addWidget(self._video_label)

        # Bottom overlay bar
        overlay = QWidget()
        overlay.setFixedHeight(36)
        overlay.setStyleSheet("background: rgba(0,0,0,200);")
        bar = QHBoxLayout(overlay)
        bar.setContentsMargins(12, 0, 12, 0)

        self._source_label = QLabel(source_name)
        self._source_label.setStyleSheet(
            f"color: {settings.get('label_color','#fff')}; font-size: 16px; font-weight: bold;"
        )
        bar.addWidget(self._source_label)
        bar.addStretch()

        self._clock_label = QLabel("00:00:00")
        self._clock_label.setStyleSheet(
            f"color: {settings.get('clock_color','#00d2ff')}; font-size: 16px; font-family: monospace;"
        )
        bar.addWidget(self._clock_label)

        self._status_label = QLabel("● NO SIGNAL")
        self._status_label.setStyleSheet("color: #888; font-size: 13px;")
        bar.addWidget(self._status_label)

        layout.addWidget(overlay)

    def on_ndi_frame(self, source_name: str, frame: np.ndarray, width, height):
        if source_name != self.source_name:
            return
        self._last_frame = frame

        img = QImage(frame, width, height, QImage.Format.Format_RGB32)
        pix = QPixmap.fromImage(img)
        scaled = pix.scaled(
            self._video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._video_label.setPixmap(scaled)
        src = self.ndi_manager.get_source(source_name)

        if src:
            self._status_label.setText(f"● {src.width}×{src.height}  {src.fps:.0f}fps")
            self._status_label.setStyleSheet("color: #00e676; font-size: 13px;")

    def update_clock(self):
        now = datetime.now()
        self._clock_label.setText(
            now.strftime(self.settings.get("clock_format", "%H:%M:%S"))
        )

    def get_output_frame(self) -> np.ndarray:
        """Render widget to numpy BGRA frame for NDI output."""
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return None
        img = QImage(w, h, QImage.Format.Format_RGBX8888)
        img.fill(QColor("#000000"))
        painter = QPainter(img)
        self.render(painter)
        painter.end()
        ptr = img.bits()
        ptr.setsize(img.sizeInBytes())
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()
        # Qt RGBX8888 (R=0,G=1,B=2,X=3) → BGRX for cyndilib Sender
        out = arr[:, :, [2, 1, 0, 3]]
        return out
