CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY CHECK (movie_id > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    genres TEXT NOT NULL,
    release_year INTEGER,
    average_rating REAL,
    rating_count INTEGER NOT NULL CHECK (rating_count >= 0),
    tmdb_id INTEGER CHECK (tmdb_id > 0),
    imdb_id TEXT,
    search_title TEXT COLLATE "C" NOT NULL,
    CHECK ((rating_count = 0 AND average_rating IS NULL)
        OR (rating_count > 0 AND average_rating IS NOT NULL AND average_rating BETWEEN 0.5 AND 5))
);

CREATE TABLE IF NOT EXISTS movie_similarities (
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    similar_movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    similarity REAL NOT NULL CHECK (similarity > 0 AND similarity <= 1),
    common_raters INTEGER NOT NULL CHECK (common_raters >= 3),
    rank INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 20),
    PRIMARY KEY (movie_id, similar_movie_id),
    UNIQUE (movie_id, rank) DEFERRABLE INITIALLY DEFERRED,
    CHECK (movie_id <> similar_movie_id)
);

CREATE INDEX IF NOT EXISTS ix_movies_popular ON movies (rating_count DESC, movie_id);
CREATE INDEX IF NOT EXISTS ix_movies_release_year ON movies (release_year);
CREATE INDEX IF NOT EXISTS ix_movies_genres ON movies USING gin (string_to_array(genres, '|'));
CREATE INDEX IF NOT EXISTS ix_movie_similarities_target ON movie_similarities (similar_movie_id);
