# Finance Lab — Security Hardening

FastAPI + MariaDB application audited and secured against the OWASP Top 10.

## What was done

The application was delivered **unsecured**.  A full audit identified 7
vulnerabilities (F1–F7), each fixed in a separate commit:

| Commit | Fix | OWASP |
|--------|-----|-------|
| `c6301bc` | Initial state (vulnerable) | — |
| `1593a12` | **F1** — SQL injection → parameterised queries | A03 |
| `2c910ef` | **F2, F3, F4** — bcrypt + JWT + RBAC | A02, A01 |
| `e89c826` | Secrets → `.env`; least-privilege DB accounts | A05 |
| `68783ed` | Postman suite, audit report, docs | — |

## Files

| File | Purpose |
|------|---------|
| `main.py` | FastAPI routes, validation, IBAN masking, error handler |
| `auth.py` | bcrypt hashing, JWT, `require_role()` dependency |
| `db.py` | PyMySQL connections (role-based account selection) |
| `depot.py` | Data access layer (parameterised queries) |
| `config.py` | Reads secrets from `.env` / environment |
| `create_db_accounts.sql` | Creates 3 least-privilege MariaDB accounts |
| `migrate_passwords.py` | One-shot cleartext → bcrypt migration |
| `schema.sql` / `seed.sql` | Database schema and test data |
| `init_db.py` | Creates the database and loads test data |
| `postman_collection.json` | 30+ test requests (import into Postman) |
| `test_api.py` | Quick Python smoke test (no Postman needed) |
| `audit-report.md` | Findings F1–F7 with OWASP mapping |
| `PR_DESCRIPTION.md` | Pull-request description |
| `journal_des_erreurs.md` | Troubleshooting log |

## Setup

```bash
# 1. Create the database
mariadb -u root -p < schema.sql
mariadb -u root -p < seed.sql

# 2. Create least-privilege accounts
mariadb -u root -p < create_db_accounts.sql

# 3. Configure secrets (never commit .env)
cp .env.example .env
# edit .env with your real passwords

# 4. Migrate existing cleartext passwords to bcrypt
pip install -r requirements.txt
python migrate_passwords.py

# 5. Run the API
python -m uvicorn main:app --port 8000
# Open http://127.0.0.1:8000/docs
```

## Demo accounts

| Login | Password | Role |
|-------|----------|------|
| admin | admin123 | admin |
| marie | marie2024 | gestionnaire |
| lucas | azerty | lecteur |

## Running the tests

### Postman
1. Import `postman_collection.json`.
2. Set `base_url` to `http://127.0.0.1:8000`.
3. Run the whole collection — all test scripts should pass.

### Python smoke test
```bash
python test_api.py
```

## Acceptance criteria (from the spec)

All 15 criteria in section 10 of the security specification are covered
by the Postman collection:

1. SQL injection attempts are safely rejected.
2. Every protected route returns 401 without a valid token.
3. Lecteur cannot create/modify/delete → 403.
4. Gestionnaire can create/modify but not delete → 403.
5. Admin can delete and manage users.
6. `/utilisateurs` never returns a password.
7. No plaintext passwords in the database.
8. No self-elevation to admin.
9. No data leakage via injected search/ID.
10. Negative/oversized/impossible transfers → 409/422, no balance change.
11. HTML in a name does not execute in the fiche page.
12. Invalid input → 422.
13. No internal details in error responses.
14. IBAN masked for lecteur, full for others.
15. App connects with least-privilege accounts; no secrets in the repo.
