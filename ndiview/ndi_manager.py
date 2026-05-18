"""
Management of NDI streams.

Uses cyndilib for source discovery, frame receiving, and output.
"""

import threading
import time
import logging
import numpy as np
from fractions import Fraction
from typing import Dict, Optional, List, Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

from cyndilib.finder import Finder
from cyndilib.receiver import Receiver, ReceiveFrameType
from cyndilib.video_frame import VideoFrameSync, VideoSendFrame
from cyndilib.sender import Sender
from cyndilib.wrapper.ndi_structs import FourCC
from cyndilib.wrapper.ndi_recv import RecvColorFormat, RecvBandwidth


@dataclass
class NDISource:
    name: str
    url: str = ""
    last_frame: Optional[np.ndarray] = field(default=None, repr=False)
    frame_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    connected: bool = False
    fps: float = 0.0
    width: int = 0
    height: int = 0


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------


class NDIManager:
    """
    Manages cyndilib-based NDI discovery, receive, and send.

    All public methods are thread-safe.
    Callbacks (on_frame, on_sources_changed) may fire from background threads;
    callers must marshal to the UI thread themselves (Qt signal/slot handles this).
    """

    def __init__(self, settings):
        self.settings = settings

        self._connected_sources: Dict[str, NDISource] = {}
        self._available_sources: List[str] = []
        self._lock = threading.Lock()

        # cyndilib objects
        self._finder: Optional[Finder] = None
        self._receivers: Dict[str, Receiver] = {}

        # User callbacks
        self._on_sources_changed: List[Callable] = []
        self._on_frame: List[Callable] = []

        self._running = False
        self._recv_threads: Dict[str, threading.Thread] = {}
        self._discovery_thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self):
        self._running = True

        self._finder = Finder()
        self._finder.open()

        self._discovery_thread = threading.Thread(
            target=self._discover_loop, daemon=True, name="ndi-discovery"
        )
        self._discovery_thread.start()

        logger.info("NDIManager started")

    def stop(self):
        self._running = False

        for name in list(self._receivers.keys()):
            self._teardown_receiver(name)
        if self._finder is not None and self._finder.is_open:
            self._finder.close()

        logger.info("NDIManager stopped")

    def get_available_sources(self) -> List[str]:
        """
        Get a list of the available NDI sources

        :return: Source list
        :rtype: List[str]
        """

        return list(self._available_sources)

    def get_active_sources(self) -> List[str]:
        return list(self._connected_sources.keys())

    def get_source(self, name: str) -> Optional[NDISource]:
        return self._connected_sources.get(name)

    def get_frame(self, name: str) -> Optional[np.ndarray]:
        src = self._connected_sources.get(name)
        if src:
            with src.frame_lock:
                return src.last_frame.copy() if src.last_frame is not None else None
        return None

    def connect_source(self, name: str):
        """Start a new receiving thread"""

        if name in self._connected_sources:
            # Already receiving for this thread
            return

        with self._lock:
            self._connected_sources[name] = NDISource(name=name)

        thread = threading.Thread(
            target=self._recv_loop, args=(name,), daemon=True, name=f"ndi-recv-{name}"
        )

        self._recv_threads[name] = thread

        thread.start()
        logger.info("Started listener for %s", name)

    def disconnect_source(self, name: str):
        with self._lock:
            self._connected_sources.pop(name, None)
        self._teardown_receiver(name)
        logger.info("Disconnected NDI source: %s", name)

    def on_sources_changed(self, cb: Callable):
        self._on_sources_changed.append(cb)

    def on_frame(self, cb: Callable):
        self._on_frame.append(cb)

    def _discover_loop(self):
        """
        Search for new NDI sources on the network.

        Will search for new sources and add them to the available
        options for the user. Will start listeners for any sources that
        are discovered and have already been selected.
        """

        while self._running:
            self._finder.wait_for_sources(timeout=0)
            names = self._finder.get_source_names()
            if set(names) != set(self._available_sources):
                self._available_sources = names
                for cb in self._on_sources_changed:
                    logging.info("Discovered sources: %s", ",".join(names))
                    cb(names)

            # Auto-connect any user-selected sources that have appeared
            selected = self.settings.get("selected_sources", [])
            for name in selected:
                if name not in self._connected_sources and name in names:
                    self.connect_source(name)

    def _recv_loop(self, source_name: str):

        # Resolve the cyndilib Source object from the finder
        cy_source = self._finder.get_source(source_name)

        recv = Receiver(
            color_format=RecvColorFormat.BGRX_BGRA,
            bandwidth=RecvBandwidth.highest,
        )

        # Attach a VideoFrameSync to the receiver's built-in FrameSync
        fs_video = VideoFrameSync()
        recv.frame_sync.set_video_frame(fs_video)
        recv.set_source(cy_source)

        with self._lock:
            self._receivers[source_name] = recv

        src = self._connected_sources.get(source_name)
        target_fps: int = self.settings.get("output_fps", 25)
        interval = 1.0 / target_fps

        while self._running and source_name in self._connected_sources:

            t0 = time.monotonic()

            # capture_video() is a blocking call that always succeeds —
            # it returns after handing us the next synchronised frame.
            recv.frame_sync.capture_video()

            w, h = fs_video.get_resolution()
            if w > 0 and h > 0:
                # VideoFrameSync exposes buffer protocol: shape is (h, w*4)
                # because pixels are packed BGRX (4 bytes each).
                # frame = np.frombuffer(fs_video, dtype=np.uint8)
                # frame = raw.reshape((h, w, 4)).copy()

                if src:
                    with src.frame_lock:
                        # src.last_frame = frame
                        src.connected = True
                        src.width = w
                        src.height = h

                    src.fps = fs_video.get_frame_rate()

                    for cb in self._on_frame:
                        cb(source_name, fs_video, src.width, src.height)

            # Pace ourselves to the target frame rate; FrameSync already
            # does its own timing but we don't want to spin needlessly.
            elapsed = time.monotonic() - t0
            sleep = interval - elapsed
            if sleep > 0:
                time.sleep(sleep)

        recv.disconnect()
        logger.debug("Receive loop exited for: %s", source_name)

    def _teardown_receiver(self, name: str):
        recv = self._receivers.pop(name, None)
        if recv is not None:
            try:
                recv.disconnect()
            except Exception:
                pass
