"""Create the recording dataset and acquire its thread-only image writer before connect."""

from queue import Empty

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


def create_recording_dataset(repo_id, fps, *, image_writer_threads, **settings):
    from lerobot.datasets import LeRobotDataset

    # Native create() assigns its image_writer only after the constructor returns.
    # Acquire the dataset first so setup failures can finalize its metadata and writer.
    dataset = LeRobotDataset.create(repo_id, fps, image_writer_threads=0, **settings)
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
    with cleanup_steps() as attempt:
        with attempt():
            if writer.image_writer is not None:
                writer.image_writer.abandon()
                writer.image_writer = None
        with attempt():
            writer.close_writer()
        with attempt():
            dataset.meta.finalize()
