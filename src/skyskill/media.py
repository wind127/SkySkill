"""Local, audio-free WebM and a sparse time-indexed frame track."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import imageio_ffmpeg  # type: ignore[import-untyped]
from PIL import Image, ImageChops, ImageOps, ImageStat

from .bundle import json_bytes
from .models import Event, Frame, Source, Trace
from .safety import SkySkillError

FPS = 4
MAX_SECONDS = 900


class Recording:
    """One authorized surface. Paused intervals are removed from both tracks."""

    def __init__(
        self, directory: Path, source: Source, width: int, height: int, *, video: bool = True
    ):
        if directory.exists() or directory.is_symlink():
            raise SkySkillError("Recording folder already exists. Choose an unused destination.")
        directory.mkdir(mode=0o700, parents=True)
        self.folder = directory
        self.source = source
        self.size = (width, height)
        self.video = video
        self.start = time.monotonic()
        self.hold: float | None = None
        self.events: list[Event] = []
        self.frames: list[Frame] = []
        self.closed = False
        self._duration: int | None = None
        self._last: Image.Image | None = None
        self._previous: bytes | None = None
        self._count = 0
        self._stream: Any = None
        self._seen = -1
        if video:
            (directory / "frames").mkdir()
            self._stream = imageio_ffmpeg.write_frames(
                str(directory / "screen.webm"),
                self.size,
                fps=FPS,
                codec="libvpx",
                quality=None,
                bitrate="1M",
                macro_block_size=2,
                output_params=[
                    "-deadline",
                    "realtime",
                    "-cpu-used",
                    "5",
                    "-threads",
                    "2",
                    "-g",
                    "16",
                ],
                ffmpeg_log_level="error",
            )
            self._stream.send(None)

    @property
    def elapsed(self) -> int:
        if self._duration is not None:
            return self._duration
        return max(0, int(((self.hold or time.monotonic()) - self.start) * 1000))

    @property
    def paused(self) -> bool:
        return self.hold is not None

    @property
    def full(self) -> bool:
        return self.elapsed >= MAX_SECONDS * 1000 or len(self.events) >= 4999

    def pause(self, paused: bool) -> None:
        if paused and self.hold is None:
            self.hold = time.monotonic()
        elif not paused and self.hold is not None:
            self.start += time.monotonic() - self.hold
            self.hold = None

    def add(self, event: Event) -> None:
        if self.closed or self.paused or self.full:
            return
        if self.events:
            last = self.events[-1]
            if event.op in {"review", "fill"} and (last.op, last.target, last.reason) == (
                event.op,
                event.target,
                event.reason,
            ):
                # The text itself and per-character cadence never enter the trace.
                self.events[-1] = event
                return
        self.events.append(event)

    def sample(self, image: Image.Image, *, final: bool = False) -> None:
        if not self.video or self.closed or self.paused or self.full:
            return
        now = self.elapsed
        index = int(now * FPS / 1000)
        if index < self._count and not final:
            return
        rgb = ImageOps.pad(image.convert("RGB"), self.size, color="#142036")
        raw = rgb.tobytes()
        while self._count < index:
            self._stream.send(self._previous or raw)
            self._count += 1
        self._stream.send(raw)
        self._count += 1
        self._previous = raw
        tiny = rgb.resize((80, 50), Image.Resampling.BILINEAR).convert("L")
        delta = 1.0
        if self._last is not None:
            delta = ImageStat.Stat(ImageChops.difference(tiny, self._last)).mean[0] / 255
        if (
            final
            or delta >= 0.01
            or self._seen != len(self.events)
            or not self.frames
            or now - self.frames[-1].t > 5000
        ):
            ref = Frame(t=now, file=f"frames/{len(self.frames):05d}.jpg", change=round(delta, 5))
            rgb.thumbnail((1024, 720), Image.Resampling.LANCZOS)
            rgb.save(self.folder / ref.file, "JPEG", quality=82)
            self.frames.append(ref)
            self._last = tiny
            self._seen = len(self.events)

    def close(self) -> None:
        if not self.closed:
            self._duration = self.elapsed
            self.closed = True
            if self._stream is not None:
                self._stream.close()

    def finish(self) -> Trace:
        self.close()
        if self.video and (not self.frames or not (self.folder / "screen.webm").is_file()):
            raise SkySkillError("No screen frames were captured. Try event-only recording.")
        if not self.events:
            raise SkySkillError("The recording contained no actions.")
        if self.full:
            self.events.append(Event(t=self.elapsed, op="review", reason="Recording limit reached"))
        trace = Trace(
            source=self.source,
            duration_ms=self.elapsed,
            events=tuple(self.events),
            frames=tuple(self.frames),
            video="screen.webm" if self.video else None,
            width=self.size[0],
            height=self.size[1],
        )
        with (self.folder / "trace.json").open("xb") as stream:
            stream.write(json_bytes(trace.model_dump(mode="json", exclude_none=True)))
        return trace
