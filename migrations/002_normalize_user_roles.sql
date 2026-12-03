BEGIN;

ALTER TABLE users
    DROP CONSTRAINT IF EXISTS users_role_check;

UPDATE users
SET role = lower(role);

ALTER TABLE users
    ALTER COLUMN role SET DEFAULT 'general';

ALTER TABLE users
    ADD CONSTRAINT users_role_check
        CHECK (role IN ('admin', 'general', 'individual', 'company'));

COMMIT;
