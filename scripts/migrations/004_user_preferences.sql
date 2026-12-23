CREATE TABLE IF NOT EXISTS public.user_preferences (
    user_id BIGINT PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    recommendation_mode TEXT NOT NULL DEFAULT 'auto' CHECK (recommendation_mode IN ('auto', 'manual')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS public.user_preference_movies (
    user_id BIGINT NOT NULL REFERENCES public.user_preferences(user_id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL REFERENCES public.movies(movie_id),
    position SMALLINT NOT NULL CHECK (position BETWEEN 1 AND 5),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, movie_id),
    UNIQUE (user_id, position)
);
