CREATE TABLE IF NOT EXISTS public.user_favorites (
    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL REFERENCES public.movies(movie_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ix_user_favorites_recent ON public.user_favorites (user_id, created_at DESC, movie_id DESC);

CREATE TABLE IF NOT EXISTS public.user_watchlist (
    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL REFERENCES public.movies(movie_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ix_user_watchlist_recent ON public.user_watchlist (user_id, created_at DESC, movie_id DESC);

CREATE TABLE IF NOT EXISTS public.user_history (
    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL REFERENCES public.movies(movie_id),
    last_viewed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ix_user_history_recent ON public.user_history (user_id, last_viewed_at DESC, movie_id DESC);

CREATE TABLE IF NOT EXISTS public.user_ratings (
    user_id BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL REFERENCES public.movies(movie_id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    rating NUMERIC NOT NULL CHECK (rating BETWEEN 0.5 AND 5 AND mod(rating, 0.5) = 0),
    PRIMARY KEY (user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ix_user_ratings_recent ON public.user_ratings (user_id, updated_at DESC, movie_id DESC);

CREATE TABLE IF NOT EXISTS public.user_library_imports (
    user_id BIGINT PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
