BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM users
        WHERE role IS NOT NULL
          AND role NOT IN ('admin', 'general', 'individual', 'company')
    ) THEN
        RAISE EXCEPTION 'users contains unrecognized roles; resolve them before applying this migration';
    END IF;

    IF EXISTS (
        SELECT 1 FROM users
        WHERE username_ IS NULL OR btrim(username_) = '' OR password_ IS NULL
    ) THEN
        RAISE EXCEPTION 'users contains incomplete accounts; resolve them before applying this migration';
    END IF;

    IF EXISTS (
        SELECT 1 FROM users
        GROUP BY username_
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'users contains duplicate usernames; resolve them before applying this migration';
    END IF;
END
$$;

UPDATE users SET role = 'general' WHERE role IS NULL;

ALTER TABLE users
    ALTER COLUMN username_ SET NOT NULL,
    ALTER COLUMN password_ SET NOT NULL,
    ALTER COLUMN role SET DEFAULT 'general',
    ALTER COLUMN role SET NOT NULL;

ALTER TABLE users
    ADD CONSTRAINT users_username_unique UNIQUE (username_),
    ADD CONSTRAINT users_role_check
        CHECK (role IN ('admin', 'general', 'individual', 'company'));

COMMIT;
