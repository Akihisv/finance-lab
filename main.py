import html as _html
import re
import traceback

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

import auth
import config
import depot

app = FastAPI(title="Finance Lab API", debug=config.DEBUG)

app.add_middleware(
    CORSMiddleware,
    # F5: explicit origins list (not '*'), credentials disabled.
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)


# ---------- Validation (F6) ----------
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
LOGIN_RE = re.compile(r"^[A-Za-z0-9._-]{3,50}$")
PHONE_RE = re.compile(r"^[0-9+\s]{0,20}$")
ROLES = {"lecteur", "gestionnaire", "admin"}


def _valider_login(login):
    if not isinstance(login, str) or not LOGIN_RE.match(login):
        raise HTTPException(status_code=422, detail="Login invalide (3-50 caracteres, lettres/chiffres/._- )")


def _valider_mot_de_passe(mdp):
    if not isinstance(mdp, str) or not (8 <= len(mdp) <= 100):
        raise HTTPException(status_code=422, detail="Mot de passe invalide (8-100 caracteres)")


def _valider_email(email):
    if not isinstance(email, str) or not EMAIL_RE.match(email) or len(email) > 120:
        raise HTTPException(status_code=422, detail="Email invalide")


def _valider_telephone(tel):
    if not isinstance(tel, str) or not PHONE_RE.match(tel):
        raise HTTPException(status_code=422, detail="Telephone invalide (chiffres, espaces, +, 20 car. max)")


def _valider_nom_champ(valeur, nom, obligatoire=True):
    if obligatoire and (not isinstance(valeur, str) or not (1 <= len(valeur) <= 80)):
        raise HTTPException(status_code=422, detail=f"{nom} invalide (1-80 caracteres)")
    if not obligatoire and valeur is None:
        return
    if not isinstance(valeur, str) or not (1 <= len(valeur) <= 80):
        raise HTTPException(status_code=422, detail=f"{nom} invalide (1-80 caracteres)")


def _valider_role(role):
    if role not in ROLES:
        raise HTTPException(status_code=422, detail="Role invalide (lecteur, gestionnaire ou admin)")


def _valider_id(valeur, nom="id"):
    if isinstance(valeur, bool):
        raise HTTPException(status_code=422, detail=f"{nom} invalide")
    if not isinstance(valeur, int) or valeur < 1:
        raise HTTPException(status_code=422, detail=f"{nom} doit etre un entier positif")


def _valider_montant(montant):
    if isinstance(montant, bool) or not isinstance(montant, (int, float)):
        raise HTTPException(status_code=422, detail="Montant invalide")
    if montant <= 0:
        raise HTTPException(status_code=422, detail="Le montant doit etre strictement positif")
    if montant > 10000:
        raise HTTPException(status_code=422, detail="Le montant depasse la borne de 10 000")
    if round(montant, 2) != montant:
        raise HTTPException(status_code=422, detail="Le montant a au plus 2 decimales")


# ---------- IBAN masking (criterion 14) ----------
def _masquer_iban(iban: str, role: str) -> str:
    """Return the IBAN masked for lecteur (FR76 **** **** 101), full for others."""
    if role == "lecteur" and iban and len(iban) > 8:
        return f"{iban[:4]}{'*' * (len(iban) - 8)}{iban[-4:]}"
    return iban


# ---------- Global error handler (F5) ----------
@app.exception_handler(Exception)
async def erreur_globale(request: Request, exc: Exception):
    print(f"[ERROR] {request.method} {request.url.path} -> {type(exc).__name__}: {exc}")
    print(traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"message": "Une erreur interne est survenue. Reference: voir les journaux."},
    )


# ---------- Authentification (F2, F3) ----------
@app.post("/login")
def login(donnees: dict = Body(...)):
    _valider_login(donnees.get("login"))
    mdp = donnees.get("mot_de_passe")
    if not isinstance(mdp, str):
        raise HTTPException(status_code=422, detail="Mot de passe invalide")
    utilisateur = depot.trouver_utilisateur(donnees["login"], role="admin")
    if not utilisateur:
        return JSONResponse(status_code=401, content={"message": "Identifiants incorrects"})
    if not auth.verify_password(mdp, utilisateur["mot_de_passe"]):
        return JSONResponse(status_code=401, content={"message": "Identifiants incorrects"})
    token = auth.create_token(utilisateur["id"], utilisateur["login"], utilisateur["role"])
    return {
        "message": f"Bienvenue {utilisateur['login']}",
        "utilisateur": {"id": utilisateur["id"], "login": utilisateur["login"], "role": utilisateur["role"]},
        "token": token,
    }


@app.post("/inscription", status_code=201, dependencies=[Depends(auth.require_role("admin"))])
def inscription(donnees: dict = Body(...)):
    _valider_login(donnees.get("login"))
    _valider_mot_de_passe(donnees.get("mot_de_passe"))
    role = donnees.get("role", "lecteur")
    _valider_role(role)
    hashed = auth.hash_password(donnees["mot_de_passe"])
    id_user = depot.creer_utilisateur(donnees["login"], hashed, role, role="admin")
    return {"id": id_user}


@app.get("/utilisateurs", dependencies=[Depends(auth.require_role("admin"))])
def utilisateurs():
    # F2: lister_utilisateurs does not return the password hash.
    return depot.lister_utilisateurs(role="admin")


