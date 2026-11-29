"""Matched generated RGB treatment always delivers full native optimizer batches."""

import pytest


class Loader:
    def __init__(self, dataset, *, batch_size, drop_last, **kwargs):
        self.dataset, self.batch_size, self.drop_last = dataset, batch_size, drop_last
        self.kwargs = kwargs


def test_one_native_construction_keeps_sampler_and_restores_loader():
    from kedalion.lerobot_adapters.broader_rgb_loader import matched_batches

    source = list(range(124))
    original = Loader.__init__
    with matched_batches(Loader, 124, 8) as evidence:
        x = Loader(source, batch_size=8, drop_last=False, shuffle=True, num_workers=0)
    assert x.dataset is source and x.batch_size == 8 and x.drop_last is True
    assert x.kwargs == {"shuffle": True, "num_workers": 0} and Loader.__init__ is original
    assert evidence == [
        {
            "source_frames": 124,
            "batch_size": 8,
            "native_drop_last": False,
            "effective_drop_last": True,
            "unused_each_full_epoch": 4,
        }
    ]


@pytest.mark.parametrize(
    "case", ["absent", "wrong_length", "wrong_width", "wrong_setting", "repeated"]
)
def test_no_unreported_training_loader_or_unexpected_contract(case):
    from kedalion.lerobot_adapters.broader_rgb_loader import matched_batches

    original = Loader.__init__
    with pytest.raises(ValueError):
        with matched_batches(Loader, 124, 8):
            if case != "absent":
                Loader(
                    range(123 if case == "wrong_length" else 124),
                    batch_size=4 if case == "wrong_width" else 8,
                    drop_last=(case == "wrong_setting"),
                )
            if case == "repeated":
                Loader(range(124), batch_size=8, drop_last=False)
    assert Loader.__init__ is original


def test_accelerate_can_construct_its_internal_dataloader_after_native_training_loader():
    from kedalion.lerobot_adapters.broader_rgb_loader import matched_batches

    with matched_batches(Loader, 124, 8, caller_module=__name__) as evidence:
        Loader(range(124), batch_size=8, drop_last=False)
        # A separately defined function models another module calling the class at runtime.
        env = {"__name__": "accelerate.data_loader", "Loader": Loader}
        exec("def prepare(): return Loader(range(124),batch_size=1,drop_last=False)", env)
        assert env["prepare"]().drop_last is False
    assert len(evidence) == 1
