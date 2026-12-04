"""Rapport de KPI : traduit mesures/resultats.json en indicateurs d'affaires, pour le rapport et la présentation.

Usage :  python mesures/rapport.py   (ou dans Docker, voir le README)
Produit : mesures/rapport_kpi.html (à ouvrir dans un navigateur) et un résumé à l'écran.
Les durées et les coûts reposent sur mesures/hypotheses.json : des hypothèses, pas des mesures.
"""
import html
import json
from collections import Counter, defaultdict
from pathlib import Path

ICI = Path(__file__).parent


def pct(n, d):
    return f"{100 * n / d:.0f} %" if d else "—"


def nombre(x, dec=1):
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def calculer(details, h):
    n = len(details)
    caches = [c for l in details for c in l.get("caches", [])]
    releves = [r for l in details for r in l.get("releves", [])]
    vrais = [r for r in releves if r["vrai"]]
    retrouves = [c for c in caches if c["retrouve"]]
    sans_ecart = [l for l in details if l["nb_ecarts_caches"] == 0]
    entree = sum((l["jetons"].get(k) or {}).get("entree", 0) for l in details for k in ("releve", "analyse"))
    sortie = sum((l["jetons"].get(k) or {}).get("sortie", 0) for l in details for k in ("releve", "analyse"))
    cout = (entree * h["prix_jetons_entree_par_million"] + sortie * h["prix_jetons_sortie_par_million"]) / 1e6
    minutes_redaction = h["minutes_redaction_note_manuelle"] - h["minutes_relecture_brouillon"]
    minutes_allers_retours = len(vrais) * h["minutes_par_aller_retour_evite"] / n if n else 0
    par_categorie = defaultdict(lambda: [0, 0])
    for c in caches:
        par_categorie[c["categorie"]][0] += 1
        par_categorie[c["categorie"]][1] += c["retrouve"]
    moyenne = lambda cle: sum(l.get(cle) or 0 for l in details) / n if n else 0
    k = {
        "dossiers": n,
        "ecarts_caches": len(caches), "ecarts_retrouves": len(retrouves),
        "ecarts_releves": len(releves), "ecarts_vrais": len(vrais),
        "releves_par_dossier": len(releves) / n if n else 0,
        "vrais_par_dossier": len(vrais) / n if n else 0,
        "fausses_alertes_par_dossier": (len(releves) - len(vrais)) / n if n else 0,
        "vrais_hors_boss": sum(r["hors_boss"] for r in vrais),
        "non_sources": sum(l.get("elements_non_sources") or 0 for l in details),
        "dossiers_sans_ecart": len(sans_ecart),
        "sans_ecart_avec_alerte": sum(1 for l in sans_ecart if l.get("releves")),
        "courriels_rappel": moyenne("courriels_rappel"), "courriels_precision": moyenne("courriels_precision"),
        "duree_moyenne_s": moyenne("duree_s") + moyenne("duree_releve_s"),
        "minutes_redaction": minutes_redaction, "minutes_allers_retours": minutes_allers_retours,
        "minutes_par_dossier": minutes_redaction + minutes_allers_retours,
        "jours_delai_evites": len(vrais) * h["jours_de_delai_par_aller_retour"] / n if n else 0,
        "cout_par_dossier": cout / n if n else 0,
        "par_categorie": dict(par_categorie),
        "types_releves": Counter(r["type"] for r in releves),
    }
    k["heures_par_conseiller_par_mois"] = k["minutes_par_dossier"] * h["dossiers_par_conseiller_par_mois"] / 60
    return k


