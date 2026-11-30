"""Cœur du copilote, en Python standard (aucune dépendance externe).

- inventaire des sources du dossier, avec un identifiant citable pour chacune ;
- construction des messages envoyés au LLM ;
- vérification des sources citées (garde-fou contre les informations inventées) ;
- comparaison avec les écarts plantés (évaluation) ;
- mesure de l'écart entre le brouillon et la note approuvée (rétroaction).
"""
import difflib
import json
import re
import unicodedata
from pathlib import Path

CONFIG = Path(__file__).parent / "config"


def charger_config():
    gabarit = json.loads((CONFIG / "gabarit_note.json").read_text(encoding="utf-8"))
    points = json.loads((CONFIG / "points_attention.json").read_text(encoding="utf-8"))
    prompt = (CONFIG / "prompt_systeme.md").read_text(encoding="utf-8")
    return gabarit, points, prompt


# ---------- Sources ----------

def _aplatir(prefixe, valeur, sortie):
    if isinstance(valeur, dict):
        for cle, v in valeur.items():
            _aplatir(f"{prefixe}.{cle}" if prefixe else cle, v, sortie)
    elif isinstance(valeur, list):
        for i, v in enumerate(valeur):
            _aplatir(f"{prefixe}.{i}", v, sortie)
    else:
        sortie[prefixe] = valeur


def inventaire_sources(dossier: dict) -> dict:
    """Retourne {identifiant: texte} pour tout ce que le LLM a le droit de citer."""
    sources = {}
    champs = {}
    _aplatir("", dossier.get("formulaire", {}), champs)
    sources.update({f"F:{k}": v for k, v in champs.items()})
    produit = {}
    _aplatir("", dossier.get("produit_demande", {}), produit)
    sources.update({f"P:{k}": v for k, v in produit.items()})
    for n in dossier.get("notes_anterieures", []):
        sources[n["id"]] = f"Note du {n['date']} : {n['texte']}"
    for d in dossier.get("documents_deposes", []):
        sources[d["id"]] = f"Document déposé ({d['type']}, {d['date']}) : {d['description']}"
    for c in dossier.get("courriels", []):
        sources[c["id"]] = f"Courriel du {c['date']} ({c['de']}, « {c['objet']} ») : {c['corps']}"
    for t in dossier.get("transcriptions", []):
        for tour in t["tours"]:
            moment = f" ({int(tour['debut']) // 60:02d}:{int(tour['debut']) % 60:02d})" if "debut" in tour else ""
            qui = f", {tour['locuteur']}" if tour.get("locuteur") else ""
            sources[tour["id"]] = f"Appel du {t['date']}{moment}{qui} : {tour['texte']}"
    return sources


def _type_cote(cote: str) -> str:
    """F (formulaire), P (produit), C (courriel), T (appel), N (note), D (document)."""
    return "F" if cote.startswith("F:") else "P" if cote.startswith("P:") else cote[:1]


def sources_detaillees(dossier: dict) -> dict:
    """Comme inventaire_sources, avec le type et la provenance de chaque cote.

    Provenance « boss » : l'information vient du dossier BOSS.
    Provenance « nota_bene » : elle a été ajoutée dans Nota Bene (appel transcrit, courriel collé, note du conseiller).
    """
    provenance = {}
    for cle in ("notes_anterieures", "documents_deposes", "courriels"):
        for e in dossier.get(cle, []):
            provenance[e["id"]] = e.get("provenance", "boss")
    for t in dossier.get("transcriptions", []):
        for tour in t["tours"]:
            provenance[tour["id"]] = t.get("provenance", "boss")
    return {cote: {"texte": texte, "type": _type_cote(cote), "provenance": provenance.get(cote, "boss")}
            for cote, texte in inventaire_sources(dossier).items()}


def source_valide(ident: str, sources: dict) -> bool:
    """Valide si l'identifiant existe, ou s'il désigne un groupe existant (ex. « F:emploi », « T1 »)."""
    if ident in sources:
        return True
    return any(cle.startswith(ident + ".") or cle.startswith(ident + "-") for cle in sources)


