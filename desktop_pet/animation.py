from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QImage, QPainter

from .character import Animation, Character, load_image


class AnimationPlayer(QObject):
    """Manifest-driven image animation with one-shot timing and short cross-fades."""

    frameChanged = Signal(QImage)
    frameIndexChanged = Signal(int)
    animationChanged = Signal(str)
    finished = Signal(str)

    def __init__(self, character: Character, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.character = character
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._advance)
        self._clip: Animation | None = None
        self._index = 0
        self._direction = 1
        self._priority = 0
        self._speed = 1.0
        self._paused = False
        self._paused_at: float | None = None
        self._remaining_ms = 0
        self._current_frame: QImage | None = None
        self._transition: tuple[QImage, QImage, float, int] | None = None
        self._transition_timer = QTimer(self)
        self._transition_timer.setInterval(16)
        self._transition_timer.timeout.connect(self._paint_transition_step)
        self._clock: Callable[[], float] = time.perf_counter

    @property
    def current_name(self) -> str | None:
        return self._clip.name if self._clip else None

    @property
    def current_frame(self) -> QImage | None:
        return self._current_frame

    @property
    def current_frame_index(self) -> int | None:
        return self._index if self._clip is not None else None

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def speed(self) -> float:
        return self._speed

    def play(self, name: str, priority: int = 0, speed: float | None = None, force: bool = False) -> bool:
        if name not in self.character.animations:
            raise KeyError(f"알 수 없는 애니메이션: {name}")
        if speed is not None:
            self.set_speed(speed)
        if not force and self._clip and self._clip.mode == "once" and self._timer.isActive():
            if priority < self._priority:
                return False
        clip = self.character.animations[name]
        previous = self._current_frame
        self._timer.stop()
        self._transition_timer.stop()
        self._transition = None
        self._clip = clip
        self._index = 0
        self._direction = 1
        self._priority = max(0, min(100, int(priority)))
        first = self._image_at(clip, 0)
        self.animationChanged.emit(name)
        self.frameIndexChanged.emit(self._index)
        if previous is not None and clip.transition_ms and not previous.isNull():
            self._begin_transition(previous, first, clip.transition_ms)
        else:
            self._current_frame = first
            self.frameChanged.emit(first)
        self._schedule_frame(clip.frames[0].duration_ms)
        return True

    def set_speed(self, speed: float) -> None:
        self._speed = max(0.1, min(4.0, float(speed)))

    def pause(self) -> None:
        if self._paused:
            return
        self._paused = True
        self._paused_at = self._clock()
        self._remaining_ms = max(0, self._timer.remainingTime()) if self._timer.isActive() else 0
        self._timer.stop()
        self._transition_timer.stop()

    def resume(self) -> None:
        if not self._paused:
            return
        self._paused = False
        if self._transition is not None and self._paused_at is not None:
            source, target, started, duration = self._transition
            self._transition = (source, target, started + self._clock() - self._paused_at, duration)
        self._paused_at = None
        if self._transition is not None:
            self._transition_timer.start()
        if self._clip:
            self._timer.start(self._remaining_ms or self._scaled_duration(self._clip.frames[self._index].duration_ms))

    def _image_at(self, clip: Animation, index: int) -> QImage:
        return load_image(str(clip.frames[index].path))

    def _scaled_duration(self, duration_ms: int) -> int:
        return max(1, round(duration_ms / self._speed))

    def _schedule_frame(self, duration_ms: int) -> None:
        self._remaining_ms = self._scaled_duration(duration_ms)
        if not self._paused:
            self._timer.start(self._remaining_ms)

    def _begin_transition(self, source: QImage, target: QImage, duration_ms: int) -> None:
        self._transition = (source, target, self._clock(), duration_ms)
        self._current_frame = source
        self._paint_transition_step()
        if duration_ms > 16 and not self._paused:
            self._transition_timer.start()

    def _paint_transition_step(self) -> None:
        if self._transition is None:
            return
        source, target, started, duration_ms = self._transition
        alpha = 1.0 if duration_ms <= 16 else min(1.0, max(0.0, (self._clock() - started) * 1000.0 / duration_ms))
        size = target.size().expandedTo(source.size())
        image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(1.0 - alpha)
        painter.drawImage(image.rect(), source)
        painter.setOpacity(alpha)
        painter.drawImage(image.rect(), target)
        painter.end()
        self._current_frame = image
        self.frameChanged.emit(image)
        if alpha >= 1.0:
            self._transition = None
            self._transition_timer.stop()
            self._current_frame = target
            self.frameChanged.emit(target)

    def _advance(self) -> None:
        if self._paused or self._clip is None:
            return
        frames = self._clip.frames
        count = len(frames)
        if self._clip.mode == "once" and self._index >= count - 1:
            finished = self._clip.name
            self._timer.stop()
            self.finished.emit(finished)
            return
        if count > 1 and self._clip.mode == "ping_pong":
            next_index = self._index + self._direction
            if next_index >= count:
                self._direction = -1
                next_index = count - 2
            elif next_index < 0:
                self._direction = 1
                next_index = 1
        elif self._index >= count - 1:
            next_index = 0
        else:
            next_index = self._index + 1
        self._index = next_index
        self.frameIndexChanged.emit(self._index)
        self._current_frame = self._image_at(self._clip, self._index)
        self.frameChanged.emit(self._current_frame)
        self._schedule_frame(self._clip.frames[self._index].duration_ms)
