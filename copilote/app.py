"""Service Nota Bene : lit le dossier, reçoit les ajouts du conseiller, génère le brouillon et gère l'approbation."""
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

import boss_adaptateur as boss
from llm import appeler_llm, releve_fictif
from noyau import (ampleur_correction, construire_messages, construire_messages_releve, note_en_texte, prefiltrer,
                   sources_detaillees, valider, valider_releve)

DATA = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))
TRANSCRIPTION_URL = os.getenv("TRANSCRIPTION_URL", "http://localhost:8002")
for sous in ("brouillons", "corrections", "appels", "courriels", "releves"):
    (DATA / sous).mkdir(parents=True, exist_ok=True)
JOURNAL = DATA / "journal_audit.jsonl"

app = FastAPI(title="Nota Bene")


def journaliser(evenement: str, **details):
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"horodatage": datetime.now().isoformat(timespec="seconds"), "evenement": evenement, **details}, ensure_ascii=False) + "\n")


AJOUTS = {"appels": "transcriptions", "courriels": "courriels"}
SIMULATION = Path(os.getenv("SIMULATION_DIR", Path(__file__).parent / "simulation"))
BOITE = SIMULATION / "boite_courriel.json"


def dossier_complet(dossier_id: str) -> dict:
    """Dossier lu dans BOSS + informations ajoutées dans Nota Bene.

    BOSS ne capte ni les appels ni les courriels : les appels transcrits (provenance « nota_bene ») et les
    courriels joints depuis la boîte courriel (provenance « boite_courriel ») sont conservés par Nota Bene
    et fusionnés au dossier. Les notes restent dans BOSS, seule source pour les notes.
    """
    dossier = boss.lire_dossier(dossier_id)
    appels_simules = SIMULATION / "appels" / f"{dossier_id}.json"  # appels déjà transcrits (données synthétiques)
    if appels_simules.exists():
        dossier.setdefault("transcriptions", []).extend(json.loads(appels_simules.read_text(encoding="utf-8")))
    for sous, cle in AJOUTS.items():
        for f in sorted((DATA / sous / dossier_id).glob("*.json"), key=lambda p: p.stat().st_mtime):
            dossier.setdefault(cle, []).append(json.loads(f.read_text(encoding="utf-8")))
    return dossier


