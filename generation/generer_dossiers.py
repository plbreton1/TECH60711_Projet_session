"""Génère des dossiers hypothécaires SYNTHÉTIQUES (entièrement fictifs) avec des écarts cachés connus.

Usage : python generation/generer_dossiers.py [--nombre 100] [--graine 2026]

Produit, à partir de D-002 (D-001 est le dossier fait à la main pour la démo) :
- faux_boss/data/dossiers/D-xxx.json          le dossier tel que BOSS le contient
- copilote/simulation/appels/D-xxx.json        l'appel déjà transcrit (locuteurs identifiés : enregistrement sur deux canaux)
- copilote/simulation/boite_courriel.json      la boîte courriel du conseiller (courriels de D-001 + générés + pièges)
- mesures/attendus/D-xxx.json                  les « bonnes réponses » : écarts cachés, points d'attention, courriels pertinents

La graine fixe rend la génération reproductible : relancer le script redonne exactement les mêmes dossiers.
Limite à garder en tête : des dossiers générés par gabarits sont moins variés que de vrais dossiers.
"""
import argparse
import json
import random
import unicodedata
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIERS = RACINE / "faux_boss" / "data" / "dossiers"
APPELS = RACINE / "copilote" / "simulation" / "appels"
BOITE = RACINE / "copilote" / "simulation" / "boite_courriel.json"
ATTENDUS = RACINE / "mesures" / "attendus"
CONSEILLER = "conseiller@courtier-exemple.ca"

PRENOMS_F = ["Julie", "Catherine", "Émilie", "Sophie", "Mélanie", "Isabelle", "Valérie", "Audrey", "Camille", "Noémie",
             "Geneviève", "Annie", "Karine", "Chloé", "Léa", "Maude", "Josiane", "Amélie", "Nadia", "Rosalie"]
PRENOMS_H = ["Mathieu", "Simon", "Alexandre", "Maxime", "Olivier", "Jonathan", "Guillaume", "Samuel", "Vincent", "David",
             "Nicolas", "Francis", "Jérémie", "Louis", "Gabriel", "Étienne", "Philippe", "Antoine", "Hugo", "Karim"]
NOMS = ["Gagnon", "Roy", "Côté", "Bouchard", "Gauthier", "Morin", "Lavoie", "Fortin", "Gagné", "Ouellet", "Pelletier",
        "Bélanger", "Lévesque", "Bergeron", "Leblanc", "Paquette", "Girard", "Simard", "Boucher", "Caron", "Beaulieu",
        "Cloutier", "Dubé", "Poirier", "Fournier", "Lapointe", "Leclerc", "Lefebvre", "Mercier", "Nguyen", "Diallo",
        "Haddad", "Benali", "Martel", "Vachon", "Thibault", "Desjardins", "Lemieux", "Carrier", "Rousseau"]
RUES = ["rue des Pins", "rue Principale", "avenue du Parc", "rue Saint-Denis", "boulevard des Laurentides", "rue Notre-Dame",
        "rue des Ormes", "rue King", "rue de la Gare", "chemin du Lac", "rue Wellington", "rue Racine", "avenue Cartier",
        "rue du Collège", "rue des Bouleaux", "rue Champlain", "rue Laurier", "rue des Cèdres"]
VILLES = [("Montréal", 1.25), ("Laval", 1.1), ("Québec", 1.0), ("Gatineau", 0.95), ("Longueuil", 1.05), ("Sherbrooke", 0.85),
          ("Lévis", 0.9), ("Trois-Rivières", 0.75), ("Terrebonne", 0.95), ("Saint-Jérôme", 0.85), ("Drummondville", 0.75),
          ("Rimouski", 0.7), ("Saguenay", 0.7), ("Granby", 0.8), ("Blainville", 1.0)]
