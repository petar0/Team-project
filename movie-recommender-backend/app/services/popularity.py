"""Popularity score: a weighted rating, the same idea IMDb uses for its Top 250.

    WR = v / (v + m) * R + m / (v + m) * C

R  average rating of the title
v  number of votes of the title
C  average rating over the whole catalogue
m  how many votes a title needs before its own average outweighs C

A title with three perfect votes stays close to C, so it cannot beat a title
that thousands of people rated highly.
"""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings

# Combine IMDb votes with ratings given in our application.
_UPDATE_AVERAGES = text("""
    UPDATE titles AS t
    SET vote_count = s.votes,
        average_rating = CASE WHEN s.votes > 0 THEN s.points / s.votes END
    FROM (
        SELECT x.id,
               CASE WHEN x.external_rating IS NULL THEN 0 ELSE x.external_votes END
                   + count(r.id) AS votes,
               coalesce(x.external_rating * x.external_votes, 0)
                   + coalesce(sum(r.score), 0) AS points
        FROM titles AS x
        LEFT JOIN ratings AS r ON r.title_id = x.id
        WHERE CAST(:title_id AS integer) IS NULL OR x.id = :title_id
        GROUP BY x.id
    ) AS s
    WHERE t.id = s.id
""")

_UPDATE_SCORES = text("""
    WITH catalogue AS (
        SELECT coalesce(avg(average_rating), 0) AS c,
               greatest(
                   coalesce(percentile_cont(:percentile) WITHIN GROUP (ORDER BY vote_count), 1), 1
               ) AS m
        FROM titles
        WHERE vote_count > 0
    )
    UPDATE titles AS t
    SET popularity_score =
        (t.vote_count * coalesce(t.average_rating, 0) + catalogue.m * catalogue.c)
        / (t.vote_count + catalogue.m)
    FROM catalogue
    WHERE CAST(:title_id AS integer) IS NULL OR t.id = :title_id
""")


def refresh_popularity(db: Session, title_id: int | None = None) -> None:
    """Recalculate one title, or the whole catalogue when title_id is None.

    A new rating refreshes only its own title, which is fast. C and m barely
    move from one vote; every import recalculates all titles.
    """
    db.flush()
    db.execute(_UPDATE_AVERAGES, {"title_id": title_id})
    db.execute(
        _UPDATE_SCORES,
        {"title_id": title_id, "percentile": get_settings().popularity_votes_percentile},
    )