def enregistrer_ajout(sous: str, dossier_id: str, element: dict):
    dossier_ajouts = DATA / sous / dossier_id
    dossier_ajouts.mkdir(parents=True, exist_ok=True)
    (dossier_ajouts / f"{element['id']}.json").write_text(json.dumps(element, ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/sante")
def sante():
    return {"statut": "ok", "mode_llm": os.getenv("LLM_MODE", "openai"), "modele": os.getenv("OPENAI_MODEL")}


def etat_dossiers() -> dict:
    """État de chaque dossier dans Nota Bene : dernière activité et avancement (analysé, approuvé…)."""
    etats = {}

    def noter(dossier_id, moment, statut=None, rang=0):
        e = etats.setdefault(dossier_id, {"activite": 0, "statut_nb": "À analyser", "rang": 0})
        e["activite"] = max(e["activite"], moment)
        if statut and rang >= e["rang"]:
            e["statut_nb"], e["rang"] = statut, rang

    for f in (DATA / "brouillons").glob("*.json"):
        noter(json.loads(f.read_text(encoding="utf-8"))["dossier_id"], f.stat().st_mtime, "Analysé", 1)
    for f in (DATA / "corrections").glob("*.json"):
        c = json.loads(f.read_text(encoding="utf-8"))
        noter(c["dossier_id"], f.stat().st_mtime, "Note approuvée" if c["approuve"] else "Brouillon rejeté", 2)
    for sous in ("courriels", "appels"):
        for dossier_ajouts in (DATA / sous).glob("*"):
            for f in dossier_ajouts.glob("*.json"):
                noter(dossier_ajouts.name, f.stat().st_mtime)
    return etats


@app.get("/dossiers")
def dossiers():
    """Dossiers BOSS enrichis de leur état dans Nota Bene, du plus récemment modifié au plus ancien."""
    etats = etat_dossiers()
    liste = []
    for d in boss.lister_dossiers():
        e = etats.get(d["id"], {})
        modifie = d.get("modifie", "")
        if e.get("activite"):
            modifie = max(modifie, datetime.fromtimestamp(e["activite"]).isoformat(timespec="minutes"))
        liste.append({**d, "modifie": modifie, "statut_nb": e.get("statut_nb", "À analyser")})
    return sorted(liste, key=lambda d: d["modifie"], reverse=True)


@app.get("/dossiers/{dossier_id}")
def dossier(dossier_id: str):
    return dossier_complet(dossier_id)


@app.get("/dossiers/{dossier_id}/sources")
def sources(dossier_id: str):
    """Chaque cote citable avec son texte, son type et sa provenance (BOSS ou Nota Bene)."""
    return sources_detaillees(dossier_complet(dossier_id))


def lire_boite() -> list:
    return json.loads(BOITE.read_text(encoding="utf-8"))["courriels"]


@app.get("/dossiers/{dossier_id}/courriels/releve")
def dernier_releve(dossier_id: str):
    """Dernier relevé de la boîte courriel pour ce dossier (évite de relancer le modèle à chaque affichage)."""
    chemin = DATA / "releves" / f"{dossier_id}.json"
    if not chemin.exists():
        return None
    releve = json.loads(chemin.read_text(encoding="utf-8"))
    joints = {c.get("boite_id"): c["id"] for c in dossier_complet(dossier_id).get("courriels", [])}
    for c in releve["courriels"]:
        c["cote"] = joints.get(c["id"])
    return releve


@app.post("/dossiers/{dossier_id}/courriels/releve")
def relever_courriels(dossier_id: str):
    """Parcourt la boîte courriel du conseiller et retient les courriels qui concernent ce dossier."""
    dossier = dossier_complet(dossier_id)
    boite = lire_boite()
    candidats = prefiltrer(boite, dossier)  # 1. recherche large (nom, courriel, adresse, employeur)
    debut = time.perf_counter()
    brut = {"courriels": []}
    if candidats:  # 2. tri par le sens, par le modèle de langue
        try:
            brut = appeler_llm(construire_messages_releve(dossier, candidats), dossier, fictif=lambda d: releve_fictif(candidats, d))
        except Exception as e:
            raise HTTPException(502, f"Le relevé des courriels n'a pas abouti : {e}")
    releve = {"date": datetime.now().isoformat(timespec="minutes"), "parcourus": len(boite), "candidats": len(candidats),
              "duree_s": round(time.perf_counter() - debut, 1), "jetons": brut.get("_jetons"),
              "courriels": valider_releve(brut, dossier, candidats)}
    (DATA / "releves" / f"{dossier_id}.json").write_text(json.dumps(releve, ensure_ascii=False, indent=2), encoding="utf-8")
    journaliser("courriels_releves", dossier_id=dossier_id, parcourus=len(boite), retenus=[c["id"] for c in releve["courriels"]])
    return dernier_releve(dossier_id)


class Jonction(BaseModel):
    boite_id: str


@app.post("/dossiers/{dossier_id}/courriels/joindre", status_code=201)
def joindre_courriel(dossier_id: str, jonction: Jonction):
    """Joint un courriel de la boîte au dossier ; il devient une source avec sa cote (C1, C2…)."""
    dossier = dossier_complet(dossier_id)
    for c in dossier.get("courriels", []):
        if c.get("boite_id") == jonction.boite_id:
            return c  # déjà joint
    courriel = next((c for c in lire_boite() if c["id"] == jonction.boite_id), None)
    if not courriel:
        raise HTTPException(404, "Courriel introuvable dans la boîte.")
    element = {"id": f"C{len(dossier.get('courriels', [])) + 1}", "boite_id": courriel["id"], "provenance": "boite_courriel",
               "date": courriel["date"], "de": courriel["de"], "objet": courriel["objet"], "corps": courriel["corps"]}
    enregistrer_ajout("courriels", dossier_id, element)
    journaliser("courriel_joint", dossier_id=dossier_id, cote=element["id"], boite_id=courriel["id"])
    return element


@app.post("/dossiers/{dossier_id}/appels")
async def ajouter_appel(dossier_id: str, request: Request, consentement: bool = False, date: str = ""):
    """Reçoit l'audio d'un appel, le fait transcrire localement et l'ajoute au dossier."""
    if not consentement:  # RF-13 : aucune transcription sans consentement consigné
        raise HTTPException(400, "Le consentement du client à l'enregistrement doit être confirmé avant la transcription.")
    audio = await request.body()
    dossier = dossier_complet(dossier_id)
    req = urllib.request.Request(f"{TRANSCRIPTION_URL}/transcrire?langue=fr", data=audio, method="POST",
                                 headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=900) as rep:
            resultat = json.loads(rep.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise HTTPException(502, f"Le service de transcription ne répond pas : {e}")
    numero = len(dossier.get("transcriptions", [])) + 1
    transcription = {
        "id": f"T{numero}",
        "date": date or datetime.now().date().isoformat(),
        "type": "appel_client",
        "origine": f"audio transcrit localement (Whisper {resultat['modele']})",
        "provenance": "nota_bene",
        "consentement_enregistrement": True,
        "tours": [{"id": f"T{numero}-{i:02d}", "debut": s["debut"], "texte": s["texte"]}
                  for i, s in enumerate(resultat["segments"], start=1)],
    }
    enregistrer_ajout("appels", dossier_id, transcription)
    journaliser("appel_transcrit", dossier_id=dossier_id, transcription=transcription["id"],
                duree_audio_s=resultat["duree_audio_s"], duree_traitement_s=resultat["duree_traitement_s"])
    return {**transcription, "duree_audio_s": resultat["duree_audio_s"], "duree_traitement_s": resultat["duree_traitement_s"]}


@app.post("/dossiers/{dossier_id}/brouillon")
def generer_brouillon(dossier_id: str):
    dossier = dossier_complet(dossier_id)
    debut = time.perf_counter()
    try:
        brut = appeler_llm(construire_messages(dossier), dossier)
    except Exception as e:  # erreur de clé, de modèle ou de format
        raise HTTPException(502, f"L'analyse n'a pas abouti : {e}")
    resultat = valider(brut, dossier)
    resultat.update({
        "brouillon_id": uuid.uuid4().hex[:8],
        "dossier_id": dossier_id,
        "duree_s": round(time.perf_counter() - debut, 1),
        "mode_llm": os.getenv("LLM_MODE", "openai"),
        "modele": os.getenv("OPENAI_MODEL"),
        "note_texte": note_en_texte(resultat),
    })
    (DATA / "brouillons" / f"{resultat['brouillon_id']}.json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")
    journaliser("brouillon_genere", dossier_id=dossier_id, brouillon_id=resultat["brouillon_id"], controles=resultat["controles"])
    return resultat


class Decision(BaseModel):
    conseiller: str
    approuver: bool
    note_texte: str
    resume_texte: str
    commentaire: str = ""


@app.post("/brouillons/{brouillon_id}/decision")
def decider(brouillon_id: str, decision: Decision):
    chemin = DATA / "brouillons" / f"{brouillon_id}.json"
    if not chemin.exists():
        raise HTTPException(404, "Brouillon introuvable")
    brouillon = json.loads(chemin.read_text(encoding="utf-8"))
    correction = {
        "brouillon_id": brouillon_id,
        "dossier_id": brouillon["dossier_id"],
        "approuve": decision.approuver,
        "ampleur_correction_note": ampleur_correction(brouillon["note_texte"], decision.note_texte),
        "ampleur_correction_resume": ampleur_correction(brouillon["resume"]["texte"], decision.resume_texte),
        "note_brouillon": brouillon["note_texte"],
        "note_finale": decision.note_texte,
        "commentaire": decision.commentaire,
    }
    (DATA / "corrections" / f"{brouillon_id}.json").write_text(json.dumps(correction, ensure_ascii=False, indent=2), encoding="utf-8")
    ecriture = None
    if decision.approuver:  # seule une note approuvée est écrite dans BOSS
        ecriture = boss.ecrire_note(brouillon["dossier_id"], decision.conseiller, decision.note_texte, decision.resume_texte)
    journaliser("decision", dossier_id=brouillon["dossier_id"], brouillon_id=brouillon_id, conseiller=decision.conseiller,
                approuve=decision.approuver, ampleur_correction_note=correction["ampleur_correction_note"])
    return {"approuve": decision.approuver, "ecriture_boss": ecriture, "ampleur_correction_note": correction["ampleur_correction_note"]}
