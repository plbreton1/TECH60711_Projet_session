"""Tests du cœur de Nota Bene, sans réseau ni LLM : python -m unittest discover tests"""
import json
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "copilote"))
from llm import releve_fictif, reponse_fictive  # noqa: E402
from noyau import (comparer, comparer_releve, construire_messages, construire_messages_releve, inventaire_sources,  # noqa: E402
                   prefiltrer, source_valide, sources_detaillees, valider, valider_releve)

DOSSIER = json.loads((RACINE / "faux_boss/data/dossiers/D-001.json").read_text(encoding="utf-8"))
DOSSIER["transcriptions"] = json.loads((RACINE / "copilote/simulation/appels/D-001.json").read_text(encoding="utf-8"))
ATTENDUS = json.loads((RACINE / "mesures/attendus/D-001.json").read_text(encoding="utf-8"))
BOITE = json.loads((RACINE / "copilote/simulation/boite_courriel.json").read_text(encoding="utf-8"))["courriels"]
JOINT = {"id": "C1", "boite_id": "M1", "provenance": "boite_courriel", "date": "2026-10-14", "de": "cliente", "objet": "x", "corps": "don de 15 000 $"}


class TestNoyau(unittest.TestCase):
    def test_sources(self):
        d = {**DOSSIER, "courriels": [JOINT]}
        s = inventaire_sources(d)
        for ident in ("F:revenus.revenu_annuel_brut", "P:terme", "C1", "T1-05", "N1", "D2"):
            self.assertIn(ident, s)
        self.assertTrue(source_valide("F:emploi", s))   # groupe de champs
        self.assertTrue(source_valide("T1", s))         # transcription entière
        self.assertFalse(source_valide("C9", s))

    def test_appel_horodate(self):
        d = json.loads(json.dumps(DOSSIER))
        d["transcriptions"].append({"id": "T2", "date": "2026-10-20", "tours": [{"id": "T2-01", "debut": 92.4, "texte": "Bonjour"}]})
        self.assertEqual(inventaire_sources(d)["T2-01"], "Appel du 2026-10-20 (01:32) : Bonjour")

    def test_provenance(self):
        d = {**DOSSIER, "courriels": [JOINT]}
        s = sources_detaillees(d)
        self.assertEqual((s["N1"]["provenance"], s["C1"]["provenance"]), ("boss", "boite_courriel"))
        self.assertEqual((s["F:revenus.revenu_annuel_brut"]["type"], s["T1-02"]["type"]), ("F", "T"))

    def test_attendus_jamais_dans_le_prompt(self):
        texte = json.dumps(construire_messages(DOSSIER), ensure_ascii=False)
        self.assertNotIn("E1", texte.replace("Érables", ""))
        self.assertNotIn("lettre_de_don", texte)

    def test_releve_filtre_et_valide(self):
        brut = {"courriels": [
            {"id": "M1", "raison": "don", "faits": [{"texte": "Don de 15 000 $", "statut": "contradiction", "cotes": ["F:mise_de_fonds.provenance", "X9"]}]},
            {"id": "M9999", "raison": "inexistant", "faits": []},          # n'existe pas dans la boîte : retiré
            {"id": "M1", "raison": "doublon", "faits": []},              # doublon : retiré
            {"id": "M4", "raison": "propriété", "faits": [{"texte": "Promesse acceptée", "statut": "bizarre"}]}]}
        r = valider_releve(brut, DOSSIER, BOITE)
        self.assertEqual([c["id"] for c in r], ["M1", "M4"])
        self.assertEqual(r[0]["faits"][0]["cotes"], ["F:mise_de_fonds.provenance"])  # cote inventée retirée
        self.assertEqual(r[1]["faits"][0]["statut"], "nouveau")                      # statut inconnu normalisé
        self.assertEqual(comparer_releve(r, ATTENDUS), {"courriels_rappel": 0.67, "courriels_precision": 1.0})

    def test_prefiltre(self):
        # recherche large : courriel de la cliente, adresse de la propriété, et l'homonyme M8 (à écarter par le tri)
        self.assertEqual([c["id"] for c in prefiltrer(BOITE, DOSSIER)], ["M1", "M4", "M6", "M8"])

    def test_correspondance_documents(self):
        attendu = {"signalements": [{"id": "E", "type": "manquant", "champ": "document:lettre_de_don"}], "points_attention": []}
        for champ, texte, ok in (("document:lettre_don_parents", "", True), ("document:lettre_emploi", "", False),
                                 ("mise_de_fonds", "Don non déclaré.", False),
                                 ("mise_de_fonds", "Don non déclaré. Demander la lettre de don signée.", True)):
            r = {"signalements": [{"type": "manquant", "champ": champ, "description": texte}], "points_attention": []}
            self.assertEqual(comparer(r, attendu)["signalements_rappel"], 1.0 if ok else 0.0, champ + texte)

    def test_correspondance_par_categorie(self):
        attendu = {"signalements": [{"id": "E", "type": "contradiction", "champ": "revenus"}], "points_attention": []}
        r = {"signalements": [{"type": "contradiction", "champ": "revenu_annuel_brut"}], "points_attention": []}
        self.assertEqual(comparer(r, attendu)["signalements_rappel"], 1.0)

    def test_releve_fictif_et_prompt(self):
        r = valider_releve(releve_fictif(BOITE, DOSSIER), DOSSIER, BOITE)
        self.assertEqual([c["id"] for c in r], ["M1", "M6"])  # courriels de l'adresse de l'emprunteur
        texte = json.dumps(construire_messages_releve(DOSSIER, BOITE), ensure_ascii=False)
        self.assertIn("[M4]", texte)
        self.assertNotIn("courriels_pertinents", texte)

    def test_garde_fou_sources(self):
        r = valider(reponse_fictive(DOSSIER), DOSSIER)
        self.assertEqual(r["controles"]["elements_non_sources"], 1)  # la citation « X99 » volontairement invalide
        self.assertEqual(r["controles"]["citations_invalides"], 1)

    def test_mesure_parfaite(self):
        ideal = {"signalements": [{"type": a["type"], "champ": a["champ"], "sources": ["C1"]} for a in ATTENDUS["signalements"]],
                 "points_attention": [{"code": c, "sources": ["T1"]} for c in ATTENDUS["points_attention"]],
                 "note": [], "resume": {"texte": "", "sources": ["F:emploi"]}}
        score = comparer(valider(ideal, DOSSIER), ATTENDUS)
        self.assertEqual((score["signalements_rappel"], score["signalements_precision"], score["points_rappel"]), (1.0, 1.0, 1.0))

    def test_mesure_mode_fictif(self):
        score = comparer(valider(reponse_fictive(DOSSIER), DOSSIER), ATTENDUS)
        self.assertLess(score["signalements_rappel"], 0.5)  # la réponse fixe ne détecte presque rien


if __name__ == "__main__":
    unittest.main()
