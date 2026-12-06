"""Research 19: StageMemory's per-stage rows against a fake torch.cuda (no GPU, no torch)."""

import types

import pytest

from steps.trellis2 import StageMemory

GB = 2**30


@pytest.fixture(autouse=True)
def no_sampler_thread(monkeypatch):
    """The 20 Hz sampler would catch the stages' moments at random: the tests call _sample themselves."""
    monkeypatch.setattr(StageMemory, "_poll", lambda self: None)


class FakeCuda:
    """Torch's pool (allocated, reserved) and memory outside it (`outside`), on a card that starts with `other` used."""

    def __init__(self):
        self.alloc = self.reserved = self.outside = 0
        self.peak_alloc = self.peak_reserved = 0
        self.other, self.total = 1 * GB, 8 * GB

    def set(self, alloc, reserved, outside=0):
        self.alloc, self.reserved, self.outside = alloc, reserved, outside
        self.peak_alloc, self.peak_reserved = (
            max(self.peak_alloc, alloc),
            max(self.peak_reserved, reserved),
        )

    def is_available(self):
        return True

    def mem_get_info(self):
        return self.total - (self.other + self.reserved + self.outside), self.total

    def memory_reserved(self):
        return self.reserved

    def max_memory_allocated(self):
        return self.peak_alloc

    def max_memory_reserved(self):
        return self.peak_reserved

    def reset_peak_memory_stats(self):
        self.peak_alloc, self.peak_reserved = self.alloc, self.reserved

    def synchronize(self):
        pass


class Pipe:
    def __init__(self, cuda):
        self.cuda = cuda

    def sample_sparse_structure(self):
        self.cuda.set(2 * GB, 3 * GB)
        self.cuda.set(1 * GB, 3 * GB)
        return "coords"

    def decode_shape_slat(self):
        # the kernels' own buffers, outside torch's pool
        self.cuda.set(4 * GB, 5 * GB, outside=2 * GB)
        self.cuda.set(1 * GB, 5 * GB, outside=0)
        return "mesh"

    def decode_latent(self):  # not a stage: it calls the decoder, which is the row
        return self.decode_shape_slat()

    def sample_tex_slat(self):
        return self.decode_tex_slat()  # nested: the outer stage's row only

    def decode_tex_slat(self):
        self.cuda.set(3 * GB, 5 * GB)
        return "tex"


def test_rows_peaks_outside_and_restore():
    cuda = FakeCuda()
    torch = types.SimpleNamespace(cuda=cuda)
    pipe = Pipe(cuda)
    mem = StageMemory(torch, pipe)
    assert pipe.sample_sparse_structure() == "coords"
    assert pipe.decode_latent() == "mesh"
    assert pipe.sample_tex_slat() == "tex"
    cuda.set(1 * GB, 6 * GB)  # simplify and bake after the stages
    m = mem.finish()
    rows = {r["stage"]: r for r in m["vram_stages"]}
    assert [r["stage"] for r in m["vram_stages"]] == [
        "sample_sparse_structure",
        "decode_shape_slat",
        "sample_tex_slat",
        "after",
    ]
    assert (
        rows["sample_sparse_structure"]["alloc_gb"] == 2
        and rows["sample_sparse_structure"]["reserved_gb"] == 3
    )
    # the decoder's 2 GB outside torch: only the sampler sees them (off here), not its row's own sample at the end
    assert (
        rows["decode_shape_slat"]["alloc_gb"] == 4 and rows["decode_shape_slat"]["reserved_gb"] == 5
    )
    assert rows["sample_tex_slat"]["alloc_gb"] == 3
    assert rows["after"]["reserved_gb"] == 6 and rows["after"]["card_gb"] == 6
    assert m["peak_vram_gb"] == 4 and m["peak_reserved_gb"] == 6 and m["peak_card_gb"] == 6
    # the methods are the class's again: no wrapper is left on a resident worker's pipe
    assert "decode_shape_slat" not in vars(pipe) and "sample_tex_slat" not in vars(pipe)


def test_outside_is_card_use_torch_does_not_hold():
    cuda = FakeCuda()
    pipe = Pipe(cuda)
    mem = StageMemory(types.SimpleNamespace(cuda=cuda), pipe)
    cuda.set(4 * GB, 5 * GB, outside=2 * GB)
    mem._sample()  # what the 20 Hz sampler does while a stage runs
    cuda.set(1 * GB, 5 * GB, outside=0)
    row = mem.finish()["vram_stages"][-1]
    assert row["card_gb"] == 7 and row["outside_gb"] == 2


def test_no_cuda_is_a_no_op():
    torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))
    pipe = Pipe(None)
    mem = StageMemory(torch, pipe)
    assert "decode_shape_slat" not in vars(pipe)
    assert mem.finish() == {"peak_vram_gb": 0.0, "peak_reserved_gb": 0.0}


def test_a_failed_run_is_closed_by_the_next():
    """Research 19 review: a run that raised before finish() leaves no wrappers to stack and no sampler running."""
    cuda = FakeCuda()
    torch = types.SimpleNamespace(cuda=cuda)
    pipe = Pipe(cuda)

    def boom():
        raise RuntimeError("Allocation on device")

    pipe.sample_tex_slat = boom  # on the instance, as a test of the wrapper over it
    first = StageMemory(torch, pipe)
    try:
        pipe.sample_tex_slat()
    except RuntimeError:
        pass
    assert first.depth == 0 and first.rows[-1]["stage"] == "sample_tex_slat"
    second = StageMemory(torch, pipe)  # the next job on a resident worker
    assert first.stop.is_set() and not first.thread.is_alive() and first.wrapped == []
    assert pipe.decode_shape_slat.__name__ == "stage"  # wrapped once, by the second
    pipe.decode_shape_slat()
    assert [r["stage"] for r in second.rows] == ["decode_shape_slat"]
    second.finish()
    assert "decode_shape_slat" not in vars(pipe) and StageMemory._open is None


def test_peaks_between_stages_count_for_the_run():
    cuda = FakeCuda()
    pipe = Pipe(cuda)
    mem = StageMemory(types.SimpleNamespace(cuda=cuda), pipe)
    pipe.sample_sparse_structure()
    cuda.set(7 * GB, 7 * GB)  # between two stages: no row of its own, but the run's peak
    cuda.set(1 * GB, 7 * GB)
    pipe.decode_tex_slat()
    m = mem.finish()
    assert m["peak_vram_gb"] == 7 and m["peak_reserved_gb"] == 7
    assert max(r["alloc_gb"] for r in m["vram_stages"]) == 3


def test_an_oom_report_that_fails_masks_nothing(monkeypatch, capsys):
    import sys

    from steps import _common

    def broken(*a, **k):
        raise RuntimeError("CUDA context lost")

    fake = types.SimpleNamespace(
        cuda=types.SimpleNamespace(is_available=lambda: True, mem_get_info=broken)
    )
    monkeypatch.setitem(sys.modules, "torch", fake)
    try:
        raise MemoryError("out of memory")
    except MemoryError as e:
        _common._oom_report(e)  # does not raise
    assert "Traceback" in capsys.readouterr().err
