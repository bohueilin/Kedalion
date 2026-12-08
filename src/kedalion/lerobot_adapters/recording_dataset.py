"""Create the recording dataset and acquire its thread-only image writer before connect."""

import json
from pathlib import Path
from queue import Empty
from tempfile import TemporaryDirectory

from kedalion.cleanup import cleanup_steps


def _start_image_writer(thread_count):
    from lerobot.datasets.image_writer import AsyncImageWriter

    class RecordingImageWriter(AsyncImageWriter):
        def abandon(self):
            # A single producer has already unwound. Remove queued scratch images and
            # signal daemon workers without waiting for any in-flight filesystem calls.
            while True:
                try:
                    self.queue.get_nowait()
                except Empty:
                    break
                self.queue.task_done()
            for _ in self.threads:
                self.queue.put_nowait(None)

        def __init__(self):
            try:
                super().__init__(num_processes=0, num_threads=thread_count)
            except BaseException as error:
                # LeRobot 0.6.1 appends each thread after start(). One more sentinel
                # covers interruption between a successful start and that append.
                # The failed writer has accepted no frames and is never published.
                if getattr(self, "queue", None) is not None:
                    with cleanup_steps(error) as attempt:
                        with attempt():
                            self.queue.put(None)
                        with attempt():
                            self.stop()
                raise

    return RecordingImageWriter()


class _InterruptedSave:
    # LeRobot 0.6.1 appends rows and video before it commits the episode metadata.
    _interrupted_range = None

    def save_episode(self, episode_data=None, parallel_encoding=True):
        if self._interrupted_range is not None:
            raise RuntimeError("interrupted save requires closing the recording")
        episode = self.meta.total_episodes
        start = self.meta.total_frames
        buffer = self.writer.episode_buffer if episode_data is None else episode_data
        stop = start + buffer["size"]
        try:
            return super().save_episode(episode_data, parallel_encoding)
        except BaseException:
            self._interrupted_range = (episode, start, stop)
            raise

    def finalize(self):
        if self._interrupted_range is None:
            return super().finalize()
        return close_saved_recording(self)

    def _mark_interrupted(self):
        episode, start, stop = self._interrupted_range
        marker = self.root / "meta/interrupted-save.json"
        marker.write_text(json.dumps({"episode": episode, "row_start": start, "row_stop": stop}))
        return marker

    def _restore_indexed_rows(self, marker):
        import pyarrow.parquet as pq

        episode, start, stop = self._interrupted_range
        meta = self.root / "meta"
        # Only the final data shard can contain the interrupted episode.
        episode_files = sorted((meta / "episodes").glob("chunk-*/*.parquet"))
        indexed_stop = 0
        if episode_files:
            last = pq.read_table(episode_files[-1], columns=["dataset_to_index"])
            indexed_stop = last["dataset_to_index"][-1].as_py()
        info = json.loads((meta / "info.json").read_text())
        if indexed_stop != start or indexed_stop != info["total_frames"]:
            # A failure inside the metadata commit can leave info and stats at
            # different generations. Their consistency needs independent review.
            raise ValueError("interrupted save reached episode metadata; retain the marker")
        data_files = sorted((self.root / "data").glob("chunk-*/*.parquet"))
        if data_files:
            _trim_unindexed_tail(data_files[-1], episode, start, stop)
        marker.unlink()
        self._interrupted_range = None


def _trim_unindexed_tail(path, episode, start, stop):
    import pyarrow.parquet as pq

    with pq.ParquetFile(path) as source:
        identities = source.read(columns=["index", "episode_index"])
        rows = identities.num_rows
        tail = sum(i >= start for i in identities["index"].to_pylist())
        if not tail:
            return
        indices = identities.slice(rows - tail)
        if (
            tail > stop - start
            or indices["index"].to_pylist() != list(range(start, start + tail))
            or indices["episode_index"].to_pylist() != [episode] * tail
        ):
            raise ValueError("unexpected interrupted row identities; retain the marker")
        if tail == rows:
            path.unlink()
            return
        # Preserve the original until the replacement has a complete footer.
        with TemporaryDirectory(dir=path.parent) as temporary:
            replacement = Path(temporary) / path.name
            with pq.ParquetWriter(replacement, source.schema_arrow, compression="snappy") as out:
                remaining = rows - tail
                for batch in source.iter_batches(batch_size=256):
                    saved = batch.slice(0, min(remaining, len(batch)))
                    out.write_batch(saved)
                    remaining -= len(saved)
                    if not remaining:
                        break
            replacement.replace(path)


def create_recording_dataset(repo_id, fps, *, image_writer_threads, **settings):
    from lerobot.datasets import LeRobotDataset

    # Native create() assigns its image_writer only after the constructor returns.
    # Acquire the dataset first so setup failures can finalize its metadata and writer.
    class RecordingDataset(_InterruptedSave, LeRobotDataset):
        pass

    dataset = RecordingDataset.create(repo_id, fps, image_writer_threads=0, **settings)
    try:
        if image_writer_threads:
            dataset.writer.image_writer = _start_image_writer(image_writer_threads)
    except BaseException as error:
        error.add_note("Partial dataset retained. Retry with a fresh dataset root.")
        with cleanup_steps(error) as attempt, attempt():
            dataset.finalize()
        raise
    return dataset


def close_saved_recording(dataset):
    """Seal already-saved LeRobot 0.6.1 rows without finalizing an interrupted episode."""
    writer = dataset.writer
    # DatasetWriter.__del__ otherwise invokes finalize(), which joins the image
    # queue and flushes pending videos during interpreter teardown.
    writer._finalized = True
    dataset._is_finalized = True
    marker = None
    with cleanup_steps() as attempt:
        if isinstance(dataset, _InterruptedSave) and dataset._interrupted_range is not None:
            with attempt():
                marker = dataset._mark_interrupted()
        with attempt():
            if writer.image_writer is not None:
                writer.image_writer.abandon()
                writer.image_writer = None
        with attempt():
            writer.close_writer()
        with attempt():
            try:
                dataset.meta.finalize()
            finally:
                # A failed native flush cannot safely retry after interpreter teardown.
                dataset.meta._finalized = True
    if marker is not None:
        dataset._restore_indexed_rows(marker)
