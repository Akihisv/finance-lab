# Security Audit Report â€” Finance Lab API

**Auditor**: [ton nom]
**Date**: [date du jour]
**Scope**: FastAPI application `Finance Lab` + MariaDB backend
**Methodology**: Manual review + active testing via the `/docs` Swagger UI and Postman

---

## Findings

### F1 â€” SQL Injection in client search
- **Route / component**: `GET /clients` (`nom` query parameter)
- **Description**: The `nom` parameter is concatenated directly into the SQL string via an f-string in `depot.py::lister_clients`. No input sanitisation or parameterised query is used.
- **Proof**: `GET /clients?nom='; DROP TABLE clients; --` returns `500` with a full stack trace. In a configuration where multi-statements are enabled (or via direct DB access), an attacker could execute arbitrary SQL.
- **Impact**: Full database read/write/delete. An attacker can exfiltrate every table, delete the schema, or escalate privileges.
- **OWASP category**: A03:2021 â€” Injection
- **Severity**: Critical
- **Fix**: Use parameterised queries (`WHERE nom LIKE %s` with `nom` passed as a bound parameter). Never assemble user input into the SQL text.

### F2 â€” Plaintext password returned by the login endpoint
- **Route / component**: `POST /login`
- **Description**: The login endpoint returns the whole user row, including the `mot_de_passe` field, in the JSON response. Passwords are stored in cleartext in the `utilisateurs` table.
- **Proof**: `POST /login` with `{"login":"admin","mot_de_passe":"admin123"}` returns `{"utilisateur":{"mot_de_passe":"admin123", ...}}`. `SELECT login, mot_de_passe FROM utilisateurs` shows all three passwords in cleartext.
- **Impact**: Anyone who can read the response (or the database) obtains every password in plaintext. No hashing, no salt, no protection.
- **OWASP category**: A02:2021 â€” Cryptographic Failures
- **Severity**: Critical
- **Fix**: Hash passwords with bcrypt (salt + iterations) at creation time. Compare hashes at login. Never return the password field in any response.

### F3 â€” Open self-registration with attacker-chosen role
- **Route / component**: `POST /inscription`
- **Description**: Any unauthenticated user can create a new account. The `role` field is read from the request body and stored as-is. There is no restriction on which role a registrant can pick.
- **Proof**: `POST /inscription` with `{"login":"hacker","mot_de_passe":"abc","role":"admin"}` returns `201` and a new `admin` account is created in the database.
- **Impact**: An attacker can grant themselves the `admin` role (full access) without any prior authentication. This is a privilege-escalation-by-design.
- **OWASP category**: A01:2021 â€” Broken Access Control
- **Severity**: Critical
- **Fix**: Remove the public `/inscription` route. Only an authenticated `admin` may create users, and the role is chosen by the admin, never by the caller.

### F4 â€” Unauthenticated client deletion
- **Route / component**: `DELETE /clients/{id_client}`
- **Description**: No authentication or role check is performed. Any caller can delete any client.
- **Proof**: `DELETE /clients/1` returns a response (500 after the delete, but the row is removed from the database). No token, no role required.
- **Impact**: Unauthorised deletion of customer data. Data integrity is destroyed. An attacker can wipe the client base at will.
- **OWASP category**: A01:2021 â€” Broken Access Control
- **Severity**: Critical
- **Fix**: Require a valid JWT. Restrict the route to the `admin` role only. Return 404 if the client does not exist.

### F5 â€” Internal stack trace leaked in error responses
- **Route / component**: Global exception handler (`main.py`)
- **Description**: The catch-all `Exception` handler returns the exception string, the exception class name, and the full `traceback.format_exc()` in the HTTP response body.
- **Proof**: `GET /clients/1; DROP TABLE clients` returns `500` with a body that contains the Python traceback, the SQL statement, and the table names.
- **Impact**: An attacker learns the internal code structure, the database schema, and the exact SQL used. This greatly reduces the effort needed for a targeted attack.
- **OWASP category**: A04:2021 â€” Insecure Design (information exposure)
- **Severity**: High
- **Fix**: Return a generic `{"detail":"Internal server error"}` with a request ID. Log the full traceback server-side only (to a file or a log collector), never in the HTTP response.

### F6 â€” Unvalidated transfer amount (negative / oversized)
- **Route / component**: `POST /virements`
- **Description**: The `montant` field is not validated. No minimum, no maximum, no type check. A negative amount moves money *from* the destination *to* the source (creating money out of thin air). An oversized amount drains balances.
- **Proof**: `POST /virements` with `{"source":1,"destination":2,"montant":-500}` returns `201`. The balance of account 1 increases by 500, the balance of account 2 decreases by 500. No balance check is performed.
- **Impact**: An attacker can create unlimited money, drain other users' accounts, or corrupt the ledger. The virement is also not atomic (two separate `UPDATE`s with no transaction).
- **OWASP category**: A04:2021 â€” Insecure Design / A01:2021 â€” Broken Access Control
- **Severity**: Critical
- **Fix**: Validate `montant` (positive, â‰¤ 10 000, at most 2 decimals). Check that the source balance is sufficient. Wrap the two `UPDATE`s and two `INSERT`s in a single database transaction (commit/rollback).

### F7 â€” Reflected XSS in the client detail page
- **Route / component**: `GET /clients/{id_client}/fiche`
- **Description**: The HTML page is built with an f-string that inserts `client['nom']`, `client['prenom']`, etc. directly into the markup without escaping. A user-controlled value (e.g. a `nom` containing `<script>...</script>`) is rendered as live HTML/JS.
- **Proof**: `POST /clients` with `{"nom":"<script>alert('XSS')</script>", ...}` succeeds. `GET /clients/{id}/fiche` returns an HTML body that contains the `<script>` tag unescaped.
- **Impact**: When any user (including an admin) views that client's fiche, the script executes in their browser. An attacker can steal session cookies, forge requests, or deface the page.
- **OWASP category**: A03:2021 â€” Injection (XSS)
- **Severity**: High
- **Fix**: Escape every user-supplied value before rendering (`markupsafe.escape()` or `html.escape()`). Better: use a template engine (Jinja2) which auto-escapes.

---

## Summary

| # | Finding | OWASP | Severity |
|---|---------|-------|----------|
| F1 | SQL injection in client search | A03 | Critical |
| F2 | Plaintext password in login response | A02 | Critical |
| F3 | Open self-registration, attacker-chosen role | A01 | Critical |
| F4 | Unauthenticated client deletion | A01 | Critical |
| F5 | Stack trace leaked in error responses | A04 | High |
| F6 | Unvalidated transfer amount | A04 / A01 | Critical |
| F7 | Reflected XSS in client detail page | A03 | High |

**Critical**: 5 â€” **High**: 2

All seven findings are addressed in the pull request. See the Postman collection for the before/after test cases.