EMPLOIS_SALARIES = [("Infirmier clinicien", "Infirmière clinicienne", "CIUSSS de la Rive (fictif)"),
                    ("Enseignant", "Enseignante", "Centre de services scolaire des Rivières (fictif)"),
                    ("Technicien comptable", "Technicienne comptable", "Groupe Alpha Conseil (fictif)"),
                    ("Analyste en informatique", "Analyste en informatique", "Solutions Nordiques (fictif)"),
                    ("Électricien", "Électricienne", "Électricité Boréal (fictif)"),
                    ("Conseiller en ressources humaines", "Conseillère en ressources humaines", "Ville de Bellerive (fictif)"),
                    ("Pharmacien", "Pharmacienne", "Pharmacie du Quartier (fictif)"),
                    ("Ingénieur civil", "Ingénieure civile", "Structures Laurentides (fictif)"),
                    ("Agent de bord", "Agente de bord", "Air Fleuve (fictif)"),
                    ("Technicien en génie mécanique", "Technicienne en génie mécanique", "Usinage Précis (fictif)")]
EMPLOIS_AUTONOMES = ["Graphiste à son compte", "Entrepreneur en rénovation", "Consultant en marketing", "Photographe",
                     "Massothérapeute", "Développeur web à son compte"]
EMPLOIS_COMMISSION = [("Représentant des ventes", "Représentante des ventes", "Distribution Delta (fictif)"),
                      ("Courtier en assurance", "Courtière en assurance", "Assurances Méridien (fictif)")]
NOUVEAUX_EMPLOYEURS = ["Clinique Horizon (fictif)", "Groupe Cèdre (fictif)", "Technologies Aurore (fictif)",
                       "Laboratoires Sentinelle (fictif)", "Coopérative du Nord (fictif)", "Studio Prisme (fictif)"]
COURTIERS_IMMO = [("Sophie Lavoie", "s.lavoie@immobilier-exemple.ca"), ("Marc-André Roy", "ma.roy@courtage-exemple.ca"),
                  ("Linda Ferreira", "l.ferreira@proprietes-exemple.ca")]
DETTES = [("Carte de crédit", 25, 3000, 9000), ("Prêt étudiant", 1, 8000, 22000), ("Marge de crédit", 30, 5000, 15000)]

POINTS = {"stabilite_emploi", "type_revenu", "provenance_mise_de_fonds", "passifs_non_declares", "propriete_particuliere"}


def sans_accents(texte):
    return unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode().replace(" ", "")


def argent(n):
    return f"{n:,}".replace(",", " ") + " $"


