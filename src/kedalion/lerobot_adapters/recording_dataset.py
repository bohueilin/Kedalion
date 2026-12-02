"""Create the recording dataset and acquire its thread-only image writer before connect."""

from kedalion.cleanup import cleanup_steps


def _start_image_writer(thread_count):
    from lerobot.datasets.image_writer import AsyncImageWriter

    class RecordingImageWriter(AsyncImageWriter):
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
