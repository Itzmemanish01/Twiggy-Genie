CREATE TABLE IF NOT EXISTS users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text UNIQUE,
    password_hash text,
    address text NOT NULL,
    city text NOT NULL,
    lat double precision NOT NULL,
    lng double precision NOT NULL,
    diet text NOT NULL CHECK (diet IN ('veg','jain','eggetarian','nonveg')),
    allergens text[] NOT NULL,
    budget integer NOT NULL CHECK (budget > 0)
);
CREATE TABLE IF NOT EXISTS sessions (
    digest text PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '7 days'
);
