"""Migrate the existing users to bcrypt-hashed passwords.

Run ONCE, after installing bcrypt (pip install -r requirements.txt):
    python migrate_passwords.py

This script reads the current `utilisateurs` table (which may contain
cleartext passwords from the original seed.sql) and rewrites each row
with a bcrypt hash of the password. After running it, the application
is ready for the C.2 authentication layer.
"""
import os
import sys

import bcrypt

HERE = os.path.dirname(os.path.abspath(__file__))
# Reuse the same DB config as init_db.py
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "root",
}

# Import the wheel-extracted pymysql (same trick as setup_db.py)
extract_dir = os.path.join(os.path.dirname(HERE), "..", "mariadb", "_pymysql_extracted")
extract_dir = os.path.normpath(extract_dir)
if os.path.isdir(extract_dir):
    sys.path.insert(0, extract_dir)
import pymysql


def main():
    conn = pymysql.connect(**DB_CONFIG, ssl_disabled=True, autocommit=True)
    with conn.cursor() as cur:
        cur.execute("SELECT id, login, mot_de_passe FROM finance_lab.utilisateurs")
        rows = cur.fetchall()
    if not rows:
        print("No users to migrate.")
        conn.close()
        return

    for row in rows:
        uid, login, mdp = row[0], row[1], row[2]
        # If it's already a bcrypt hash (starts with $2b$), skip
        if isinstance(mdp, str) and mdp.startswith(b"$2b".decode()):
            print(f"  {login}: already hashed, skipped")
            continue
        hashed = bcrypt.hashpw(mdp.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE finance_lab.utilisateurs SET mot_de_passe = %s WHERE id = %s",
                (hashed, uid),
            )
        print(f"  {login}: password migrated to bcrypt hash")

    conn.close()
    print("\nMigration complete. All passwords are now bcrypt hashes.")
    print("You can now log in with the original passwords (admin123, marie2024, azerty).")


if __name__ == "__main__":
    main()

