from __future__ import annotations

import queue
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from text_reader.chunking import chunk_text, normalize_text


StatusCallback = Callable[[str], None]


@dataclass
class SpeechJob:
    thread: threading.Thread
    stop_event: threading.Event
    pause_event: threading.Event
    error_holder: dict[str, Exception]

    def stop(self) -> None:
        self.stop_event.set()
        self.pause_event.clear()

    def pause(self) -> None:
        self.pause_event.set()

    def resume(self) -> None:
        self.pause_event.clear()

    def wait(self, timeout: float | None = None) -> None:
        self.thread.join(timeout)
        if not self.thread.is_alive() and "error" in self.error_holder:
            raise self.error_holder["error"]

    @property
    def is_alive(self) -> bool:
        return self.thread.is_alive()


class TextReader:
    def __init__(
        self,
        tts_client,
        speaker,
        max_chars: int = 2400,
        queue_size: int = 96,
        prefetch_chunks: int = 2,
        on_status: StatusCallback | None = None,
    ):
        self.tts_client = tts_client
        self.speaker = speaker
        self.max_chars = max_chars
        self.queue_size = queue_size
        self.prefetch_chunks = max(1, prefetch_chunks)
        self.on_status = on_status or (lambda _message: None)
        self._lock = threading.Lock()
        self._current_job: SpeechJob | None = None

    def speak(self, text: str) -> SpeechJob:
        normalized = normalize_text(text)
        if not normalized:
            raise ValueError("No selected text to read")

        with self._lock:
            self.stop()
            stop_event = threading.Event()
            pause_event = threading.Event()
            error_holder: dict[str, Exception] = {}
            thread = threading.Thread(
                target=self._run_job,
                args=(normalized, stop_event, pause_event, error_holder),
                name="TextReaderSpeechJob",
                daemon=True,
            )
            job = SpeechJob(
                thread=thread,
                stop_event=stop_event,
                pause_event=pause_event,
                error_holder=error_holder,
            )
            self._current_job = job
            thread.start()
            return job

    def stop(self) -> None:
        if self._current_job and self._current_job.is_alive:
            self._current_job.stop()

    def pause(self) -> None:
        if self._current_job and self._current_job.is_alive:
            self._current_job.pause()
            self.on_status("Paused")

    def resume(self) -> None:
        if self._current_job and self._current_job.is_alive:
            self._current_job.resume()
            self.on_status("Playing")

    def _run_job(
        self,
        text: str,
        stop_event: threading.Event,
        pause_event: threading.Event,
        error_holder: dict[str, Exception],
    ) -> None:
        audio_queue: queue.Queue[bytes | Exception | None] = queue.Queue(maxsize=self.queue_size)

        producer = threading.Thread(
            target=self._produce_audio,
            args=(text, audio_queue, stop_event),
            name="TextReaderTtsProducer",
            daemon=True,
        )

        try:
            producer.start()
            self.speaker.play(_queue_iter(audio_queue, stop_event), stop_event, pause_event)
        except Exception as exc:
            error_holder["error"] = exc
            self.on_status(f"Error: {exc}")
        finally:
            was_stopped = stop_event.is_set()
            stop_event.set()
            producer.join(timeout=2)
            if "error" not in error_holder:
                self.on_status("Stopped" if was_stopped else "Ready")

    def _produce_audio(
        self,
        text: str,
        audio_queue: queue.Queue[bytes | Exception | None],
        stop_event: threading.Event,
    ) -> None:
        try:
            chunks = list(chunk_text(text, max_chars=self.max_chars))
            total = len(chunks)
            active: dict[int, tuple[queue.Queue[bytes | Exception | None], threading.Thread]] = {}
            next_to_start = 0

            def start_chunk(chunk_index: int) -> None:
                chunk_queue: queue.Queue[bytes | Exception | None] = queue.Queue(maxsize=self.queue_size)
                thread = threading.Thread(
                    target=self._stream_chunk,
                    args=(chunks[chunk_index], chunk_queue, stop_event),
                    name=f"TextReaderTtsChunk{chunk_index + 1}",
                    daemon=True,
                )
                active[chunk_index] = (chunk_queue, thread)
                thread.start()

            while next_to_start < min(self.prefetch_chunks, total):
                start_chunk(next_to_start)
                next_to_start += 1

            for index in range(total):
                if stop_event.is_set():
                    break
                self.on_status(f"Reading chunk {index + 1} of {total}")
                chunk_queue, thread = active[index]
                while not stop_event.is_set():
                    try:
                        item = chunk_queue.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    if item is None:
                        break
                    if isinstance(item, Exception):
                        raise item
                    if not _put_queue(audio_queue, item, stop_event):
                        return
                thread.join(timeout=2)
                active.pop(index, None)
                if stop_event.is_set():
                    break
                if next_to_start < total:
                    start_chunk(next_to_start)
                    next_to_start += 1
            _put_queue(audio_queue, None, stop_event)
        except Exception as exc:
            _put_queue(audio_queue, exc, stop_event)
            _put_queue(audio_queue, None, stop_event)

    def _stream_chunk(
        self,
        chunk: str,
        chunk_queue: queue.Queue[bytes | Exception | None],
        stop_event: threading.Event,
    ) -> None:
        try:
            for audio_part in self.tts_client.stream_speech(chunk, stop_event=stop_event):
                if stop_event.is_set():
                    return
                if not _put_queue(chunk_queue, audio_part, stop_event):
                    return
            _put_queue(chunk_queue, None, stop_event)
        except Exception as exc:
            _put_queue(chunk_queue, exc, stop_event)
            _put_queue(chunk_queue, None, stop_event)


def _queue_iter(
    audio_queue: queue.Queue[bytes | Exception | None],
    stop_event: threading.Event,
) -> Iterable[bytes]:
    while not stop_event.is_set():
        try:
            item = audio_queue.get(timeout=0.1)
        except queue.Empty:
            continue
        if item is None:
            break
        if isinstance(item, Exception):
            raise item
        yield item


def _put_queue(
    audio_queue: queue.Queue[bytes | Exception | None],
    item: bytes | Exception | None,
    stop_event: threading.Event,
) -> bool:
    while not stop_event.is_set():
        try:
            audio_queue.put(item, timeout=0.1)
            return True
        except queue.Full:
            continue
    return False