# ---------- Clients ----------
@app.get("/clients", dependencies=[Depends(auth.require_role("lecteur"))])
def clients(nom: str = None, _role: dict = Depends(auth.get_current_user)):
    role = _role.get("role", "lecteur")
    return depot.lister_clients(nom, role=role)


@app.get("/clients/{id_client}", dependencies=[Depends(auth.require_role("lecteur"))])
def un_client(id_client: int, _role: dict = Depends(auth.get_current_user)):
    _valider_id(id_client, "id_client")
    role = _role.get("role", "lecteur")
    client = depot.trouver_client(id_client, role=role)
    if not client:
        return JSONResponse(status_code=404, content={"message": "Client introuvable"})
    return client


@app.get("/clients/{id_client}/fiche", response_class=HTMLResponse,
         dependencies=[Depends(auth.require_role("lecteur"))])
def fiche_client(id_client: int, _role: dict = Depends(auth.get_current_user)):
    _valider_id(id_client, "id_client")
    role = _role.get("role", "lecteur")
    client = depot.trouver_client(id_client, role=role)
    if not client:
        return HTMLResponse("<h1>Client introuvable</h1>", status_code=404)
    # F7: escape every user-supplied value before rendering.
    return f"""
    <html><body>
      <h1>Fiche client</h1>
      <p>Nom : {_html.escape(client['nom'])}</p>
      <p>Prenom : {_html.escape(client['prenom'])}</p>
      <p>Email : {_html.escape(client['email'])}</p>
      <p>Telephone : {_html.escape(client['telephone'] or '')}</p>
    </body></html>
    """


@app.post("/clients", status_code=201, dependencies=[Depends(auth.require_role("gestionnaire"))])
def creer_client(donnees: dict = Body(...)):
    _valider_nom_champ(donnees.get("nom"), "Nom")
    _valider_nom_champ(donnees.get("prenom"), "Prenom")
    _valider_email(donnees.get("email"))
    telephone = donnees.get("telephone", "")
    _valider_telephone(telephone)
    id_client = depot.creer_client(donnees["nom"], donnees["prenom"], donnees["email"], telephone, role="gestionnaire")
    return {"id": id_client}


@app.put("/clients/{id_client}", dependencies=[Depends(auth.require_role("gestionnaire"))])
def modifier_client(id_client: int, donnees: dict = Body(...)):
    _valider_id(id_client, "id_client")
    _valider_nom_champ(donnees.get("nom"), "Nom")
    _valider_nom_champ(donnees.get("prenom"), "Prenom")
    _valider_email(donnees.get("email"))
    telephone = donnees.get("telephone", "")
    _valider_telephone(telephone)
    depot.modifier_client(id_client, donnees["nom"], donnees["prenom"], donnees["email"], telephone, role="gestionnaire")
    return {"message": "Client modifie"}


@app.delete("/clients/{id_client}", status_code=204, dependencies=[Depends(auth.require_role("admin"))])
def supprimer_client(id_client: int):
    _valider_id(id_client, "id_client")
    try:
        depot.supprimer_client(id_client, role="admin")
    except depot.ClientIntrouvableError:
        raise HTTPException(status_code=404, detail="Client introuvable")
    except depot.ClientAvecComptesError:
        raise HTTPException(status_code=409, detail="Impossible de supprimer un client ayant des comptes associes")


# ---------- Comptes et transactions ----------
@app.get("/comptes", dependencies=[Depends(auth.require_role("lecteur"))])
def comptes(_role: dict = Depends(auth.get_current_user)):
    role = _role.get("role", "lecteur")
    comptes_list = depot.lister_comptes(role=role)
    # Criterion 14: mask IBAN for lecteur.
    for c in comptes_list:
        c["iban"] = _masquer_iban(c["iban"], role)
    return comptes_list


@app.get("/comptes/{id_compte}", dependencies=[Depends(auth.require_role("lecteur"))])
def un_compte(id_compte: int, _role: dict = Depends(auth.get_current_user)):
    _valider_id(id_compte, "id_compte")
    role = _role.get("role", "lecteur")
    compte = depot.trouver_compte(id_compte, role=role)
    if not compte:
        return JSONResponse(status_code=404, content={"message": "Compte introuvable"})
    compte["iban"] = _masquer_iban(compte["iban"], role)
    return compte


@app.get("/transactions", dependencies=[Depends(auth.require_role("lecteur"))])
def transactions(compte_id: int = None, _role: dict = Depends(auth.get_current_user)):
    if compte_id is not None:
        _valider_id(compte_id, "compte_id")
    role = _role.get("role", "lecteur")
    return depot.lister_transactions(compte_id, role=role)


@app.post("/virements", status_code=201, dependencies=[Depends(auth.require_role("gestionnaire"))])
def faire_virement(donnees: dict = Body(...)):
    _valider_id(donnees.get("source"), "source")
    _valider_id(donnees.get("destination"), "destination")
    _valider_montant(donnees.get("montant"))
    if donnees["source"] == donnees["destination"]:
        raise HTTPException(status_code=422, detail="Source et destination doivent etre differentes")
    try:
        depot.virement(donnees["source"], donnees["destination"], donnees["montant"], role="gestionnaire")
    except depot.CompteIntrouvableError:
        raise HTTPException(status_code=404, detail="Compte source ou destination introuvable")
    except depot.SoldeInsuffisantError:
        raise HTTPException(status_code=409, detail="Solde insuffisant pour ce virement")
    return {"message": "Virement effectue"}

