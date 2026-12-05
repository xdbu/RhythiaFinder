"""
RhythiaFinder - Audio Preview Player
Integrates PySide6 QtMultimedia to preview songs directly from SSPM, RHM, ZIP, or extracted folders.
Cleanly resets FFmpeg decoder state across switches, supports post-EOF replay, pending seeks on load,
and reliable error reporting.
"""

from __future__ import annotations

import os
from typing import Optional
from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput


class AudioPlayer(QObject):
    """
    Manages audio playback for map song previews.
    """
    state_changed = Signal(bool)                 # is_playing
    position_changed = Signal(int, int)          # current_ms, total_ms
    playback_finished = Signal()                 # fired ONLY on natural EndOfMedia
    error_occurred = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._player = QMediaPlayer(self)
        self._audio_output = QAudioOutput(self)
        self._player.setAudioOutput(self._audio_output)

        self._current_path: Optional[str] = None
        self._switching_source: bool = False
        self._pending_seek_ms: Optional[int] = None
        self._audio_output.setVolume(0.7)  # 70% default volume

        self._player.playbackStateChanged.connect(self._on_playback_state_changed)
        self._player.mediaStatusChanged.connect(self._on_media_status_changed)
        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.errorOccurred.connect(self._on_error)

    def load_and_play(self, file_path: str, start_ms: int = 0):
        if not file_path or not os.path.exists(file_path) or os.path.getsize(file_path) < 64:
            self.unload()
            self.error_occurred.emit("Audio file missing or empty")
            return

        self._switching_source = True
        try:
            self._player.stop()
            self._player.setSource(QUrl())
            self._current_path = os.path.abspath(file_path)
            self._pending_seek_ms = max(0, int(start_ms)) if start_ms and start_ms > 0 else None
            url = QUrl.fromLocalFile(self._current_path)
            self._player.setSource(url)
        finally:
            self._switching_source = False

        self._player.play()

    def toggle(self):
        if self.is_playing:
            self.pause()
        elif self._current_path and os.path.exists(self._current_path):
            self.play()

    def play(self):
        if not (self._current_path and os.path.exists(self._current_path)):
            return
        status = self._player.mediaStatus()
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._player.setPosition(0)
        elif status in (QMediaPlayer.MediaStatus.InvalidMedia, QMediaPlayer.MediaStatus.NoMedia):
            url = QUrl.fromLocalFile(os.path.abspath(self._current_path))
            self._player.setSource(url)
        self._player.play()

    def pause(self):
        self._player.pause()

    def stop(self):
        self._pending_seek_ms = None
        self._player.stop()

    def unload(self):
        """Stops playback and detaches current media file so stale audio cannot replay."""
        self._pending_seek_ms = None
        self._current_path = None
        self._player.stop()
        self._player.setSource(QUrl())
        self.position_changed.emit(0, 0)

    def seek(self, position_ms: int):
        target = max(0, int(position_ms))
        if self._player.mediaStatus() in (
            QMediaPlayer.MediaStatus.LoadingMedia,
            QMediaPlayer.MediaStatus.NoMedia,
        ):
            self._pending_seek_ms = target
            return
        self._pending_seek_ms = None
        self._player.setPosition(target)

    def set_volume(self, volume_percent: int):
        vol = max(0.0, min(1.0, volume_percent / 100.0))
        self._audio_output.setVolume(vol)
        if volume_percent > 0 and self._audio_output.isMuted():
            self._audio_output.setMuted(False)

    def set_muted(self, muted: bool):
        self._audio_output.setMuted(muted)

    @property
    def is_muted(self) -> bool:
        return self._audio_output.isMuted()

    @property
    def current_path(self) -> Optional[str]:
        return self._current_path

    @property
    def is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @property
    def current_position_ms(self) -> int:
        return self._player.position()

    @property
    def duration_ms(self) -> int:
        return self._player.duration()

    def _on_playback_state_changed(self, state):
        if self._switching_source:
            return
        is_playing = (state == QMediaPlayer.PlaybackState.PlayingState)
        self.state_changed.emit(is_playing)

    def _on_media_status_changed(self, status):
        if status in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            if self._pending_seek_ms is not None and self._player.duration() > 0:
                pos = min(self._pending_seek_ms, max(0, self._player.duration() - 250))
                self._pending_seek_ms = None
                self._player.setPosition(pos)
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.playback_finished.emit()

    def _on_position_changed(self, pos: int):
        if not self._switching_source:
            self.position_changed.emit(pos, self._player.duration())

    def _on_duration_changed(self, dur: int):
        if self._switching_source:
            return
        if self._pending_seek_ms is not None and dur > 0:
            pos = min(self._pending_seek_ms, max(0, dur - 250))
            self._pending_seek_ms = None
            self._player.setPosition(pos)
        self.position_changed.emit(self._player.position(), dur)

    def _on_error(self, error, error_string):
        if self._switching_source:
            return
        if error != QMediaPlayer.Error.NoError:
            self.error_occurred.emit(error_string or str(error))
