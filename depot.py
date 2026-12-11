import pymysql
from db import lire, ecrire, get_connection


class ClientIntrouvableError(Exception):
    pass


class ClientAvecComptesError(Exception):
    pass


class SoldeInsuffisantError(Exception):
    pass


class CompteIntrouvableError(Exception):
    pass


# ---------- Utilisateurs ----------
def trouver_utilisateur(login, role="admin"):
    """Look up a user by login.  Uses the caller's role for least-privilege."""
    sql = "SELECT id, login, mot_de_passe, role FROM utilisateurs WHERE login = %s"
    lignes = lire(sql, (login,), role)
    return lignes[0] if lignes else None


def creer_utilisateur(login, mot_de_passe, role_db, role="admin"):
    sql = "INSERT INTO utilisateurs (login, mot_de_passe, role) VALUES (%s, %s, %s)"
    return ecrire(sql, (login, mot_de_passe, role_db), role)


def lister_utilisateurs(role="admin"):
    """F2: never return the password hash."""
    return lire("SELECT id, login, role FROM utilisateurs", None, role)


# ---------- Clients ----------
def lister_clients(nom=None, role="lecteur"):
    if nom:
        # F1: parameterised LIKE — the % wildcards live in the parameter,
        # never in the SQL text.
        return lire(
            "SELECT id, nom, prenom, email, telephone FROM clients WHERE nom LIKE %s",
            (f"%{nom}%",),
            role,
        )
    return lire("SELECT id, nom, prenom, email, telephone FROM clients", None, role)


def trouver_client(id_client, role="lecteur"):
    lignes = lire(
        "SELECT id, nom, prenom, email, telephone FROM clients WHERE id = %s",
        (id_client,),
        role,
    )
    return lignes[0] if lignes else None


def creer_client(nom, prenom, email, telephone, role="gestionnaire"):
    sql = "INSERT INTO clients (nom, prenom, email, telephone) VALUES (%s, %s, %s, %s)"
    return ecrire(sql, (nom, prenom, email, telephone), role)


def modifier_client(id_client, nom, prenom, email, telephone, role="gestionnaire"):
    sql = "UPDATE clients SET nom=%s, prenom=%s, email=%s, telephone=%s WHERE id = %s"
    ecrire(sql, (nom, prenom, email, telephone, id_client), role)


def supprimer_client(id_client, role="admin"):
    # 1. Verify the client exists (read uses admin because DELETE needs it).
    if trouver_client(id_client, role) is None:
        raise ClientIntrouvableError(f"Client {id_client} introuvable")

    # 2. Attempt the delete; a foreign-key violation (1451) means accounts
    #    still reference this client.
    try:
        ecrire("DELETE FROM clients WHERE id = %s", (id_client,), role)
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1451:
            raise ClientAvecComptesError(
                "Impossible de supprimer un client ayant des comptes associes"
            )
        raise


# ---------- Comptes et transactions ----------
def lister_comptes(role="lecteur"):
    return lire("SELECT id, client_id, iban, solde FROM comptes", None, role)


def trouver_compte(id_compte, role="lecteur"):
    lignes = lire(
        "SELECT id, client_id, iban, solde FROM comptes WHERE id = %s",
        (id_compte,),
        role,
    )
    return lignes[0] if lignes else None


def lister_transactions(compte_id=None, role="lecteur"):
    if compte_id:
        return lire(
            "SELECT * FROM transactions WHERE compte_id = %s ORDER BY date_operation DESC",
            (compte_id,),
            role,
        )
    return lire(
        "SELECT * FROM transactions ORDER BY date_operation DESC", None, role
    )


def virement(source, destination, montant, role="gestionnaire"):
    """Atomic transfer.  Uses the role's DB account (gestionnaire has
    UPDATE on comptes, INSERT on transactions — exactly what is needed).

    Raises:
      CompteIntrouvableError  – source or destination does not exist
      SoldeInsuffisantError   – source balance < montant
    """
    conn = get_connection(role)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, solde FROM comptes WHERE id = %s", (source,))
            src = cur.fetchone()
            cur.execute("SELECT id FROM comptes WHERE id = %s", (destination,))
            dst = cur.fetchone()
            if not src or not dst:
                raise CompteIntrouvableError("Compte source ou destination introuvable")
            if src["solde"] < montant:
                raise SoldeInsuffisantError("Solde insuffisant")
            # Debit + credit in the same transaction
            cur.execute("UPDATE comptes SET solde = solde - %s WHERE id = %s", (montant, source))
            cur.execute("UPDATE comptes SET solde = solde + %s WHERE id = %s", (montant, destination))
            cur.execute(
                "INSERT INTO transactions (compte_id, montant, libelle) VALUES (%s, %s, %s)",
                (source, -montant, "Virement emis"),
            )
            cur.execute(
                "INSERT INTO transactions (compte_id, montant, libelle) VALUES (%s, %s, %s)",
                (destination, montant, "Virement recu"),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