# ---------- Messages pour le LLM ----------

def construire_messages(dossier: dict) -> list:
    gabarit, points, prompt = charger_config()
    sources = inventaire_sources(dossier)
    lignes = "\n".join(f"[{k}] {v}" for k, v in sources.items())
    liste_points = "\n".join(f"- {p['code']} ({p['libelle']}) : {p['quand']}" for p in points["points"])
    docs = ", ".join(d["type"] for d in dossier.get("documents_deposes", [])) or "aucun"
    utilisateur = (
        f"Dossier {dossier['id']}.\n\n"
        f"SOURCES (cite uniquement ces identifiants) :\n{lignes}\n\n"
        f"Documents déjà déposés : {docs}\n\n"
        f"GABARIT DE LA NOTE (sections, dans l'ordre) : {', '.join(gabarit['sections'])}\n\n"
        f"POINTS D'ATTENTION AUTORISÉS :\n{liste_points}"
    )
    return [{"role": "system", "content": prompt}, {"role": "user", "content": utilisateur}]


# ---------- Relevé de la boîte courriel ----------

STATUTS_FAIT = {"nouveau", "contradiction", "confirme"}


def _sans_accents(texte: str) -> str:
    return unicodedata.normalize("NFD", (texte or "").lower()).encode("ascii", "ignore").decode()


def prefiltrer(boite: list, dossier: dict) -> list:
    """Recherche large avant le tri par le sens : garde les courriels qui mentionnent le client
    (courriel, nom de famille), l'adresse de la propriété ou l'employeur déclaré."""
    f = dossier.get("formulaire", {})
    nom = re.sub(r"\(.*?\)", "", f.get("emprunteur", {}).get("nom", ""))
    termes = {f.get("emprunteur", {}).get("courriel", "")}
    termes |= {mot for mot in nom.split()[1:] if len(mot) > 2}                  # nom(s) de famille
    adresse = re.sub(r"\(.*?\)", "", f.get("propriete", {}).get("adresse", ""))
    termes.add(adresse.split(",")[0] + "," + adresse.split(",")[1] if adresse.count(",") >= 1 else adresse)  # « 123, rue des Érables »
    employeur = re.sub(r"\(.*?\)", "", f.get("emploi", {}).get("employeur", "")).strip()
    if len(employeur) > 4:
        termes.add(employeur)
    termes = {_sans_accents(t).strip() for t in termes if t and t.strip()}
    retenus = []
    for c in boite:
        texte = _sans_accents(" ".join([c.get("de", ""), c.get("a", ""), c.get("objet", ""), c.get("corps", "")]))
        if any(t in texte for t in termes):
            retenus.append(c)
    return retenus


def construire_messages_releve(dossier: dict, boite: list) -> list:
    prompt = (CONFIG / "prompt_releve.md").read_text(encoding="utf-8")
    sources = inventaire_sources(dossier)
    lignes = "\n".join(f"[{k}] {v}" for k, v in sources.items())
    courriels = "\n\n".join(f"[{c['id']}] {c['date']} · de {c['de']} · objet « {c['objet']} »\n{c['corps']}" for c in boite)
    utilisateur = (f"Dossier {dossier['id']}.\n\nSOURCES DU DOSSIER :\n{lignes}\n\n"
                   f"BOÎTE COURRIEL DU CONSEILLER ({len(boite)} courriels) :\n{courriels}")
    return [{"role": "system", "content": prompt}, {"role": "user", "content": utilisateur}]


def valider_releve(brut: dict, dossier: dict, boite: list) -> list:
    """Garde les courriels qui existent dans la boîte ; normalise les faits et vérifie les cotes citées."""
    sources = inventaire_sources(dossier)
    par_id = {c["id"]: c for c in boite}
    retenus, vus = [], set()
    for r in brut.get("courriels", []):
        cid = r.get("id")
        if cid not in par_id or cid in vus:
            continue
        vus.add(cid)
        faits = []
        for f in r.get("faits", []):
            statut = f.get("statut") if f.get("statut") in STATUTS_FAIT else "nouveau"
            cotes = [c for c in f.get("cotes") or [] if source_valide(c, sources)]
            faits.append({"texte": f.get("texte", ""), "statut": statut, "cotes": cotes})
        retenus.append({**par_id[cid], "raison": r.get("raison", ""), "faits": faits})
    return retenus


