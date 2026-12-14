BEGIN;

-- =========================================================
-- 1. EXTEND EXISTING ENTITY TABLES AND REMOVE UNUSED PAGE TITLES
-- =========================================================

ALTER TABLE individuals
    DROP COLUMN IF EXISTS page_title;

ALTER TABLE companies
    DROP COLUMN IF EXISTS page_title;

ALTER TABLE companies
    ALTER COLUMN trade_name TYPE TEXT,
    ADD COLUMN IF NOT EXISTS street_address TEXT,
    ADD COLUMN IF NOT EXISTS mailing_address TEXT,
    ADD COLUMN IF NOT EXISTS toll_free_number VARCHAR(50),
    ADD COLUMN IF NOT EXISTS email VARCHAR(255),
    ADD COLUMN IF NOT EXISTS sponsored_mlos INTEGER,
    ADD COLUMN IF NOT EXISTS fiscal_year_end VARCHAR(20),
    ADD COLUMN IF NOT EXISTS formed_in VARCHAR(255),
    ADD COLUMN IF NOT EXISTS date_formed DATE,
    ADD COLUMN IF NOT EXISTS stock_symbol VARCHAR(50),
    ADD COLUMN IF NOT EXISTS business_structure VARCHAR(255),
    ADD COLUMN IF NOT EXISTS has_regulatory_actions BOOLEAN,
    ADD COLUMN IF NOT EXISTS active_branch_count INTEGER,
    ADD COLUMN IF NOT EXISTS inactive_branch_count INTEGER,
    ADD COLUMN IF NOT EXISTS branches_url TEXT;


-- =========================================================
-- 2. COMPANY NAMES
-- Stores current trade names, prior trade names, and prior legal names.
-- =========================================================

CREATE TABLE IF NOT EXISTS company_names (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    name_type VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_company_names_company
        FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_company_name_type
        CHECK (
            name_type IN (
                'OTHER_TRADE',
                'PRIOR_OTHER_TRADE',
                'PRIOR_LEGAL'
            )
        ),

    CONSTRAINT uq_company_names
        UNIQUE (company_id, name_type, name)
);


-- =========================================================
-- 3. REGULATORS (Shared lookup)
-- =========================================================

CREATE TABLE IF NOT EXISTS regulators (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    home_url TEXT,
    complaint_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- =========================================================
-- 4. RESIDENT / REGISTERED AGENTS (Shared lookup)
-- =========================================================

CREATE TABLE IF NOT EXISTS resident_agents (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_name VARCHAR(255),
    agent_name VARCHAR(255),
    title VARCHAR(255),
    address TEXT,
    phone VARCHAR(50),
    fax VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_resident_agents_identity
    ON resident_agents (
        COALESCE(company_name, ''),
        COALESCE(agent_name, ''),
        COALESCE(title, ''),
        COALESCE(address, ''),
        COALESCE(phone, ''),
        COALESCE(fax, '')
    );


-- =========================================================
-- 5. COMPANY LICENSES / REGISTRATIONS
-- =========================================================

CREATE TABLE IF NOT EXISTS company_licenses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL,
    nmls_license_record_id BIGINT NOT NULL UNIQUE,
    regulator_id BIGINT NOT NULL,
    resident_agent_id BIGINT,
    license_name VARCHAR(255) NOT NULL,
    license_number VARCHAR(100),
    authorized_to_conduct_business BOOLEAN NOT NULL,
    is_active BOOLEAN NOT NULL,
    original_issue_date DATE,
    license_status VARCHAR(100),
    status_date DATE,
    renewed_through SMALLINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_company_licenses_company
        FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_company_licenses_regulator
        FOREIGN KEY (regulator_id)
        REFERENCES regulators(id),

    CONSTRAINT fk_company_licenses_resident_agent
        FOREIGN KEY (resident_agent_id)
        REFERENCES resident_agents(id)
);


-- =========================================================
-- 6. COMPANY LICENSE TRADE NAMES
-- =========================================================

CREATE TABLE IF NOT EXISTS company_license_trade_names (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_license_id BIGINT NOT NULL,
    trade_name VARCHAR(255) NOT NULL,

    CONSTRAINT fk_company_license_trade_names_license
        FOREIGN KEY (company_license_id)
        REFERENCES company_licenses(id)
        ON DELETE CASCADE,

    CONSTRAINT uq_company_license_trade_name
        UNIQUE (company_license_id, trade_name)
);


-- =========================================================
-- 7. COMPANY LICENSE STATUS HISTORY
-- =========================================================

CREATE TABLE IF NOT EXISTS company_license_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_license_id BIGINT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    end_status_label VARCHAR(100),
    authorized_to_conduct_business BOOLEAN NOT NULL,

    CONSTRAINT fk_company_license_status_history_license
        FOREIGN KEY (company_license_id)
        REFERENCES company_licenses(id)
        ON DELETE CASCADE,

    CONSTRAINT chk_company_license_history_dates
        CHECK (
            end_date IS NULL
            OR end_date >= start_date
        ),

    CONSTRAINT uq_company_license_status_history
        UNIQUE (company_license_id, start_date, authorized_to_conduct_business)
);


-- =========================================================
-- 8. COMPANY REGULATORY ACTIONS
-- =========================================================

CREATE TABLE IF NOT EXISTS company_regulatory_actions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL,
    regulator_name VARCHAR(255) NOT NULL,
    regulator_url TEXT,
    action_type VARCHAR(255) NOT NULL,
    action_date DATE,
    multi_state_action_id VARCHAR(100),
    docket_number VARCHAR(100),
    document_title VARCHAR(255),
    document_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_company_regulatory_actions_company
        FOREIGN KEY (company_id)
        REFERENCES companies(id)
        ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_company_regulatory_actions_identity
    ON company_regulatory_actions (
        company_id,
        regulator_name,
        action_type,
        COALESCE(action_date, DATE '0001-01-01'),
        COALESCE(docket_number, '')
    );


-- =========================================================
-- 9. INDEXES
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_company_names_company
    ON company_names(company_id);
CREATE INDEX IF NOT EXISTS idx_company_names_name
    ON company_names(name);

CREATE INDEX IF NOT EXISTS idx_company_licenses_company
    ON company_licenses(company_id);
CREATE INDEX IF NOT EXISTS idx_company_licenses_regulator
    ON company_licenses(regulator_id);
CREATE INDEX IF NOT EXISTS idx_company_licenses_resident_agent
    ON company_licenses(resident_agent_id);
CREATE INDEX IF NOT EXISTS idx_company_licenses_active
    ON company_licenses(company_id, is_active);

CREATE INDEX IF NOT EXISTS idx_company_license_trade_names_license
    ON company_license_trade_names(company_license_id);

CREATE INDEX IF NOT EXISTS idx_company_license_status_history_license
    ON company_license_status_history(company_license_id);

CREATE INDEX IF NOT EXISTS idx_company_regulatory_actions_company
    ON company_regulatory_actions(company_id);
CREATE INDEX IF NOT EXISTS idx_company_regulatory_actions_date
    ON company_regulatory_actions(action_date);

COMMIT;
