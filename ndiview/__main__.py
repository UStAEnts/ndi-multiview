#!/usr/bin/env python3
"""
NDI Multiview Application
- Receives multiple NDI feeds
- Displays multiview with clock
- Single-source views per feed
- Companion/StreamDeck control via HTTP API
- Settings UI for NDI source selection
"""

import sys
import threading
import logging
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from ndiview.ui.main_window import MainWindow
from ndiview.ndi_manager import NDIManager
from ndiview.companion_server import CompanionServer
from ndiview.settings_manager import SettingsManager

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NDI Multiview")
    app.setOrganizationName("NDITools")
    # app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    # Core managers
    settings = SettingsManager()
    ndi_manager = NDIManager(settings)

    # Main window
    window = MainWindow(ndi_manager, settings)
    window.show()

    # Companion HTTP server (runs in background thread)
    companion = CompanionServer(window, settings)
    companion_thread = threading.Thread(
        target=companion.run, daemon=True, name="companion-server"
    )
    companion_thread.start()
    logger.info(
        f"Companion HTTP server started on port {settings.get('companion_port', 8080)}"
    )

    # Start NDI
    ndi_manager.start()

    ret = app.exec()
    ndi_manager.stop()
    sys.exit(ret)


if __name__ == "__main__":
    main()