def comparer_releve(retenus: list, attendus: dict) -> dict:
    """Rappel et précision du tri des courriels par rapport aux courriels pertinents connus."""
    obtenus = {r["id"] for r in retenus}
    attendus_ids = set(attendus.get("courriels_pertinents", []))
    ratio = lambda n, d: round(n / d, 2) if d else None
    return {"courriels_rappel": ratio(len(obtenus & attendus_ids), len(attendus_ids)),
            "courriels_precision": ratio(len(obtenus & attendus_ids), len(obtenus))}


# ---------- Contrôles après génération ----------

def _controler(element: dict, sources: dict) -> dict:
    citees = element.get("sources") or []
    invalides = [s for s in citees if not source_valide(s, sources)]
    element["sources_invalides"] = invalides
    element["non_source"] = len(citees) == len(invalides)  # aucune source valide
    return element


def valider(resultat: dict, dossier: dict) -> dict:
    """Ajoute à chaque élément les sources invalides et un drapeau « non_source »."""
    _, points, _ = charger_config()
    sources = inventaire_sources(dossier)
    libelles = {p["code"]: p["libelle"] for p in points["points"]}
    codes = set(libelles)
    for cle in ("signalements", "points_attention", "note"):
        resultat[cle] = [_controler(e, sources) for e in resultat.get(cle, [])]
    for p in resultat["points_attention"]:
        p["hors_liste"] = p.get("code") not in codes
        p["libelle"] = libelles.get(p.get("code"), p.get("code"))
    resultat["resume"] = _controler(resultat.get("resume") or {"texte": "", "sources": []}, sources)
    elements = resultat["signalements"] + resultat["points_attention"] + resultat["note"] + [resultat["resume"]]
    resultat["controles"] = {
        "elements": len(elements),
        "elements_non_sources": sum(e["non_source"] for e in elements),
        "citations_invalides": sum(len(e["sources_invalides"]) for e in elements),
        "points_hors_liste": sum(p["hors_liste"] for p in resultat["points_attention"]),
    }
    return resultat


def note_en_texte(resultat: dict) -> str:
    return "\n\n".join(f"{s['section']}\n{s['texte']}" for s in resultat.get("note", []))


# ---------- Évaluation ----------

MOTS_VIDES = {"de", "du", "d", "la", "le", "les", "des", "l", "document", "documents"}


def _mots_document(champ: str) -> set:
    return {m for m in re.split(r"[^a-z]+", _sans_accents(champ.split(":", 1)[-1])) if m and m not in MOTS_VIDES}


def _mots_texte(texte: str) -> set:
    return {m[:-1] if m.endswith("s") and len(m) > 3 else m for m in re.split(r"[^a-z]+", _sans_accents(texte)) if m}


def _correspond(attendu: dict, obtenu: dict) -> bool:
    """Un signalement obtenu correspond-il à un écart caché ?

    - Document attendu (« document:lettre_de_don ») : un signalement du même document (un mot clé en commun),
      OU un autre signalement dont la description ou l'action demande ce document
      (ex. « Don non déclaré → demander la lettre de don ») : le conseiller est bien invité à l'obtenir.
    - Autre champ : même champ ou sous-champ, ou même catégorie (« revenu_annuel_brut » ~ « revenus »).
    """
    champ_o = obtenu.get("champ") or ""
    a_doc, o_doc = attendu["champ"].startswith("document:"), champ_o.startswith("document:")
    if a_doc:
        mots_a = _mots_document(attendu["champ"])
        if o_doc and mots_a & _mots_document(champ_o) - {"lettre", "preuve", "releve", "attestation"}:
            return True
        texte = _mots_texte(f"{obtenu.get('description', '')} {obtenu.get('action', '')}")
        return bool(mots_a) and {m[:-1] if m.endswith("s") and len(m) > 3 else m for m in mots_a} <= texte
    if o_doc:
        return False
    if _correspond_champ(attendu, obtenu):
        return True
    cat = categorie(attendu["champ"])
    return cat != "Autre" and cat == categorie(champ_o)


