"""Mesure la performance de Nota Bene sur les dossiers synthétiques dont les écarts sont connus.

Usage (services lancés) : python mesures/mesurer.py [--url http://localhost:8000] [--repetitions 3]
Les LLM ne sont pas déterministes : répéter chaque dossier donne une idée de la stabilité.
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "copilote"))
from noyau import comparer, comparer_releve  # noqa: E402

ATTENDUS = Path(__file__).parent / "attendus"


def appel(url, methode, chemin, corps=None):
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = urllib.request.Request(f"{url}{chemin}", data=donnees, method=methode, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as rep:
        return json.loads(rep.read().decode("utf-8"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--repetitions", type=int, default=1)
    args = p.parse_args()
    lignes = []
    for f in sorted(ATTENDUS.glob("*.json")):
        attendus = json.loads(f.read_text(encoding="utf-8"))
        for i in range(args.repetitions):
            dossier_id = attendus["dossier"]
            # 1. Tri de la boîte courriel, puis jonction des courriels retenus (comme le ferait le conseiller)
            releve = appel(args.url, "POST", f"/dossiers/{dossier_id}/courriels/releve")
            for c in releve["courriels"]:
                appel(args.url, "POST", f"/dossiers/{dossier_id}/courriels/joindre", {"boite_id": c["id"]})
            # 2. Analyse du dossier
            resultat = appel(args.url, "POST", f"/dossiers/{dossier_id}/brouillon")
            score = {**comparer_releve(releve["courriels"], attendus), **comparer(resultat, attendus)}
            lignes.append({"dossier": attendus["dossier"], "essai": i + 1, **score})
            print(json.dumps(lignes[-1], ensure_ascii=False))
    (Path(__file__).parent / "resultats.json").write_text(json.dumps(lignes, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
