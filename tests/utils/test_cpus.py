import os

from midas.utils import cpus, usable_cpus


def test_usable_cpus_leaves_cores_free(monkeypatch):
    for n, want in [(8, 6), (4, 3), (2, 1), (1, 1), (64, 48)]:
        monkeypatch.setattr(os, "process_cpu_count", lambda n=n: n, raising=False)
        monkeypatch.setattr(os, "cpu_count", lambda n=n: n)
        assert usable_cpus() == want
    assert usable_cpus(share=0.5) == 32
    assert cpus.CPU_SHARE < 1


def test_auto_workers_uses_usable_cpus(monkeypatch):
    from midas.web import real

    monkeypatch.setattr(real, "usable_cpus", lambda: 6)
    monkeypatch.setattr(real, "_available_memory", lambda: 64e9)
    assert real.auto_workers() == 6