ALIAS_CHAMPS = {"propriete": ("montant_demande", "p:montant_demande", "produit_demande", "prix_achat")}


def _correspond_champ(attendu: dict, obtenu: dict) -> bool:
    # Correspondance sur le champ seulement : « contradiction » et « contexte » se chevauchent souvent.
    a, o = attendu["champ"].lower(), (obtenu.get("champ") or "").lower()
    if o == a or o.startswith(a + ".") or o.startswith(a + "_"):
        return True
    return any(o == x or o.startswith(x + ".") for x in ALIAS_CHAMPS.get(a, ()))  # conséquence directe du même écart


def comparer(resultat: dict, attendus: dict) -> dict:
    """Rappel et précision des signalements et des points d'attention par rapport aux écarts plantés."""
    obtenus = resultat.get("signalements", [])
    trouves = [a["id"] for a in attendus["signalements"] if any(_correspond(a, o) for o in obtenus)]
    utiles = [o for o in obtenus if any(_correspond(a, o) for a in attendus["signalements"])]
    codes_obtenus = {p.get("code") for p in resultat.get("points_attention", [])}
    codes_attendus = set(attendus["points_attention"])
    ratio = lambda n, d: round(n / d, 2) if d else None
    return {
        "signalements_rappel": ratio(len(trouves), len(attendus["signalements"])),
        "signalements_precision": ratio(len(utiles), len(obtenus)),
        "ecarts_manques": [a["id"] for a in attendus["signalements"] if a["id"] not in trouves],
        "points_rappel": ratio(len(codes_obtenus & codes_attendus), len(codes_attendus)),
        "points_precision": ratio(len(codes_obtenus & codes_attendus), len(codes_obtenus)),
        "elements_non_sources": resultat.get("controles", {}).get("elements_non_sources"),
    }


def categorie(champ: str) -> str:
    """Regroupe les champs en catégories lisibles pour le rapport de KPI."""
    c = _sans_accents(champ or "")
    for mots, nom in ((("mise_de_fonds", "don"), "Mise de fonds"), (("emploi",), "Emploi"), (("revenu", "cotisation"), "Revenus"),
                      (("passif", "dette", "credit"), "Dettes"), (("propriete", "prix", "usage"), "Propriété")):
        if any(m in c for m in mots):
            return nom
    return "Autre"


def detail_ecarts(resultat: dict, attendus: dict) -> dict:
    """Détail pour le rapport : chaque écart relevé (vrai ou fausse alerte, vu hors BOSS ou non)
    et chaque écart caché (retrouvé ou manqué), avec sa catégorie."""
    obtenus = resultat.get("signalements", [])
    releves = []
    for o in obtenus:
        cotes = o.get("sources") or []
        releves.append({"type": o.get("type"), "champ": o.get("champ"), "categorie": categorie(o.get("champ")),
                        "vrai": any(_correspond(a, o) for a in attendus["signalements"]),
                        "hors_boss": any(c[:1] in ("C", "T") for c in cotes), "non_source": bool(o.get("non_source"))})
    caches = [{"champ": a["champ"], "categorie": categorie(a["champ"]), "type": a["type"],
               "retrouve": any(_correspond(a, o) for o in obtenus)} for a in attendus["signalements"]]
    return {"releves": releves, "caches": caches}


# ---------- Rétroaction ----------

def ampleur_correction(brouillon: str, final: str) -> float:
    """0 = aucune modification, 1 = texte entièrement réécrit."""
    return round(1 - difflib.SequenceMatcher(None, brouillon, final).ratio(), 3)
