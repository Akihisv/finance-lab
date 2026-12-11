"""Initialise la base de données MariaDB pour Finance Lab.

Ce script :
1. Se connecte à MariaDB (root/root sur 127.0.0.1:3306).
2. Crée la base `finance_lab` (en la supprimant d'abord pour repartir à neuf).
3. Exécute `schema.sql` (les tables).
4. Exécute `seed.sql` (les données d'exemple).
5. Vérifie que chaque table a le bon nombre de lignes.

Usage (dans le venv activé) :
    python init_db.py
"""
import os
import re
import sys

import pymysql

# ---- Identifiants MariaDB locaux (portable) -------------------------------
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "root",
}

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(HERE, "schema.sql")
SEED = os.path.join(HERE, "seed.sql")


def split_statements(sql_text: str):
    """Découpe un script SQL en instructions séparées par ';'.

    Respecte les guillemets simples/doubles/backticks et les commentaires
    de ligne (--) et de bloc (/* ... */).
    """
    text = re.sub(r"--[^\n]*", "", sql_text)
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)

    stmts = []
    buf = []
    in_single = in_double = in_backtick = False
    for ch in text:
        if in_single:
            if ch == "'":
                in_single = False
            buf.append(ch)
            continue
        if in_double:
            if ch == '"':
                in_double = False
            buf.append(ch)
            continue
        if in_backtick:
            if ch == "`":
                in_backtick = False
            buf.append(ch)
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
        elif ch == '"':
            in_double = True
            buf.append(ch)
        elif ch == "`":
            in_backtick = True
            buf.append(ch)
        elif ch == ";":
            s = "".join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def run_sql_file(conn, path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    stmts = split_statements(text)
    with conn.cursor() as cur:
        for s in stmts:
            cur.execute(s)
    conn.commit()
    print(f"  -> {os.path.basename(path)} : {len(stmts)} instructions exécutées.")


def main():
    print(f"Connexion à MariaDB ({DB_CONFIG['user']}@{DB_CONFIG['host']}:{DB_CONFIG['port']})...")
    conn = pymysql.connect(**DB_CONFIG, ssl_disabled=True, autocommit=True)
    print("  OK.")

    with conn.cursor() as cur:
        cur.execute("DROP DATABASE IF EXISTS finance_lab")
        cur.execute("CREATE DATABASE finance_lab CHARACTER SET utf8mb4")
    print("  Base `finance_lab` recréée.")

    conn.select_db("finance_lab")
    run_sql_file(conn, SCHEMA)
    run_sql_file(conn, SEED)

    expected = {"utilisateurs": 3, "clients": 5, "comptes": 6, "transactions": 11}
    with conn.cursor() as cur:
        all_ok = True
        for table, n in expected.items():
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            actual = cur.fetchone()[0]
            status = "OK" if actual == n else f"ERREUR (attendu {n})"
            print(f"  {table:<15} : {actual:>3} lignes  [{status}]")
            if actual != n:
                all_ok = False
    conn.close()

    if all_ok:
        print("\nInitialisation réussie.")
        print("Tu peux maintenant lancer l'API :  uvicorn main:app --reload")
    else:
        print("\nInitialisation incomplète - vérifie ci-dessus.")
        sys.exit(1)


if __name__ == "__main__":
    main()
