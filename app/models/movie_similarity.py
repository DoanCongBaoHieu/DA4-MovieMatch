"""Ánh xạ bảng láng giềng đã tính ngoại tuyến."""
from sqlalchemy import Column, ForeignKey, Integer, REAL, Table

from app.models.movie import metadata

movie_similarities = Table(
    "movie_similarities", metadata,
    Column("movie_id", ForeignKey("movies.movie_id"), primary_key=True),
    Column("similar_movie_id", ForeignKey("movies.movie_id"), primary_key=True),
    Column("similarity", REAL, nullable=False),
    Column("common_raters", Integer, nullable=False),
    Column("rank", Integer, nullable=False),
)