def html_rapport(k, h):
    tuiles = [
        ("Écarts relevés par dossier", nombre(k["releves_par_dossier"]), f"{k['ecarts_releves']} au total, sur {k['dossiers']} dossiers"),
        ("Écarts cachés retrouvés", pct(k["ecarts_retrouves"], k["ecarts_caches"]), f"{k['ecarts_retrouves']} sur {k['ecarts_caches']}"),
        ("Signalements justes", pct(k["ecarts_vrais"], k["ecarts_releves"]), f"{nombre(k['fausses_alertes_par_dossier'])} fausse alerte par dossier en moyenne"),
        ("Vus hors de BOSS", pct(k["vrais_hors_boss"], k["ecarts_vrais"]), "des écarts justes viennent d'un appel ou d'un courriel"),
        ("Éléments non sourcés", str(k["non_sources"]), "cible : 0 (aucune information inventée)"),
        ("Temps économisé par dossier", f"{nombre(k['minutes_par_dossier'], 0)} min", "estimation, selon les hypothèses ci-dessous"),
        ("Délai évité par dossier", f"{nombre(k['jours_delai_evites'])} j", "allers-retours avec le souscripteur évités"),
        ("Coût par dossier", f"{nombre(k['cout_par_dossier'], 3)} $", f"durée moyenne {nombre(k['duree_moyenne_s'], 0)} s"),
    ]
    lignes_cat = "".join(f"<tr><td>{html.escape(c)}</td><td>{t}</td><td>{r}</td><td>{pct(r, t)}</td></tr>"
                         for c, (t, r) in sorted(k["par_categorie"].items(), key=lambda x: -x[1][0]))
    hyp = "".join(f"<li>{html.escape(c.replace('_', ' '))} : <b>{v}</b></li>" for c, v in h.items() if not c.startswith("_"))
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Nota Bene – KPI</title>
<style>
 body{{font-family:"IBM Plex Sans",Arial,sans-serif;background:#F7F5F0;color:#0B2440;margin:0;padding:32px;}}
 h1{{font-family:Lora,Georgia,serif;font-size:30px;margin:0 0 4px}} .sous{{color:#5A6573;margin:0 0 24px}}
 .grille{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:28px}}
 .tuile{{background:#fff;border:1px solid #E6DCC6;border-radius:12px;padding:14px 16px;border-top:3px solid #C29545}}
 .tuile .lib{{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#5A6573}}
 .tuile .val{{font-size:30px;font-weight:600;margin:4px 0;font-variant-numeric:tabular-nums}}
 .tuile .det{{font-size:12px;color:#5A6573}}
 table{{border-collapse:collapse;background:#fff;border:1px solid #E6DCC6;border-radius:12px;min-width:520px}}
 td,th{{padding:8px 14px;border-bottom:1px solid #EEEAE2;text-align:left}} th{{font-size:12px;color:#5A6573;text-transform:uppercase}}
 .note{{background:#FBF1E3;border:1px solid #E6DCC6;border-radius:12px;padding:12px 16px;max-width:900px;font-size:14px}}
</style></head><body>
<h1>Nota Bene · indicateurs</h1>
<p class="sous">{k['dossiers']} dossiers synthétiques analysés · courriels : {pct(k['courriels_rappel'], 1)} des courriels pertinents retenus, {pct(k['courriels_precision'], 1)} de tri juste · {k['sans_ecart_avec_alerte']} des {k['dossiers_sans_ecart']} dossiers sans écart ont reçu au moins une alerte</p>
<div class="grille">{"".join(f'<div class="tuile"><div class="lib">{l}</div><div class="val">{v}</div><div class="det">{d}</div></div>' for l, v, d in tuiles)}</div>
<h2>Écarts cachés retrouvés, par catégorie</h2>
<table><tr><th>Catégorie</th><th>Cachés</th><th>Retrouvés</th><th>Taux</th></tr>{lignes_cat}</table>
<h2>Comment le temps est estimé</h2>
<div class="note"><p>Temps économisé par dossier = (rédaction manuelle − relecture du brouillon) + écarts justes relevés × minutes par aller-retour évité.
Soit {nombre(k['minutes_redaction'], 0)} min de rédaction + {nombre(k['minutes_allers_retours'], 0)} min d'allers-retours évités,
environ {nombre(k['heures_par_conseiller_par_mois'])} h par conseiller et par mois à {h['dossiers_par_conseiller_par_mois']} dossiers.</p>
<p><b>Hypothèses de l'équipe, à valider auprès de conseillers et de souscripteurs</b> (mesures/hypotheses.json) :</p><ul>{hyp}</ul>
<p>On suppose que chaque écart juste relevé avant la transmission évite un aller-retour : c'est une borne haute. Les données sont synthétiques et générées par gabarits : les résultats sont probablement optimistes.</p></div>
</body></html>"""


def main():
    donnees = json.loads((ICI / "resultats.json").read_text(encoding="utf-8"))
    h = json.loads((ICI / "hypotheses.json").read_text(encoding="utf-8"))
    details = [l for l in donnees["details"] if "releves" in l]
    if not details:
        print("Aucun détail dans resultats.json : relancez mesurer.py avec la version à jour.")
        return
    k = calculer(details, h)
    (ICI / "rapport_kpi.html").write_text(html_rapport(k, h), encoding="utf-8")
    print(f"Dossiers analysés          : {k['dossiers']}")
    print(f"Écarts relevés par dossier : {nombre(k['releves_par_dossier'])} ({k['ecarts_releves']} au total)")
    print(f"Écarts cachés retrouvés    : {k['ecarts_retrouves']} sur {k['ecarts_caches']} ({pct(k['ecarts_retrouves'], k['ecarts_caches'])})")
    print(f"Signalements justes        : {pct(k['ecarts_vrais'], k['ecarts_releves'])} · fausses alertes/dossier : {nombre(k['fausses_alertes_par_dossier'])}")
    print(f"Écarts justes vus hors BOSS: {pct(k['vrais_hors_boss'], k['ecarts_vrais'])}")
    print(f"Éléments non sourcés       : {k['non_sources']}")
    print(f"Temps économisé / dossier  : {nombre(k['minutes_par_dossier'], 0)} min (hypothèses) · délai évité : {nombre(k['jours_delai_evites'])} j")
    print(f"Coût par dossier           : {nombre(k['cout_par_dossier'], 3)} $")
    print(f"\nRapport : {ICI / 'rapport_kpi.html'}")


if __name__ == "__main__":
    main()
