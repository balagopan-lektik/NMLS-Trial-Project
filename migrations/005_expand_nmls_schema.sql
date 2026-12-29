BEGIN;

-- =========================================================
-- 1. CONVERT NMLS VARCHAR(N) COLUMNS TO UNBOUNDED TEXT
-- Leaves auth/legacy tables (users, user_sessions) untouched.
-- =========================================================

ALTER TABLE individuals
    ALTER COLUMN nmls_id TYPE TEXT,
    ALTER COLUMN first_name TYPE TEXT,
    ALTER COLUMN middle_name TYPE TEXT,
    ALTER COLUMN last_name TYPE TEXT,
    ALTER COLUMN phone TYPE TEXT,
    ALTER COLUMN fax TYPE TEXT;

ALTER TABLE individual_names
    ALTER COLUMN name TYPE TEXT,
    ALTER COLUMN name_type TYPE TEXT;

ALTER TABLE individual_licenses
    ALTER COLUMN regulator_name TYPE TEXT,
    ALTER COLUMN regulator_name DROP NOT NULL,
    ALTER COLUMN license_type TYPE TEXT,
    ALTER COLUMN license_status TYPE TEXT,
    ALTER COLUMN license_number TYPE TEXT;

ALTER TABLE individual_regulatory_actions
    ALTER COLUMN action_source TYPE TEXT,
    ALTER COLUMN authority_type TYPE TEXT,
    ALTER COLUMN action_type TYPE TEXT;

ALTER TABLE employment_relationships
    ALTER COLUMN authorization_status TYPE TEXT;

ALTER TABLE companies
    ALTER COLUMN nmls_id TYPE TEXT,
    ALTER COLUMN legal_name TYPE TEXT,
    ALTER COLUMN phone TYPE TEXT,
    ALTER COLUMN fax TYPE TEXT,
    ALTER COLUMN website TYPE TEXT,
    ALTER COLUMN toll_free_number TYPE TEXT,
    ALTER COLUMN email TYPE TEXT,
    ALTER COLUMN fiscal_year_end TYPE TEXT,
    ALTER COLUMN formed_in TYPE TEXT,
    ALTER COLUMN stock_symbol TYPE TEXT,
    ALTER COLUMN business_structure TYPE TEXT;

ALTER TABLE company_names
    ALTER COLUMN name TYPE TEXT,
    ALTER COLUMN name_type TYPE TEXT;

ALTER TABLE regulators
    ALTER COLUMN name TYPE TEXT;

ALTER TABLE resident_agents
    ALTER COLUMN company_name TYPE TEXT,
    ALTER COLUMN agent_name TYPE TEXT,
    ALTER COLUMN title TYPE TEXT,
    ALTER COLUMN phone TYPE TEXT,
    ALTER COLUMN fax TYPE TEXT;

ALTER TABLE company_licenses
    ALTER COLUMN license_name TYPE TEXT,
    ALTER COLUMN license_number TYPE TEXT,
    ALTER COLUMN license_status TYPE TEXT;

ALTER TABLE company_license_trade_names
    ALTER COLUMN trade_name TYPE TEXT;

ALTER TABLE company_license_status_history
    ALTER COLUMN end_status_label TYPE TEXT;

ALTER TABLE company_regulatory_actions
    ALTER COLUMN regulator_name TYPE TEXT,
    ALTER COLUMN action_type TYPE TEXT,
    ALTER COLUMN multi_state_action_id TYPE TEXT,
    ALTER COLUMN docket_number TYPE TEXT,
    ALTER COLUMN document_title TYPE TEXT;


-- =========================================================
-- 2. EXTEND INDIVIDUAL LICENSES WITH SUPPLEMENTAL METADATA
-- =========================================================

ALTER TABLE individual_licenses
    ADD COLUMN IF NOT EXISTS authorized_to_conduct_business BOOLEAN,
    ADD COLUMN IF NOT EXISTS status_date DATE,
    ADD COLUMN IF NOT EXISTS renewed_through TEXT,
    ADD COLUMN IF NOT EXISTS regulator_url TEXT,
    ADD COLUMN IF NOT EXISTS complaint_url TEXT;


-- =========================================================
-- 3. INDIVIDUAL LICENSE STATUS HISTORY
-- =========================================================

CREATE TABLE IF NOT EXISTS individual_license_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    individual_license_id BIGINT NOT NULL,
    agency TEXT,
    start_date DATE,
    end_date DATE,
    end_status_label TEXT,
    authorized_to_conduct_business BOOLEAN,
    temporary_authority_begin_date DATE,

    CONSTRAINT fk_ind_lic_status_history_license
        FOREIGN KEY (individual_license_id)
        REFERENCES individual_licenses(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_ind_lic_history_dates
        CHECK (
            start_date IS NULL
            OR end_date IS NULL
            OR end_date >= start_date
        )
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ind_lic_status_history_identity
    ON individual_license_status_history (
        individual_license_id,
        COALESCE(agency, ''),
        COALESCE(start_date, DATE '0001-01-01'),
        (CASE
            WHEN authorized_to_conduct_business IS TRUE THEN 1
            WHEN authorized_to_conduct_business IS FALSE THEN 0
            ELSE -1
        END)
    );

CREATE INDEX IF NOT EXISTS idx_ind_lic_status_history_license
    ON individual_license_status_history(individual_license_id);


-- =========================================================
-- 4. INDIVIDUAL OFFICE LOCATIONS
-- =========================================================

CREATE TABLE IF NOT EXISTS individual_office_locations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    individual_id BIGINT NOT NULL,
    company_name TEXT,
    company_nmls_id TEXT,
    street_address TEXT,
    city_state_zip TEXT,
    phone TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_individual_office_locations_individual
        FOREIGN KEY (individual_id)
        REFERENCES individuals(id)
        ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_individual_office_locations_identity
    ON individual_office_locations (
        individual_id,
        COALESCE(company_name, ''),
        COALESCE(company_nmls_id, ''),
        COALESCE(street_address, ''),
        COALESCE(city_state_zip, ''),
        COALESCE(phone, '')
    );

CREATE INDEX IF NOT EXISTS idx_individual_office_locations_individual
    ON individual_office_locations(individual_id);

COMMIT;
