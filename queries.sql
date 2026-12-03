CREATE TABLE users(
id SERIAL PRIMARY KEY,
username_ TEXT NOT NULL UNIQUE,
password_ TEXT NOT NULL,
role TEXT NOT NULL DEFAULT 'general',
CONSTRAINT users_role_check CHECK (role IN ('admin', 'general', 'individual', 'company'))
)