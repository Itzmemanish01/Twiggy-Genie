CREATE TABLE IF NOT EXISTS carts (
    user_id uuid PRIMARY KEY REFERENCES users,
    version bigint NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cart_items (
    user_id uuid REFERENCES carts,
    dish_id text REFERENCES dishes,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 100),
    PRIMARY KEY (user_id,dish_id)
);
CREATE TABLE IF NOT EXISTS order_confirmations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users,
    version bigint NOT NULL,
    snapshot jsonb NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '5 minutes',
    used boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users,
    confirmation_id uuid UNIQUE NOT NULL REFERENCES order_confirmations,
    snapshot jsonb NOT NULL,
    placed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    cancelled boolean NOT NULL DEFAULT false
);
