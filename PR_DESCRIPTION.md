## Summary

This pull request hardens the **Finance Lab** FastAPI application and
MariaDB backend against every vulnerability identified in the security
audit and brings the implementation into full compliance with the
security specification (cahier des charges de securisation).

## Vulnerabilities Fixed

| # | Finding | OWASP | Severity |
|---|---------|-------|----------|
| F1 | SQL injection in client search | A03 | Critical |
| F2 | Plaintext password stored and returned | A02 | Critical |
| F3 | Open self-registration with attacker-chosen role | A01 | Critical |
| F4 | Unauthenticated client deletion | A01 | Critical |
| F5 | Internal stack trace leaked in error responses | A04 | High |
| F6 | Unvalidated transfer amount (negative / oversized) | A04 | Critical |
| F7 | Reflected XSS in the client detail page | A03 | High |

## Key Changes

- **SQL Injection Prevention (F1)**: Replaced every f-string / string
  concatenation with parameterised queries in `depot.py`.  All path and
  query parameters are validated (`422` on invalid input) before they
  reach the database layer.

- **Authentication & Password Security (F2)**:
  - Migrated all user passwords to salted `bcrypt` hashes.
  - `migrate_passwords.py` migrates existing cleartext rows in one shot.
  - `GET /utilisateurs` no longer returns the password field.
  - `POST /login` returns a signed JWT (15-minute expiry).
  - Generic `401` response on any authentication failure.

- **Role-Based Access Control (F3, F4)**:
  - `require_role()` dependency enforces minimum role on every route.
  - `401` for missing / invalid / expired tokens.
  - `403` for insufficient privileges.
  - `POST /inscription` restricted to `admin` only; the role is chosen by
    the admin, never by the caller.
  - `DELETE /clients/{id}` restricted to `admin`; returns `404` / `409`
    with clean messages.

- **Error Handling & CORS (F5)**:
  - Global exception handler returns a generic `500` message.
  - Full stack traces are logged server-side only.
  - CORS origins are listed explicitly (no `*`).
  - `DEBUG` is forced to `False`.

- **Input Validation & Atomic Transfers (F6)**:
  - Transfer amount: positive, ≤ 10 000, at most 2 decimals (`422`).
  - Source and destination must be distinct (`422`).
  - Insufficient balance → `409`, nothing changes.
  - Virement is wrapped in a single DB transaction (commit / rollback).
  - All field formats validated: login, password, email, phone, role,
    name, ID (`422` on any violation).

- **XSS Mitigation (F7)**:
  - `GET /clients/{id}/fiche` escapes every user-supplied value with
    `html.escape()` before rendering.

- **IBAN Masking (Criterion 14)**:
  - `lecteur` sees masked IBANs (first 4 + last 4 characters).
  - `gestionnaire` and `admin` see the full IBAN.

- **Least-Privilege Database Accounts & Secrets Management**:
  - `create_db_accounts.sql` creates three accounts with minimal grants
    (SELECT-only for lecteur, SELECT+INSERT+UPDATE for gestionnaire,
    all DML for admin).
  - The API connects with the account that matches the caller's role.
  - All credentials and the JWT signing secret are read from a `.env`
    file (gitignored).  No secret is in the versioned code.
  - `.gitignore` excludes `venv/`, `__pycache__/`, `.env`, `.jwt_secret`.

## Verification

- `postman_collection.json` contains **30+ test requests** covering:
  - Authorised access per role (200 / 201 / 204).
  - Unauthorised access (401 without token, 403 with insufficient role).
  - Input validation (422 for every invalid field).
  - Conflict and not-found cases (404, 409).
  - IBAN masking verification.
  - XSS payload neutralisation check.
  - SQL injection attempts (login, search, IDs) — all safely rejected.

- `test_api.py` provides a quick Python-only smoke test (no Postman
  required) for the most critical scenarios.

## Files Changed

| File | Change |
|------|--------|
| `main.py` | Validation, RBAC deps, error handler, IBAN masking, 409/404 handling |
| `auth.py` | New — bcrypt + JWT + `require_role` dependency |
| `db.py` | Role-based connection selection |
| `depot.py` | Parameterised queries, role param, new error types |
| `config.py` | Env-var driven, no secrets in code |
| `create_db_accounts.sql` | New — least-privilege account setup |
| `.env.example` | New — template for local secrets |
| `.gitignore` | New |
| `postman_collection.json` | New — full verification suite |
| `audit-report.md` | Updated |
| `journal_des_erreurs.md` | New |
| `test_api.py` | Quick smoke test |

