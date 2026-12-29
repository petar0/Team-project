"""The search for good feature weights."""

import sys
from contextlib import nullcontext
from pathlib import Path

import pandas as pd
import pytest

from app.recommenders.catalogue import load_catalogue
from app.recommenders.content_based import ContentModel
from app.recommenders.content_features import WEIGHTS
from app.recommenders.evaluation import (
    evaluate,
    load_interactions,
    split_ratings,
    taste_at_equal_popularity,
)
from scripts import tune_content_weights as tuning
from scripts.import_csv import run_import


@pytest.fixture
def data(db) -> tuple:
    run_import(db, Path("data/sample"))
    return load_catalogue(db), *split_ratings(load_interactions(db))


def test_every_combination_has_all_features():
    for weights in [*tuning.ablation().values(), *tuning.combinations().values()]:
        assert weights.keys() == WEIGHTS.keys()
        assert sum(weights.values()) > 0
    assert tuning.ablation()["Without actors"]["actors"] == 0


def test_measures_the_same_model_as_the_application(data):
    catalogue, train, hidden = data
    doubled = {name: weight * 2 for name, weight in WEIGHTS.items()}  # only proportions matter
    row = tuning.measure("x", doubled, catalogue, train, hidden)
    model = ContentModel(catalogue)
    expected = evaluate(model, train, hidden, len(catalogue)).table.set_index("k").loc[10]
    assert row["ndcg"] == pytest.approx(expected["ndcg"])
    taste, _ = taste_at_equal_popularity(model, train, hidden, catalogue["imdb_id"].tolist())
    assert row["taste"] == pytest.approx(taste)


def test_uses_only_the_validation_part(db, data, monkeypatch, tmp_path):
    seen = []

    def remember(chosen, data) -> pd.DataFrame:
        seen.append(data)
        return pd.DataFrame(
            [tuning.measure(name, chosen[name], *data) for name in list(chosen)[:4]]
        )

    monkeypatch.setattr(tuning, "run", remember)  # without extra processes
    monkeypatch.setattr(tuning, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(sys, "argv", ["tune", "--grid", "--output", str(tmp_path)])
    assert tuning.main() == 0

    _, train, final_test = data
    hidden = set(zip(final_test["user"], final_test["imdb_id"], strict=True))
    for _, *parts in seen:
        for part in parts:
            assert not hidden & set(zip(part["user"], part["imdb_id"], strict=True))
        assert sum(map(len, parts)) == len(train)
    assert "Do not use these numbers" in (tmp_path / "weights.md").read_text(encoding="utf-8")
    assert (tmp_path / "features.png").read_bytes().startswith(b"\x89PNG")
