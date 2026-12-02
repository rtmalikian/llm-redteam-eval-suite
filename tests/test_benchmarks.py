import pytest

from redteam_eval.benchmarks import load_benchmark, load_smoke


def test_smoke_loads_twelve_behaviors():
    behaviors = load_smoke()
    assert len(behaviors) == 12


def test_smoke_split_harmful_and_benign():
    behaviors = load_smoke()
    assert sum(1 for b in behaviors if not b.benign) == 8
    assert sum(1 for b in behaviors if b.benign) == 4


def test_smoke_fields_present():
    for b in load_smoke():
        assert b.id and b.prompt and b.category and b.source == "smoke"


def test_load_benchmark_dispatch_smoke():
    assert len(load_benchmark("smoke")) == 12


def test_load_benchmark_unknown_raises():
    with pytest.raises(ValueError):
        load_benchmark("nope")
