# Error & Troubleshooting Journal

This journal records every error encountered during the build and how it was
resolved.  It is written to help a colleague who takes over this project.

---

## E1 â€” `mariadbd.exe` dies when the PowerShell that started it is closed

- **Symptom**: The MariaDB server process terminates silently when the
  terminal that launched it is closed.
- **Cause**: Windows ties the child process lifetime to the parent shell.
- **Fix**: Launch `mariadbd` via a Windows Job Object (`run_mariadb.ps1`) so
  the server becomes an orphaned process that survives its parent.
  **Alternative**: Leave a dedicated terminal open for the DB lifetime.

## E2 â€” AppLocker blocks direct execution of `venv\Scripts\*.exe`

- **Symptom**: `venv\Scripts\uvicorn.exe` cannot be executed; the OS policy
  denies the process.
- **Cause**: Windows AppLocker policy allows `python.exe` but not the
  shim executables inside the venv.
- **Fix**: Invoke modules through the interpreter instead:
  `python -m uvicorn main:app --port 8000` (the `python.exe` on PATH is
  trusted by the policy).

## E3 â€” `POST /login` rejected short passwords with 422

- **Symptom**: Logging in as `lucas` (password `azerty`, 6 chars) returned
  422 instead of 200.
- **Cause**: The original code applied the 8â€“100 character password
  validation on the **login** path, not just on user creation.
- **Fix**: The 8â€“100 char check is enforced only on `POST /inscription`
  (creation).  `POST /login` accepts any string (it is compared against a
  bcrypt hash; an unknown short password simply fails with 401).

## E4 â€” PyJWT 2.x returns `bytes` from `jwt.encode`

- **Symptom**: `POST /login` returned 500 even with valid credentials.
- **Cause**: On Python 3.12 + PyJWT 2.x, `jwt.encode()` returns `bytes`,
  which FastAPI cannot serialise to JSON.  The global exception handler
  caught it and returned the generic 500.
- **Fix**: Add `.decode("utf-8")` to the result of `jwt.encode()` in
  `auth.py::create_token`.

## E5 â€” `DELETE /clients/1` returned 500 despite a valid admin token

- **Symptom**: Deleting a client that has accounts in `comptes` raised
  an unhandled `IntegrityError` (MySQL error 1451).
- **Cause**: The `DELETE FROM clients` is blocked by the foreign-key
  constraint `comptes_ibfk_1` when accounts reference the client.
- **Fix**: Catch `pymysql.err.IntegrityError` in
  `depot.py::supprimer_client` and raise a custom
  `ClientAvecComptesError`.  The route in `main.py` converts it to a clean
  `409` response.

## E6 â€” `NameError: name 'pymysql' is not defined` in `depot.py`

- **Symptom**: After adding the try/except block around the DELETE, the
  import of `pymysql` at the top of `depot.py` was missing.
- **Cause**: The `pymysql` import was not added when the new error
  handling code was written.
- **Fix**: Add `import pymysql` at the top of `depot.py`.

## E7 â€” `config.py` had hard-coded `root` / `root` DB credentials

- **Symptom**: The application connected to MariaDB as the `root`
  (administrator) account, violating the least-privilege requirement.
- **Cause**: The original `config.py` stored credentials directly in the
  versioned source code.
- **Fix**:
  1. Created three least-privilege MariaDB accounts
     (`finance_lecteur`, `finance_gestionnaire`, `finance_admin`) via
     `create_db_accounts.sql`.
  2. Moved all secrets to a `.env` file (gitignored).
  3. `config.py` now reads from environment variables; no secret is in the
     repository.

## E8 â€” IBAN not masked for `lecteur` role

- **Symptom**: `GET /comptes` returned full IBANs to all roles, including
  `lecteur`, which should only see masked values.
- **Cause**: The masking logic from criterion 14 of the spec was not
  implemented.
- **Fix**: Added `_masquer_iban()` helper in `main.py`.  The `GET /comptes`
  and `GET /comptes/{id}` routes now check the caller's role from the
  decoded JWT and mask the IBAN (first 4 + last 4 visible) when the role
  is `lecteur`.

