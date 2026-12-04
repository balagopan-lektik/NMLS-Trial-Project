BEGIN;

-- =========================================================
-- 1. INDIVIDUALS
-- =========================================================

CREATE TABLE IF NOT EXISTS individuals (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nmls_id VARCHAR(50) NOT NULL UNIQUE,
    first_name VARCHAR(100),
    middle_name VARCHAR(100),
    last_name VARCHAR(100),
    other_names TEXT,
    prior_other_names TEXT,
    prior_legal_names TEXT,
    phone VARCHAR(50),
    fax VARCHAR(50),
    page_title VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- =========================================================
-- 2. COMPANIES
-- =========================================================

CREATE TABLE IF NOT EXISTS companies (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nmls_id VARCHAR(50) NOT NULL UNIQUE,
    legal_name VARCHAR(255) NOT NULL,
    trade_name VARCHAR(255),
    phone VARCHAR(50),
    fax VARCHAR(50),
    website VARCHAR(255),
    page_title VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- =========================================================
-- 3. EMPLOYMENT RELATIONSHIPS
-- Junction table: Companies <-> Individuals
-- Supports multiple historical employment periods.
-- =========================================================

CREATE TABLE IF NOT EXISTS employment_relationships (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL,
    individual_id BIGINT NOT NULL,
    authorization_status VARCHAR(100),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    start_date DATE,
    end_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_employment_company
        FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_employment_individual
        FOREIGN KEY (individual_id)
        REFERENCES individuals(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_employment_dates
        CHECK (
            start_date IS NULL
            OR end_date IS NULL
            OR end_date >= start_date
        )
);


-- =========================================================
-- 4. INDIVIDUAL LICENSES
-- One individual can have multiple licenses.
-- =========================================================

CREATE TABLE IF NOT EXISTS individual_licenses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    individual_id BIGINT NOT NULL,
    regulator_name VARCHAR(255) NOT NULL,
    license_type VARCHAR(100),
    license_status VARCHAR(100),
    license_number VARCHAR(100),
    issue_date DATE,
    original_issue_date DATE,
    expiration_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_license_individual
        FOREIGN KEY (individual_id)
        REFERENCES individuals(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_license_dates
        CHECK (
            issue_date IS NULL
            OR expiration_date IS NULL
            OR expiration_date >= issue_date
        )
);


-- =========================================================
-- 5. INDIVIDUAL REGULATORY ACTIONS
-- One individual can have multiple regulatory actions.
-- =========================================================

CREATE TABLE IF NOT EXISTS individual_regulatory_actions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    individual_id BIGINT NOT NULL,
    action_source VARCHAR(50) NOT NULL,
    authority_type VARCHAR(255),
    action_type VARCHAR(255),
    issue_date DATE,
    summary TEXT,
    source_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_regulatory_individual
        FOREIGN KEY (individual_id)
        REFERENCES individuals(id)
        ON DELETE CASCADE
);


-- =========================================================
-- 6. INDIVIDUAL NAMES
-- Stores multiple current and historical names.
-- =========================================================

CREATE TABLE IF NOT EXISTS individual_names (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    individual_id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    name_type VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_individual_names
        FOREIGN KEY (individual_id)
        REFERENCES individuals(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_individual_name_type
        CHECK (
            name_type IN (
                'LEGAL',
                'OTHER',
                'PRIOR_LEGAL',
                'PRIOR_OTHER'
            )
        )
);


-- =========================================================
-- 7. USERS (If not already created by existing migrations)
-- =========================================================

CREATE TABLE IF NOT EXISTS users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username_text VARCHAR(100) NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'user',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Case-insensitive username uniqueness (conditional check)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes WHERE indexname = 'uq_users_username'
    ) THEN
        CREATE UNIQUE INDEX uq_users_username ON users (LOWER(username_text));
    END IF;
END $$;


-- =========================================================
-- 8. USER SESSIONS (connect-pg-simple compatible)
-- =========================================================

CREATE TABLE IF NOT EXISTS user_sessions (
    sid VARCHAR NOT NULL PRIMARY KEY,
    sess JSON NOT NULL,
    expire TIMESTAMP(6) NOT NULL
);


-- =========================================================
-- 9. INDEXES
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_employment_company ON employment_relationships(company_id);
CREATE INDEX IF NOT EXISTS idx_employment_individual ON employment_relationships(individual_id);
CREATE INDEX IF NOT EXISTS idx_employment_active ON employment_relationships(individual_id) WHERE is_active = TRUE;

CREATE INDEX IF NOT EXISTS idx_licenses_individual ON individual_licenses(individual_id);
CREATE INDEX IF NOT EXISTS idx_licenses_status ON individual_licenses(license_status);

CREATE INDEX IF NOT EXISTS idx_regulatory_individual ON individual_regulatory_actions(individual_id);
CREATE INDEX IF NOT EXISTS idx_regulatory_issue_date ON individual_regulatory_actions(issue_date);

CREATE INDEX IF NOT EXISTS idx_individual_names_individual ON individual_names(individual_id);
CREATE INDEX IF NOT EXISTS idx_individual_names_name ON individual_names(name);

CREATE INDEX IF NOT EXISTS idx_user_sessions_expire ON user_sessions(expire);


COMMIT;
