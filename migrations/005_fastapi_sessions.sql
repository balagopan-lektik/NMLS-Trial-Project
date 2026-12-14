CREATE TABLE IF NOT EXISTS fastapi_sessions (
    session_token_hash BYTEA PRIMARY KEY
        CHECK (octet_length(session_token_hash) = 32),
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    csrf_token_hash BYTEA NOT NULL
        CHECK (octet_length(csrf_token_hash) = 32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS fastapi_sessions_expires_at_idx
    ON fastapi_sessions (expires_at);
