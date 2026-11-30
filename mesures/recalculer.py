"""Recalcule mesures/resultats.json à partir des brouillons et des relevés DÉJÀ produits, sans nouvel appel au modèle.

Utile quand on améliore la façon de compter (correspondance des écarts) : les réponses du modèle ne changent pas,
seul le comptage change. Garde, pour chaque dossier, le brouillon le plus récent.

Usage : python mesures/recalculer.py [--donnees mesures/donnees]   (ou dans Docker, voir le README)
"""
import argparse
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "copilote"))
from noyau import comparer, comparer_releve, detail_ecarts  # noqa: E402
from mesurer import MESURES, moyenne  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", default=str(ICI / "donnees"))
    args = p.parse_args()
    donnees = Path(args.donnees)

    derniers = {}
    for f in (donnees / "brouillons").glob("*.json"):
        b = json.loads(f.read_text(encoding="utf-8"))
        if b["dossier_id"] not in derniers or f.stat().st_mtime > derniers[b["dossier_id"]][0]:
            derniers[b["dossier_id"]] = (f.stat().st_mtime, b)

    lignes, jetons = [], {"entree": 0, "sortie": 0}
    for f in sorted((ICI / "attendus").glob("D-*.json")):
        attendus = json.loads(f.read_text(encoding="utf-8"))
        did = attendus["dossier"]
        if did not in derniers:
            continue
        resultat = derniers[did][1]
        chemin_releve = donnees / "releves" / f"{did}.json"
        releve = json.loads(chemin_releve.read_text(encoding="utf-8")) if chemin_releve.exists() else {"courriels": []}
        for source in (releve.get("jetons"), resultat.get("_jetons")):
            for cle in jetons:
                jetons[cle] += (source or {}).get(cle, 0)
        lignes.append({"dossier": did, "essai": 1, "nb_ecarts_caches": len(attendus["signalements"]),
                       "duree_s": resultat.get("duree_s"), "duree_releve_s": releve.get("duree_s"),
                       "jetons": {"releve": releve.get("jetons"), "analyse": resultat.get("_jetons")},
                       **comparer_releve(releve["courriels"], attendus), **comparer(resultat, attendus),
                       **detail_ecarts(resultat, attendus)})

    resume = {m: moyenne([l.get(m) for l in lignes]) for m in MESURES}
    resume.update({"analyses": len(lignes), "jetons_entree": jetons["entree"], "jetons_sortie": jetons["sortie"],
                   "recalcule": True,
                   "dossiers_sans_ecart_avec_fausse_alerte": sum(1 for l in lignes if l["nb_ecarts_caches"] == 0 and l.get("releves"))})
    (ICI / "resultats.json").write_text(json.dumps({"resume": resume, "details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    for cle, valeur in resume.items():
        print(f"  {cle} : {valeur}")


if __name__ == "__main__":
    main()
