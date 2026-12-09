CREATE TABLE IF NOT EXISTS experiments (
    id uuid PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    settings jsonb NOT NULL,
    roles jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id bigserial PRIMARY KEY,
    experiment_id uuid NOT NULL REFERENCES experiments(id),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    round_number integer NOT NULL,
    kind text NOT NULL,
    player text,
    payload jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS events_by_experiment ON events (experiment_id, kind);
