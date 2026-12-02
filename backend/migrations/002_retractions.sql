CREATE TABLE retractions (
    id uuid PRIMARY KEY,
    donation_id text NOT NULL UNIQUE,
    aliases jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(aliases) = 'array'),
    reason text NOT NULL CHECK (char_length(reason) BETWEEN 8 AND 600),
    created_by uuid REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now()
);
