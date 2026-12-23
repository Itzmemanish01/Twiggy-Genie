ALTER TABLE order_confirmations
    ADD COLUMN IF NOT EXISTS first_approval_received boolean NOT NULL DEFAULT false;
