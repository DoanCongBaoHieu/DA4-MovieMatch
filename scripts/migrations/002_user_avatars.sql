CREATE TABLE IF NOT EXISTS public.user_avatars (
    user_id BIGINT PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    image_webp BYTEA NOT NULL CHECK (octet_length(image_webp) BETWEEN 1 AND 100000),
    version UUID NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
