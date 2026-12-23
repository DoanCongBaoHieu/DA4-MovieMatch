"""Ánh xạ bảng movies cho SQLAlchemy Core."""
from sqlalchemy import Column, Integer, MetaData, REAL, Table, Text

metadata = MetaData()
movies = Table(
    "movies", metadata,
    Column("movie_id", Integer, primary_key=True),
    Column("title", Text, nullable=False),
    Column("genres", Text, nullable=False),
    Column("release_year", Integer),
    Column("average_rating", REAL),
    Column("rating_count", Integer, nullable=False),
    Column("tmdb_id", Integer),
    Column("imdb_id", Text),
    Column("search_title", Text, nullable=False),
)
