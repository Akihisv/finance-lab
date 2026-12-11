-- ============================================================================
-- create_db_accounts.sql
-- Creates three least-privilege MariaDB accounts for the Finance Lab API.
--
-- Usage: run as an administrator (root or a user with GRANT privilege):
--   mariadb -u root -p < create_db_accounts.sql
--
-- The accounts read their passwords from the .env file (never committed to
-- Git).  The application code (config.py) loads these same values from
-- environment variables, so no secret lives in the repository.
-- ============================================================================

-- Drop any previous attempt (idempotent)
DROP USER IF EXISTS 'finance_lecteur'@'localhost';
DROP USER IF EXISTS 'finance_gestionnaire'@'localhost';
DROP USER IF EXISTS 'finance_admin'@'localhost';

-- ---- 1. Lecteur (read-only) ------------------------------------------------
-- Can SELECT on clients, comptes and transactions.
-- May read the utilisateurs table ONLY to verify a login (the app compares
-- the bcrypt hash in Python; the DB account itself only needs SELECT on
-- that column).
CREATE USER 'finance_lecteur'@'localhost' IDENTIFIED BY 'lecteur_pwd_change_me';

GRANT SELECT ON finance_lab.clients      TO 'finance_lecteur'@'localhost';
GRANT SELECT ON finance_lab.comptes      TO 'finance_lecteur'@'localhost';
GRANT SELECT ON finance_lab.transactions TO 'finance_lecteur'@'localhost';
GRANT SELECT ON finance_lab.utilisateurs TO 'finance_lecteur'@'localhost';

-- ---- 2. Gestionnaire (read + write, no delete) -----------------------------
-- SELECT, INSERT, UPDATE on the data tables.  No DELETE, no DDL.
CREATE USER 'finance_gestionnaire'@'localhost' IDENTIFIED BY 'gestionnaire_pwd_change_me';

GRANT SELECT, INSERT, UPDATE ON finance_lab.clients      TO 'finance_gestionnaire'@'localhost';
GRANT SELECT, UPDATE       ON finance_lab.comptes        TO 'finance_gestionnaire'@'localhost';
GRANT SELECT, INSERT       ON finance_lab.transactions   TO 'finance_gestionnaire'@'localhost';
GRANT SELECT               ON finance_lab.utilisateurs   TO 'finance_gestionnaire'@'localhost';

-- ---- 3. Admin (full data rights, no DDL) ----------------------------------
-- All DML on every table.  No GRANT, no CREATE/DROP/ALTER.
CREATE USER 'finance_admin'@'localhost' IDENTIFIED BY 'admin_pwd_change_me';

GRANT SELECT, INSERT, UPDATE, DELETE ON finance_lab.clients      TO 'finance_admin'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON finance_lab.comptes      TO 'finance_admin'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON finance_lab.transactions TO 'finance_admin'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON finance_lab.utilisateurs TO 'finance_admin'@'localhost';

FLUSH PRIVILEGES;

-- ---- Verification (optional, run manually) --------------------------------
-- SHOW GRANTS FOR 'finance_lecteur'@'localhost';
-- SHOW GRANTS FOR 'finance_gestionnaire'@'localhost';
-- SHOW GRANTS FOR 'finance_admin'@'localhost';

