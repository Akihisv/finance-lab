import pymysql

import config


def get_connection(role: str = "admin"):
    """Return a PyMySQL connection using the least-privilege account for
    the given role.

    Role mapping (see create_db_accounts.sql):
      lecteur     -> finance_lecteur      (SELECT only)
      gestionnaire-> finance_gestionnaire (SELECT, INSERT, UPDATE)
      admin       -> finance_admin        (all DML)
    """
    if role == "lecteur":
        user, pwd = config.DB_USER_LECTEUR, config.DB_PASSWORD_LECTEUR
    elif role == "gestionnaire":
        user, pwd = config.DB_USER_GESTIONNAIRE, config.DB_PASSWORD_GESTIONNAIRE
    else:
        user, pwd = config.DB_USER_ADMIN, config.DB_PASSWORD_ADMIN

    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=user,
        password=pwd,
        database=config.DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
    )


def lire(sql, params=None, role: str = "admin"):
    conn = get_connection(role)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def ecrire(sql, params=None, role: str = "admin"):
    conn = get_connection(role)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            conn.commit()
            return cur.lastrowid
    finally:
        conn.close()