class Generateur:
    def __init__(self, graine):
        self.r = random.Random(graine)
        self.no_courriel = 0
        self.boite = []

    # ---------- Outils ----------

    def date_entre(self, debut, fin):
        return debut + timedelta(days=self.r.randint(0, (fin - debut).days))

    def courriel(self, de, objet, corps, quand, pertinent_pour=None):
        self.no_courriel += 1
        c = {"id": f"M{self.no_courriel}", "date": quand.isoformat(), "de": de, "a": CONSEILLER, "objet": objet, "corps": corps}
        self.boite.append(c)
        if pertinent_pour is not None:
            pertinent_pour.append(c["id"])
        return c

    # ---------- Un dossier ----------

    def dossier(self, numero, adresses_courriel):
        r = self.r
        did = f"D-{numero:03d}"
        femme = r.random() < 0.5
        prenom = r.choice(PRENOMS_F if femme else PRENOMS_H)
        nom = r.choice(NOMS)
        client = "la cliente" if femme else "le client"
        adresse_c = f"{sans_accents(prenom)}.{sans_accents(nom)}@exemple.ca"
        while adresse_c in adresses_courriel:
            adresse_c = adresse_c.replace("@", f"{r.randint(2, 99)}@")
        adresses_courriel.add(adresse_c)

        # Emploi et revenus
        tirage = r.random()
        if tirage < 0.7:
            poste_h, poste_f, employeur = r.choice(EMPLOIS_SALARIES)
            type_revenu, poste = ("Salariée permanente" if femme else "Salarié permanent"), (poste_f if femme else poste_h)
        elif tirage < 0.88:
            poste, employeur = r.choice(EMPLOIS_AUTONOMES), "Travailleur autonome"
            type_revenu = "Travailleuse autonome" if femme else "Travailleur autonome"
        else:
            poste_h, poste_f, employeur = r.choice(EMPLOIS_COMMISSION)
            type_revenu, poste = "Revenu à commission", (poste_f if femme else poste_h)
        revenu = r.randrange(48000, 142000, 500)
        depuis = f"{r.randint(2012, 2023)}-{r.randint(1, 12):02d}"

        # Propriété et financement
        ville, facteur = r.choice(VILLES)
        adresse = f"{r.randint(12, 2999)}, {r.choice(RUES)}, {ville}"
        prix = round(min(revenu * r.uniform(3.4, 5.2), 980000) * facteur / 1000) * 1000
        part = r.choice([0.05, 0.08, 0.10, 0.15, 0.20, 0.25])
        mise = round(prix * part / 100) * 100
        provenance = r.choice(["Épargnes personnelles", "Épargnes personnelles", "REER (Régime d'accession à la propriété)",
                               "Vente d'une propriété"])
        passifs = []
        if r.random() < 0.6:
            passifs.append({"type": "Prêt auto", "paiement_mensuel": r.randrange(250, 750, 10), "solde": r.randrange(6000, 32000, 100)})

        documents = [{"id": "D1", "type": "talon_de_paie" if employeur != "Travailleur autonome" else "releve_bancaire",
                      "date": "2026-10-08", "description": "Talon de paie récent" if employeur != "Travailleur autonome"
                      else "Relevés bancaires des 3 derniers mois"},
                     {"id": "D2", "type": "avis_de_cotisation", "date": "2026-05-01", "description": "Avis de cotisation 2025"}]
        if employeur == "Travailleur autonome":
            documents.append({"id": "D3", "type": "avis_de_cotisation", "date": "2025-05-03", "description": "Avis de cotisation 2024"})
        # Documents habituels d'un dossier complet (sans tirage au hasard : la suite aléatoire reste la même)
        if employeur != "Travailleur autonome":
            documents.append({"id": "", "type": "lettre_emploi", "date": "2026-09-30",
                              "description": f"Lettre d'emploi de {employeur}, confirmant le poste, la date d'embauche et le salaire"})
        documents.append({"id": "", "type": "promesse_achat", "date": "2026-09-25",
                          "description": f"Promesse d'achat acceptée pour le {adresse}"})
        preuve = {"Épargnes personnelles": ("releve_placement", "Relevé de compte d'épargne des 90 derniers jours"),
                  "REER (Régime d'accession à la propriété)": ("releve_reer", "Relevé REER et formulaire de retrait du RAP"),
                  "Vente d'une propriété": ("acte_vente", "Acte de vente de la propriété actuelle et état de compte du notaire")}[provenance]
        documents.append({"id": "", "type": preuve[0], "date": "2026-10-05", "description": f"{preuve[1]} (mise de fonds)"})
        for i, doc in enumerate(documents, start=1):
            doc["id"] = f"D{i}"

        d = {"id": did, "statut": "En préparation", "conseiller": "Conseiller test",
             "formulaire": {
                 "emprunteur": {"nom": f"{prenom} {nom}", "date_naissance": f"{r.randint(1965, 2001)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}",
                                "etat_civil": r.choice(["Célibataire", "Conjoint de fait", "Marié" if not femme else "Mariée"]),
                                "personnes_a_charge": r.choice([0, 0, 1, 2, 3]), "courriel": adresse_c},
                 "emploi": {"employeur": employeur, "poste": poste, "type_revenu": type_revenu, "depuis": depuis},
                 "revenus": {"revenu_annuel_brut": revenu},
                 "propriete": {"adresse": adresse, "type": r.choice(["Maison unifamiliale", "Condominium", "Jumelé", "Maison de ville"]),
                               "usage": "Occupation par le propriétaire", "prix_achat": prix},
                 "mise_de_fonds": {"montant": mise, "provenance": provenance},
                 "passifs": passifs,
                 "passifs_declaration": "Liste complète des dettes déclarée par l'emprunteur" if passifs
                                        else "Aucune dette déclarée par l'emprunteur"},
             "produit_demande": {"type": "Prêt hypothécaire à l'achat", "terme": r.choice(["5 ans fixe", "5 ans fixe", "3 ans fixe", "5 ans variable"]),
                                 "amortissement_ans": r.choice([25, 25, 30]), "montant_demande": prix - mise},
             "notes_anterieures": [{"id": "N1", "date": "2026-09-2" + str(r.randint(0, 9)), "auteur": "Conseiller test",
                                    "texte": f"Premier contact. Préqualification faite. {client.capitalize()} vise un achat à {ville}."}],
             "documents_deposes": documents, "courriels": [], "transcriptions": []}

        # ---------- Écarts cachés ----------
        attendus = {"dossier": did, "signalements": [], "points_attention": [], "courriels_pertinents": []}
        if employeur == "Travailleur autonome" or type_revenu == "Revenu à commission":
            attendus["points_attention"].append("type_revenu")

        possibles = ["don", "emploi", "revenu", "dette", "prix", "locatif"]
        if employeur == "Travailleur autonome":
            possibles += ["avis_manquant"]
        nb = 0 if r.random() < 0.2 else r.choice([1, 1, 2, 2, 3, 4])
        ecarts = r.sample(possibles, k=min(nb, len(possibles)))
        if "emploi" in ecarts and employeur == "Travailleur autonome":
            ecarts.remove("emploi")

        debut, fin = date(2026, 10, 1), date(2026, 11, 20)
        tours = [("Conseiller", f"Bonjour, merci de prendre le temps. J'aimerais valider quelques éléments de votre demande pour l'achat à {ville}."),
                 ("Client", "Oui, bien sûr, allez-y.")]
        faits_appel = []

        def ecart(type_, champ, description):
            attendus["signalements"].append({"id": f"E{len(attendus['signalements']) + 1}", "type": type_, "champ": champ,
                                             "description": description})

        # Courriel de base du client (pertinent, sans écart)
        self.courriel(adresse_c, "Documents pour ma demande",
                      f"Bonjour, voici les documents demandés pour ma demande hypothécaire. N'hésitez pas si vous avez besoin d'autre chose. {prenom}",
                      self.date_entre(debut, fin), attendus["courriels_pertinents"])

        if "don" in ecarts:
            montant_don = min(mise, r.randrange(10000, 40000, 1000))
            self.courriel(adresse_c, "Précision sur ma mise de fonds",
                          f"Bonjour, je voulais préciser que {argent(montant_don)} de ma mise de fonds viennent d'un don de mes parents. Le reste vient de mes économies.",
                          self.date_entre(debut, fin), attendus["courriels_pertinents"])
            ecart("contradiction", "mise_de_fonds", f"Don familial de {argent(montant_don)} non déclaré au formulaire")
            ecart("manquant", "document:lettre_de_don", "Lettre de don absente")
            attendus["points_attention"].append("provenance_mise_de_fonds")
        if "emploi" in ecarts:
            nouveau = r.choice(NOUVEAUX_EMPLOYEURS)
            faits_appel.append(("Conseiller", "Est-ce que votre situation d'emploi a changé depuis notre premier contact ?"))
            faits_appel.append(("Client", f"Oui, justement : j'ai accepté un poste chez {nouveau.replace(' (fictif)', '')}. Je commence dans trois semaines, avec une période de probation de trois mois."))
            ecart("contradiction", "emploi", f"Nouvel employeur annoncé à l'appel ({nouveau}), en probation")
            ecart("manquant", "document:lettre_emploi", "Lettre du nouvel employeur absente")
            attendus["points_attention"].append("stabilite_emploi")
        if "revenu" in ecarts:
            autre = round(revenu * r.choice([0.85, 0.9, 1.1, 1.15]) / 1000) * 1000
            faits_appel.append(("Conseiller", "Pouvez-vous me confirmer votre revenu annuel ?"))
            faits_appel.append(("Client", f"Autour de {argent(autre)} par année, à peu près."))
            ecart("contradiction", "revenus", f"Revenu de {argent(revenu)} au formulaire, environ {argent(autre)} selon l'appel")
        if "dette" in ecarts:
            type_d, paiement_pct, mini, maxi = r.choice(DETTES)
            solde = r.randrange(mini, maxi, 100)
            faits_appel.append(("Conseiller", "Avez-vous d'autres dettes que celles indiquées au formulaire ?"))
            faits_appel.append(("Client", f"Ah oui, j'oubliais : {type_d.lower()} avec un solde d'environ {argent(solde)}."))
            ecart("contradiction", "passifs", f"{type_d} (~{argent(solde)}) non déclaré au formulaire")
            attendus["points_attention"].append("passifs_non_declares")
        if "prix" in ecarts:
            nom_courtier, courriel_courtier = r.choice(COURTIERS_IMMO)
            autre_prix = prix + r.choice([-15000, -8000, 7000, 12000, 20000])
            self.courriel(courriel_courtier, f"{adresse.split(',')[0]}, {adresse.split(',')[1].strip()} – promesse d'achat acceptée",
                          f"Bonjour, je vous confirme que la promesse d'achat de {'Mme' if femme else 'M.'} {nom} sur le {adresse} a été acceptée "
                          f"au prix de {argent(autre_prix)}. La prise de possession est prévue au début de l'année. {nom_courtier}, courtier immobilier",
                          self.date_entre(debut, fin), attendus["courriels_pertinents"])
            ecart("contradiction", "propriete", f"Prix de {argent(prix)} au formulaire, {argent(autre_prix)} selon la promesse acceptée")
        if "locatif" in ecarts:
            faits_appel.append(("Client", "Petite chose : on pense louer le sous-sol pour aider à payer l'hypothèque."))
            ecart("contexte", "propriete", "Intention de louer une partie de la propriété, non déclarée (usage)")
            attendus["points_attention"].append("propriete_particuliere")
        if "avis_manquant" in ecarts:
            d["documents_deposes"] = [doc for doc in d["documents_deposes"] if doc["description"] != "Avis de cotisation 2024"]
            for i, doc in enumerate(d["documents_deposes"], start=1):
                doc["id"] = f"D{i}"
            ecart("manquant", "document:avis_de_cotisation", "Un seul avis de cotisation pour un travailleur autonome (deux années requises)")

        # Appel transcrit : tours de base + faits cachés + conclusion
        tours += faits_appel
        tours += [("Conseiller", "Parfait, merci. Je vous reviens avec les prochaines étapes."), ("Client", "Merci, bonne journée.")]
        locuteur_client = "Cliente" if femme else "Client"
        quand_appel = self.date_entre(debut, fin)
        appels = [{"id": "T1", "date": quand_appel.isoformat(), "type": "appel_client", "consentement_enregistrement": True,
                   "provenance": "nota_bene", "origine": "appel transcrit dans Nota Bene (enregistrement sur deux canaux)",
                   "tours": [{"id": f"T1-{i:02d}", "locuteur": locuteur_client if qui == "Client" else qui, "texte": texte}
                             for i, (qui, texte) in enumerate(tours, start=1)]}]

        attendus["points_attention"] = sorted(set(attendus["points_attention"]) & POINTS)
        attendus["_genere"] = {"ecarts": ecarts, "graine_dossier": numero}
        return d, appels, attendus, (prenom, nom, adresse_c)

    # ---------- Courriels sans rapport et pièges ----------

    def distracteurs(self, clients, nombre):
        r = self.r
        debut, fin = date(2026, 10, 1), date(2026, 11, 25)
        gabarits = [
            ("taux@preteur-exemple.ca", "Grille de taux de la semaine", "Bonjour à nos partenaires courtiers, voici la grille de taux en vigueur cette semaine."),
            ("infolettre@association-exemple.ca", "Infolettre – formation continue", "Inscrivez-vous à nos formations : conformité, cybersécurité et qualification."),
            ("soutien@logiciel-exemple.ca", "Maintenance planifiée", "Une maintenance de la plateforme est prévue dimanche de 2 h à 4 h."),
            ("evenements@chambre-exemple.ca", "Cocktail réseautage de décembre", "Joignez-vous à nous pour le cocktail annuel des professionnels de l'immobilier."),
        ]
        for _ in range(nombre):
            if r.random() < 0.45:
                de, objet, corps = r.choice(gabarits)
                self.courriel(de, objet, corps, self.date_entre(debut, fin))
            else:  # piège : un homonyme (même nom de famille qu'un client, autre personne, autre demande)
                _, nom, _ = r.choice(clients)
                prenom = r.choice(PRENOMS_F + PRENOMS_H)
                de = f"{sans_accents(prenom)}.{sans_accents(nom)}{r.randint(100, 999)}@exemple.ca"
                objet, corps = r.choice([
                    ("Renouvellement de mon hypothèque", f"Bonjour, je m'appelle {prenom} {nom}. Mon hypothèque arrive à échéance au printemps, pouvez-vous m'aider ?"),
                    ("Demande d'information", f"Bonjour, {prenom} {nom} ici. Je songe à acheter un premier condo l'an prochain. Quelles sont les étapes ?"),
                    ("Refinancement", f"Bonjour, c'est {prenom} {nom}. J'aimerais refinancer pour des rénovations. Êtes-vous disponible cette semaine ?"),
                ])
                self.courriel(de, objet, corps, self.date_entre(debut, fin))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--nombre", type=int, default=100)
    p.add_argument("--graine", type=int, default=2026)
    args = p.parse_args()

    boite_actuelle = json.loads(BOITE.read_text(encoding="utf-8"))
    d001 = [c for c in boite_actuelle["courriels"] if int(c["id"][1:]) <= 8]  # courriels faits à la main pour D-001
    g = Generateur(args.graine)
    g.boite = list(d001)
    g.no_courriel = len(d001)

    # On repart de zéro pour les dossiers générés (D-001 n'est jamais touché)
    for dossier_dir in (DOSSIERS, APPELS, ATTENDUS):
        for f in dossier_dir.glob("D-*.json"):
            if f.stem != "D-001":
                f.unlink()

    clients, adresses = [], {"marie-eve.tremblay@exemple.ca"}
    resume = {"ecarts": 0, "sans_ecart": 0}
    for numero in range(2, args.nombre + 2):
        d, appels, attendus, client = g.dossier(numero, adresses)
        clients.append(client)
        for chemin, contenu in ((DOSSIERS / f"{d['id']}.json", d), (APPELS / f"{d['id']}.json", appels),
                                (ATTENDUS / f"{d['id']}.json", attendus)):
            chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")
        resume["ecarts"] += len(attendus["signalements"])
        resume["sans_ecart"] += not attendus["signalements"]
    g.distracteurs(clients, nombre=max(20, args.nombre // 2))
    g.r.shuffle(g.boite[len(d001):])  # mélange les courriels générés (ceux de D-001 restent en tête)

    boite_actuelle["courriels"] = g.boite
    boite_actuelle["_note"] = ("Boîte courriel SIMULÉE du conseiller (données fictives). Courriels M1 à M8 faits à la main pour D-001 ; "
                               f"les autres sont générés par generation/generer_dossiers.py (graine {args.graine}), avec des courriels "
                               "sans rapport et des pièges (homonymes de clients). Dans la solution complète, Nota Bene se connecterait "
                               "à la vraie boîte (Outlook ou Gmail).")
    BOITE.write_text(json.dumps(boite_actuelle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{args.nombre} dossiers générés (D-002 à D-{args.nombre + 1:03d}) : {resume['ecarts']} écarts cachés, "
          f"{resume['sans_ecart']} dossiers sans écart ; {len(g.boite)} courriels dans la boîte.")


if __name__ == "__main__":
    main()
