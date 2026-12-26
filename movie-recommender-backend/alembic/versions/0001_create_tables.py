"""create tables

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Needed by the trigram search indexes on titles.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table(
        "genres",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genres")),
        sa.UniqueConstraint("name", name=op.f("uq_genres_name")),
    )
    op.create_table(
        "persons",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("imdb_id", sa.String(length=15), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("birth_year", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_persons")),
        sa.UniqueConstraint("imdb_id", name=op.f("uq_persons_imdb_id")),
    )
    op.create_index(op.f("ix_persons_name"), "persons", ["name"], unique=False)
    op.create_table(
        "titles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("imdb_id", sa.String(length=15), nullable=False),
        sa.Column("movielens_id", sa.Integer(), nullable=True),
        sa.Column("tmdb_id", sa.Integer(), nullable=True),
        sa.Column(
            "title_type",
            sa.Enum(
                "movie",
                "series",
                name="title_type",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=500), nullable=False),
        sa.Column("original_name", sa.String(length=500), nullable=True),
        sa.Column("start_year", sa.Integer(), nullable=True),
        sa.Column("end_year", sa.Integer(), nullable=True),
        sa.Column("runtime_minutes", sa.Integer(), nullable=True),
        sa.Column("overview", sa.Text(), nullable=True),
        sa.Column("poster_url", sa.String(length=1000), nullable=True),
        sa.Column("external_rating", sa.Float(), nullable=True),
        sa.Column("external_votes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("average_rating", sa.Float(), nullable=True),
        sa.Column("vote_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("popularity_score", sa.Float(), server_default="0", nullable=False),
        sa.CheckConstraint("end_year >= start_year", name=op.f("ck_titles_end_after_start")),
        sa.CheckConstraint(
            "external_rating BETWEEN 1 AND 10", name=op.f("ck_titles_external_rating_range")
        ),
        sa.CheckConstraint("external_votes >= 0", name=op.f("ck_titles_external_votes_positive")),
        sa.CheckConstraint("runtime_minutes > 0", name=op.f("ck_titles_runtime_positive")),
        sa.CheckConstraint(
            "start_year BETWEEN 1870 AND 2100", name=op.f("ck_titles_start_year_range")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_titles")),
        sa.UniqueConstraint("imdb_id", name=op.f("uq_titles_imdb_id")),
        sa.UniqueConstraint("movielens_id", name=op.f("uq_titles_movielens_id")),
    )
    op.create_index(op.f("ix_titles_average_rating"), "titles", ["average_rating"], unique=False)
    op.create_index(
        "ix_titles_name_trgm",
        "titles",
        ["name"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_titles_original_name_trgm",
        "titles",
        ["original_name"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"original_name": "gin_trgm_ops"},
    )
    op.create_index(
        op.f("ix_titles_popularity_score"), "titles", ["popularity_score"], unique=False
    )
    op.create_index(op.f("ix_titles_start_year"), "titles", ["start_year"], unique=False)
    op.create_index(
        "ix_titles_title_type_start_year", "titles", ["title_type", "start_year"], unique=False
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("is_admin", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(
        "uq_users_username_lower", "users", [sa.literal_column("lower(username)")], unique=True
    )
    op.create_table(
        "external_ratings",
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("external_user_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("rated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("score BETWEEN 1 AND 10", name=op.f("ck_external_ratings_score_range")),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_external_ratings_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "source", "external_user_id", "title_id", name=op.f("pk_external_ratings")
        ),
    )
    op.create_index(
        op.f("ix_external_ratings_title_id"), "external_ratings", ["title_id"], unique=False
    )
    op.create_table(
        "favorites",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_favorites_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_favorites_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "title_id", name=op.f("pk_favorites")),
    )
    op.create_index(op.f("ix_favorites_title_id"), "favorites", ["title_id"], unique=False)
    op.create_table(
        "ratings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("score BETWEEN 1 AND 10", name=op.f("ck_ratings_score_range")),
        sa.ForeignKeyConstraint(
            ["title_id"], ["titles.id"], name=op.f("fk_ratings_title_id_titles"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_ratings_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ratings")),
        sa.UniqueConstraint("user_id", "title_id", name=op.f("uq_ratings_user_id_title_id")),
    )
    op.create_index(op.f("ix_ratings_title_id"), "ratings", ["title_id"], unique=False)
    op.create_table(
        "title_genres",
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("genre_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["genre_id"],
            ["genres.id"],
            name=op.f("fk_title_genres_genre_id_genres"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_title_genres_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("title_id", "genre_id", name=op.f("pk_title_genres")),
    )
    op.create_index(op.f("ix_title_genres_genre_id"), "title_genres", ["genre_id"], unique=False)
    op.create_table(
        "title_persons",
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "actor",
                "director",
                "writer",
                name="person_role",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("character_name", sa.String(length=500), nullable=True),
        sa.Column("billing_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["person_id"],
            ["persons.id"],
            name=op.f("fk_title_persons_person_id_persons"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_title_persons_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("title_id", "person_id", "role", name=op.f("pk_title_persons")),
    )
    op.create_index(
        op.f("ix_title_persons_person_id"), "title_persons", ["person_id"], unique=False
    )
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("genre_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["genre_id"],
            ["genres.id"],
            name=op.f("fk_user_preferences_genre_id_genres"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "genre_id", name=op.f("pk_user_preferences")),
    )
    op.create_index(
        op.f("ix_user_preferences_genre_id"), "user_preferences", ["genre_id"], unique=False
    )
    op.create_table(
        "watchlist",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title_id", sa.Integer(), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_watchlist_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_watchlist_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "title_id", name=op.f("pk_watchlist")),
    )
    op.create_index(op.f("ix_watchlist_title_id"), "watchlist", ["title_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_watchlist_title_id"), table_name="watchlist")
    op.drop_table("watchlist")
    op.drop_index(op.f("ix_user_preferences_genre_id"), table_name="user_preferences")
    op.drop_table("user_preferences")
    op.drop_index(op.f("ix_title_persons_person_id"), table_name="title_persons")
    op.drop_table("title_persons")
    op.drop_index(op.f("ix_title_genres_genre_id"), table_name="title_genres")
    op.drop_table("title_genres")
    op.drop_index(op.f("ix_ratings_title_id"), table_name="ratings")
    op.drop_table("ratings")
    op.drop_index(op.f("ix_favorites_title_id"), table_name="favorites")
    op.drop_table("favorites")
    op.drop_index(op.f("ix_external_ratings_title_id"), table_name="external_ratings")
    op.drop_table("external_ratings")
    op.drop_index("uq_users_username_lower", table_name="users")
    op.drop_table("users")
    op.drop_index("ix_titles_title_type_start_year", table_name="titles")
    op.drop_index(op.f("ix_titles_start_year"), table_name="titles")
    op.drop_index(op.f("ix_titles_popularity_score"), table_name="titles")
    op.drop_index(
        "ix_titles_original_name_trgm",
        table_name="titles",
        postgresql_using="gin",
        postgresql_ops={"original_name": "gin_trgm_ops"},
    )
    op.drop_index(
        "ix_titles_name_trgm",
        table_name="titles",
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.drop_index(op.f("ix_titles_average_rating"), table_name="titles")
    op.drop_table("titles")
    op.drop_index(op.f("ix_persons_name"), table_name="persons")
    op.drop_table("persons")
    op.drop_table("genres")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
