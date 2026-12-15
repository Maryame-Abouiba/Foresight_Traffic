CREATE TABLE IF NOT EXISTS congestion_predictions (
    id              SERIAL PRIMARY KEY,
    zone            TEXT        NOT NULL,
    commune         TEXT        NOT NULL,
    predicted_for   TIMESTAMPTZ NOT NULL,
    horizon_h       INTEGER     NOT NULL,
    predicted_index REAL        NOT NULL,
    level           TEXT        NOT NULL,
    source          TEXT        NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pred_zone_time
    ON congestion_predictions (zone, predicted_for);