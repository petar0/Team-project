"""Turns the metadata of titles into numbers that can be compared.

Every title becomes one long sparse row. The row consists of blocks, one for each
kind of metadata, and every block has length 1 (or 0 when the metadata is missing).
The block of feature b is multiplied by sqrt(WEIGHTS[b]). The dot product of two
rows is then

    similarity(x, y) = sum over b of WEIGHTS[b] * cosine(x_b, y_b)

because sqrt(w) * sqrt(w) = w, and the cosine of vectors with length 1 is their
dot product. The weights add up to 1, so the similarity is between 0 and 1.

The theory is explained in docs/CONTENT_BASED_TECHNICAL_REPORT.md.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from math import sqrt

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

# How much each kind of metadata counts. They add up to 1 and were chosen with
# scripts/tune_content_weights.py, see "Feature weights" in the report. People say much more
# about taste than genres, because thousands of titles share the same genres.
CONTENT_WEIGHTS = {
    "genres": 0.05,
    "overview": 0.20,
    "actors": 0.30,
    "directors": 0.15,
    "writers": 0.15,
    "name": 0.05,
}
# These only refine a match. Two titles are not alike just because both are
# movies from the same years.
CONTEXT_WEIGHTS = {"title_type": 0.05, "start_year": 0.05}
WEIGHTS = CONTENT_WEIGHTS | CONTEXT_WEIGHTS


def _tokens(values: Iterable[str]) -> list[str]:
    """Values of a list column are compared whole, without splitting them into words."""
    return [value.strip().casefold() for value in values]


def _list_vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(analyzer=_tokens, dtype=np.float32)


def _text_vectorizer() -> TfidfVectorizer:
    """Lower case, no accents, no punctuation, no English stop words such as "the"."""
    return TfidfVectorizer(strip_accents="unicode", stop_words="english", dtype=np.float32)


def _fit(vectorizer: TfidfVectorizer, documents: Sequence) -> csr_matrix:
    """TF-IDF rows with length 1. Without a single word there are no columns."""
    analyze = vectorizer.build_analyzer()
    if not any(analyze(document) for document in documents):
        return csr_matrix((len(documents), 0), dtype=np.float32)
    return vectorizer.fit_transform(documents)


def _encode_years(years: pd.Series) -> csr_matrix:
    """Share every year between the two nearest decades: 1997 is 0.3 * 1990 + 0.7 * 2000.

    With one column per decade, 1999 and 2000 would have nothing in common. Here
    close years are always similar, and years more than 20 apart never are.
    """
    known = years.dropna().astype(int)
    if known.empty:
        return csr_matrix((len(years), 0), dtype=np.float32)
    rows = np.flatnonzero(years.notna())
    decade = (known.to_numpy() - known.min() // 10 * 10) // 10
    part = known.to_numpy() % 10 / 10
    values = np.concatenate([1 - part, part])
    positions = (np.concatenate([rows, rows]), np.concatenate([decade, decade + 1]))
    shape = (len(years), decade.max() + 2)
    return normalize(csr_matrix((values, positions), shape=shape, dtype=np.float32))


class FeatureSpace:
    """The feature matrix of a catalogue, with one row for each title.

    `matrix` is sparse: only values other than 0 are stored. A full table of all
    similarities between n titles would need n * n numbers and is never built.
    """

    def __init__(self, catalogue: pd.DataFrame, weights: Mapping[str, float] = WEIGHTS) -> None:
        self._genre_vectorizer = _list_vectorizer()
        blocks = {
            "genres": _fit(self._genre_vectorizer, catalogue["genres"].tolist()),
            "overview": _fit(_text_vectorizer(), catalogue["overview"].fillna("").tolist()),
            "actors": _fit(_list_vectorizer(), catalogue["actors"].tolist()),
            "directors": _fit(_list_vectorizer(), catalogue["directors"].tolist()),
            "writers": _fit(_list_vectorizer(), catalogue["writers"].tolist()),
            "name": _fit(_text_vectorizer(), catalogue["name"].fillna("").tolist()),
            # One value per title, so TF-IDF with length 1 is the same as one-hot encoding.
            "title_type": _fit(_list_vectorizer(), [[kind] for kind in catalogue["title_type"]]),
            "start_year": _encode_years(catalogue["start_year"]),
        }
        # In the order of WEIGHTS: genres first, the context features last.
        self.matrix: csr_matrix = hstack(
            [blocks[name] * sqrt(weight) for name, weight in weights.items()], format="csr"
        )
        self._genre_columns = blocks["genres"].shape[1]
        self._genre_factor = sqrt(weights["genres"])
        content_columns = sum(blocks[name].shape[1] for name in CONTENT_WEIGHTS)
        self.content = slice(0, content_columns)
        self._context = slice(content_columns, None)
        # A small copy of the last columns, so that they can be compared on their own.
        self._context_matrix = self.matrix[:, self._context]

    def encode_genres(self, names: Collection[str]) -> np.ndarray:
        """The vector of an imaginary title that has these genres and nothing else."""
        vector = np.zeros(self.matrix.shape[1], dtype=np.float32)
        if names and self._genre_columns:
            # Sorted, because the order of a set can differ between two runs.
            block = self._genre_vectorizer.transform([sorted(names)]).toarray()[0]
            vector[: self._genre_columns] = block * self._genre_factor
        return vector

    def similarity(self, vector: np.ndarray) -> np.ndarray:
        """Compare one vector with every title.

        Titles that match only in type or year get 0, because that is not a resemblance.
        """
        only_content = np.zeros_like(vector)
        only_content[self.content] = vector[self.content]
        content = self.matrix @ only_content
        return np.where(content > 0, content + self._context_matrix @ vector[self._context], 0)
