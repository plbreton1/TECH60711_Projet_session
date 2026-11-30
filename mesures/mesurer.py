"""Mesure la performance de Nota Bene sur les dossiers synthétiques dont les écarts cachés sont connus.

À lancer contre l'ENVIRONNEMENT DE MESURE (données séparées de la démo) :
    docker compose -f docker-compose.yml -f docker-compose.mesures.yml up --build
puis, dans un autre terminal :
    python mesures/mesurer.py --limite 10          # essai sur 10 dossiers pour estimer le coût
    python mesures/mesurer.py                      # tous les dossiers
    python mesures/mesurer.py --dossiers D-001 --repetitions 3

Pour chaque dossier : tri de la boîte courriel, jonction des courriels retenus (comme le ferait le conseiller), analyse.
Les résultats sont écrits dans mesures/resultats.json (une ligne par dossier et par essai) et résumés à l'écran.
"""
import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "copilote"))
from noyau import comparer, comparer_releve, detail_ecarts  # noqa: E402

ATTENDUS = Path(__file__).parent / "attendus"
MESURES = ["courriels_rappel", "courriels_precision", "signalements_rappel", "signalements_precision",
           "points_rappel", "points_precision", "elements_non_sources"]


def appel(url, methode, chemin, corps=None):
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = urllib.request.Request(f"{url}{chemin}", data=donnees, method=methode, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as rep:
        return json.loads(rep.read().decode("utf-8"))


def moyenne(valeurs):
    valeurs = [v for v in valeurs if v is not None]
    return round(sum(valeurs) / len(valeurs), 3) if valeurs else None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--repetitions", type=int, default=1)
    p.add_argument("--limite", type=int, help="nombre maximal de dossiers (pour un essai)")
    p.add_argument("--dossiers", help="liste de dossiers séparés par des virgules, ex. D-001,D-002")
    p.add_argument("--parallele", type=int, default=1, help="nombre de dossiers traités en même temps (ex. 4)")
    args = p.parse_args()

    fichiers = sorted(ATTENDUS.glob("D-*.json"))
    if args.dossiers:
        voulus = set(args.dossiers.split(","))
        fichiers = [f for f in fichiers if f.stem in voulus]
    if args.limite:
        fichiers = fichiers[:args.limite]

    lignes, jetons = [], {"entree": 0, "sortie": 0}
    verrou = threading.Lock()
    debut = time.perf_counter()

    def traiter(n, f):
        attendus = json.loads(f.read_text(encoding="utf-8"))
        dossier_id = attendus["dossier"]
        for essai in range(1, args.repetitions + 1):
            try:
                releve = appel(args.url, "POST", f"/dossiers/{dossier_id}/courriels/releve")
                for c in releve["courriels"]:
                    appel(args.url, "POST", f"/dossiers/{dossier_id}/courriels/joindre", {"boite_id": c["id"]})
                resultat = appel(args.url, "POST", f"/dossiers/{dossier_id}/brouillon")
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
                detail = e.read().decode("utf-8")[:200] if isinstance(e, urllib.error.HTTPError) else str(e)
                print(f"{dossier_id} : erreur : {detail}")
                continue
            ligne = {"dossier": dossier_id, "essai": essai, "nb_ecarts_caches": len(attendus["signalements"]),
                     "duree_s": resultat.get("duree_s"), "duree_releve_s": releve.get("duree_s"),
                     "jetons": {"releve": releve.get("jetons"), "analyse": resultat.get("_jetons")},
                     **comparer_releve(releve["courriels"], attendus), **comparer(resultat, attendus),
                     **detail_ecarts(resultat, attendus)}
            with verrou:
                for source in (releve.get("jetons"), resultat.get("_jetons")):
                    for cle in jetons:
                        jetons[cle] += (source or {}).get(cle, 0)
                lignes.append(ligne)
                print(f"[{len(lignes)}/{len(fichiers) * args.repetitions}] {dossier_id} essai {essai} : "
                      f"écarts trouvés {ligne['signalements_rappel']}, précision {ligne['signalements_precision']}, "
                      f"non sourcés {ligne['elements_non_sources']}, courriels {ligne['courriels_rappel']}", flush=True)

    with ThreadPoolExecutor(max_workers=max(1, args.parallele)) as executeur:
        list(executeur.map(lambda p: traiter(*p), enumerate(fichiers, start=1)))
    lignes.sort(key=lambda l: (l["dossier"], l["essai"]))

    resume = {m: moyenne([l.get(m) for l in lignes]) for m in MESURES}
    resume.update({"analyses": len(lignes), "duree_totale_min": round((time.perf_counter() - debut) / 60, 1),
                   "jetons_entree": jetons["entree"], "jetons_sortie": jetons["sortie"],
                   "dossiers_sans_ecart_avec_fausse_alerte": sum(1 for l in lignes if l["nb_ecarts_caches"] == 0
                                                                and l.get("signalements_precision") == 0.0)})
    sortie = Path(__file__).parent / "resultats.json"
    sortie.write_text(json.dumps({"resume": resume, "details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nRésumé :")
    for cle, valeur in resume.items():
        print(f"  {cle} : {valeur}")
    print(f"\nDétails dans {sortie}. Pour le rapport de KPI : python /mesures/rapport.py (voir le README).")


if __name__ == "__main__":
    main()
