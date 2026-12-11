"""Application configuration.

All secrets are read from environment variables.  A `.env` file in the
same directory (gitignored) may be loaded for local development; in
production the variables are set by the deployment platform.

No secret value is ever stored in the versioned code.
"""
import os

# ---- Load .env file if present (local dev helper, NOT committed) ----------
_env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(_env_file):
    with open(_env_file) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())


def _env(name: str, default: str = "") -> str:
    """Read an environment variable; fall back to default if not set."""
    return os.environ.get(name, default)


# ---- Database -------------------------------------------------------------
DB_HOST    = _env("DB_HOST", "127.0.0.1")
DB_PORT    = int(_env("DB_PORT", "3306"))
DB_NAME    = _env("DB_NAME", "finance_lab")

# Three least-privilege accounts (see create_db_accounts.sql).
# The app connects with the account that matches the caller's role:
#   lecteur      -> finance_lecteur
#   gestionnaire -> finance_gestionnaire
#   admin        -> finance_admin
DB_USER_LECTEUR            = _env("DB_USER_LECTEUR",            "finance_lecteur")
DB_PASSWORD_LECTEUR        = _env("DB_PASSWORD_LECTEUR",        "lecteur_pwd_change_me")

DB_USER_GESTIONNAIRE      = _env("DB_USER_GESTIONNAIRE",      "finance_gestionnaire")
DB_PASSWORD_GESTIONNAIRE  = _env("DB_PASSWORD_GESTIONNAIRE",  "gestionnaire_pwd_change_me")

DB_USER_ADMIN             = _env("DB_USER_ADMIN",             "finance_admin")
DB_PASSWORD_ADMIN         = _env("DB_PASSWORD_ADMIN",         "admin_pwd_change_me")

# Legacy single-account fallback (used only if the per-role vars are empty).
DB_USER     = _env("DB_USER", DB_USER_ADMIN)
DB_PASSWORD = _env("DB_PASSWORD", DB_PASSWORD_ADMIN)

# ---- Application ----------------------------------------------------------
DEBUG = False  # Must stay False in production (criterion 8)

