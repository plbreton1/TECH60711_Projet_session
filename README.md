# Nota Bene — prototype

Prototype du travail de session TECH 60711 (HEC Montréal). Nota Bene aide le conseiller hypothécaire à **consolider** un dossier (faits tirés des échanges, informations manquantes, contradictions), puis à le **transmettre** au souscripteur (note-client et résumé avec points d'attention). Le conseiller relit, corrige et approuve ; seule une note approuvée est écrite dans BOSS.

> Données entièrement synthétiques. BOSS est simulé par une API factice.

## Essayer le prototype en 5 minutes

Seul prérequis : [Docker Desktop](https://www.docker.com/products/docker-desktop/) installé et démarré.

1. Dans le dossier du projet, copier `.env.example` sous le nom `.env`.
2. Choisir le mode dans `.env` :
   - **sans clé** : `LLM_MODE=fictif`. Tout le parcours fonctionne, mais l'analyse renvoie une réponse fixe : elle ne démontre pas l'IA ;
   - **avec l'IA** : `LLM_MODE=openai`, votre propre clé (https://platform.openai.com/api-keys) dans `OPENAI_API_KEY` et le nom exact d'un modèle (https://platform.openai.com/docs/models) dans `OPENAI_MODEL`.
3. Lancer, dans un terminal ouvert dans le dossier du projet :

   ```bash
   docker compose up --build
   ```

   La première fois, comptez quelques minutes. C'est prêt quand le terminal affiche `You can now view your Streamlit app`.
4. Ouvrir http://localhost:8501. Choisir le dossier dans la barre latérale (un dossier par client), puis suivre la frise des 5 étapes en haut de la page (chaque étape est cliquable) :
   1. **Ajout** : ce qui s'est dit hors de BOSS. *Boîte courriel* : Nota Bene parcourt une boîte courriel simulée, ne retient que les courriels qui concernent le dossier et indique ce que chacun apporte (fait nouveau, contradiction, confirmation) ; on les joint au dossier. *Appel* : cocher le consentement, puis s'enregistrer ou téléverser un fichier ;
   2. **Consultation** : voir toutes les sources du dossier, séparées entre « Dossier BOSS » et « Ajouté dans Nota Bene », chacune avec sa cote (`C1`, `T1-02`…) ;
   3. **Analyse** : lancer l'analyse ;
   4. **Consolidation** : parcourir les écarts relevés, leurs cotes et leurs extraits, et les cocher une fois réglés ;
   5. **Transmission** : corriger le résumé et la note, puis approuver pour écrire la note dans le faux BOSS.
5. Pour arrêter : `Ctrl + C` dans le terminal, puis `docker compose down`.

À savoir :
- La boîte courriel simulée (`copilote/simulation/boite_courriel.json`) contient les courriels de tous les dossiers, des courriels sans rapport et des pièges. Pour D-001, 3 courriels sont pertinents, dont un de la courtière immobilière, qui ne vient pas de la cliente ; M8 est un homonyme à écarter. Nota Bene fait d'abord une recherche large (nom, courriel, adresse, employeur), puis le modèle trie par le sens. BOSS ne stocke ni les courriels ni les appels : c'est pourquoi ils sont à part.
- D-001 est un dossier fictif dans lequel nous avons caché 6 écarts (don des parents non déclaré, changement d'emploi, revenu différent, carte de crédit omise, deux lettres manquantes). En mode `openai`, Nota Bene devrait les relever.
- La première transcription télécharge le modèle Whisper (quelques centaines de Mo, une seule fois). Un appel de deux minutes se transcrit en environ une minute. Pour aller plus vite : `WHISPER_MODEL=base` dans `.env`.
- Le fichier `.env` contient votre clé : il ne doit jamais être versionné (il est exclu par `.gitignore`).

## Comment ça fonctionne

0. Nota Bene parcourt la boîte courriel du conseiller et retient, par le sens, les courriels qui concernent le dossier ; le conseiller les joint au dossier. Le conseiller peut aussi enregistrer ou téléverse un appel avec le client, après avoir confirmé son consentement. L'appel est transcrit **localement** par Whisper : l'audio ne quitte pas le poste. BOSS ne capte pas les appels ; c'est une valeur ajoutée de Nota Bene.
1. Nota Bene lit le dossier dans le faux BOSS (formulaire, produit, notes, documents) et y ajoute les courriels joints depuis la boîte courriel et les appels transcrits. Les notes restent dans BOSS, seule source pour les notes.
2. Le LLM produit les signalements, les points d'attention, le résumé et le brouillon de note. Chaque élément cite ses sources.
3. Nota Bene vérifie les sources citées : un élément sans source valide est marqué « non sourcé » (garde-fou contre les informations inventées).
4. Le conseiller corrige dans l'interface, puis approuve ou rejette.
5. Si la note est approuvée, elle est écrite dans le faux BOSS. L'ampleur de la correction est enregistrée pour évaluer la qualité des brouillons.

## Architecture

```
interface (Streamlit, :8501) ──► copilote (FastAPI, :8000) ──► faux BOSS (FastAPI, :8001)
                                      │
                                      ├──► transcription (Whisper local, :8002)
                                      └──► API OpenAI (LLM)
```

| Dossier | Contenu |
|---|---|
| `faux_boss/` | API factice et dossiers synthétiques (`data/dossiers/*.json`) |
| `copilote/` | Service principal de Nota Bene (nom technique : copilote). `boss_adaptateur.py` est le **seul** module qui connaît BOSS. |
| `copilote/noyau.py` | Sources citables, messages au LLM, contrôles, mesures (Python standard) |
| `copilote/config/` | Gabarit de note, points d'attention et prompt système (provisoires) |
| `transcription/` | Service Whisper local (faster-whisper, sur le processeur) |
| `interface/` | Écran du conseiller (Streamlit) : identité visuelle Nota Bene dans `ui.py`, `.streamlit/config.toml` et `static/` |
| `copilote/simulation/` | Boîte courriel simulée et appels déjà transcrits (données synthétiques) |
| `generation/` | Générateur des dossiers synthétiques |
| `mesures/` | Bonnes réponses de chaque dossier (`attendus/`), script et environnement de mesure |
| `tests/` | Tests du cœur, sans réseau ni LLM |

## Correspondance avec les requis fonctionnels

| Requis | Dans le prototype |
|---|---|
| RF-01 Extraction des courriels et documents | Oui |
| RF-02 Transcription des appels | Oui : enregistrement ou fichier audio, Whisper local. D-001 contient aussi un appel déjà transcrit. |
| RF-03 Brouillon de note-client | Oui |
| RF-04 Traçabilité des sources | Oui, avec vérification automatique des citations |
| RF-05 / RF-06 Manques et contradictions | Oui |
| RF-07 Résumé pour le souscripteur | Oui |
| RF-10 / RF-12 Lecture et écriture BOSS | Simulées (faux BOSS) |
| RF-11 Relecture et approbation | Oui |
| RF-15 Journal d'audit | Partiel (`copilote/data/journal_audit.jsonl`) |
| RF-16 Capture des corrections | Oui (`copilote/data/corrections/`) |
| RF-13 Consentement | Partiel : case obligatoire avant toute transcription |
| RF-17 Temps de réponse | Mesuré et affiché |

## Limites et écarts avec la solution complète

- **BOSS simulé** : le format des dossiers est une hypothèse, à ajuster à la liste réelle des champs BOSS. Seul `boss_adaptateur.py` changerait.
- **Boîte courriel simulée** : un fichier de courriels fictifs. La vraie connexion (Outlook ou Gmail, avec l'autorisation du conseiller) fait partie de la vision complète.
- **Pas de connexion au système téléphonique** : le conseiller enregistre ou téléverse l'appel. La connexion directe (Teams, centrale téléphonique) fait partie de la vision complète.
- **Locuteurs non identifiés** : Whisper découpe l'appel en segments horodatés sans savoir qui parle. Les sources sont donc citées par horodatage (ex. « T2-04 (01:32) »).
- **Consentement simplifié** : une case à cocher, sans preuve conservée ni gestion de la durée de conservation de l'audio.
- **Pas d'authentification** (RF-14).
- **Fournisseur de LLM** : OpenAI pour le prototype, avec des données synthétiques. Le choix pour la production dépend de la Loi 25 et du lieu d'hébergement des données.
- **Gabarit, points d'attention et prompt provisoires** : à valider par l'équipe et, idéalement, par des souscripteurs.
- **Peu de dossiers** : les mesures de performance sont indicatives, pas statistiquement solides.
- **Le contrôle des sources vérifie qu'une source existe, pas qu'elle appuie vraiment l'affirmation.** C'est pourquoi la relecture humaine reste obligatoire.

## Comment nous avons obtenu les chiffres du rapport

Cette section n'est pas nécessaire pour essayer le prototype. Elle documente comment nous avons mesuré la performance de Nota Bene.

### Les données synthétiques

`generation/generer_dossiers.py` génère 100 dossiers fictifs (D-002 à D-101) avec une graine fixe : relancer le script redonne exactement les mêmes dossiers. D-001 est le dossier fait à la main pour la démo et n'est jamais modifié.

- Profils variés : salariés, travailleurs autonomes, revenus à commission, 15 villes, mises de fonds de 5 % à 25 %.
- De 0 à 4 écarts cachés par dossier, tirés au hasard (don familial non déclaré, changement d'emploi, revenu différent, dette omise, prix différent selon la courtière immobilière, intention de louer, avis de cotisation manquant). Environ 15 % des dossiers n'ont aucun écart, pour mesurer les fausses alertes.
- Pour chaque dossier : un appel déjà transcrit, avec les locuteurs identifiés (comme un enregistrement sur deux canaux), et des courriels dans la boîte simulée. La boîte contient aussi des courriels sans rapport et des pièges : des homonymes de clients.
- Les « bonnes réponses » (écarts cachés, points d'attention attendus, courriels pertinents) sont écrites automatiquement dans `mesures/attendus/`. Elles ne sont jamais envoyées à Nota Bene.

Limite : des dossiers générés par gabarits sont moins variés que de vrais dossiers ; les résultats sont donc probablement optimistes.

### L'environnement de mesure

Les mesures tournent avec le même code, mais dans un **environnement séparé** (`docker-compose.mesures.yml`) dont les données sont dans `mesures/donnees/`. La démo n'est jamais modifiée. Arrêter d'abord la démo (`docker compose down`), puis :

```bash
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml up --build -d
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml run --rm mesures --limite 10
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml run --rm mesures
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml down
```

La deuxième commande fait un essai sur 10 dossiers (pour estimer le coût), la troisième mesure tous les dossiers. Options : `--parallele 4` (4 dossiers à la fois, beaucoup plus rapide), `--dossiers D-001,D-002`, `--repetitions 3`. Avant de relancer une série complète, vider `mesures/donnees/` pour repartir de zéro.

Pour chaque dossier, le script fait ce que ferait le conseiller : repérer les courriels du dossier, les ajouter, puis lancer l'analyse. Il mesure :
- le **tri des courriels** : rappel (courriels pertinents retenus) et précision (courriels retenus qui sont vraiment pertinents) ;
- le **rappel des écarts** : part des écarts cachés que Nota Bene relève ;
- la **précision des écarts** : part des écarts relevés qui correspondent à un écart caché (les autres sont des fausses alertes) ;
- le rappel et la précision des **points d'attention** ;
- le nombre d'éléments **non sourcés**, à garder à zéro : l'erreur la plus grave est une information inventée ;
- les **jetons consommés**, pour calculer le coût réel par dossier.

Les résultats sont enregistrés dans `mesures/resultats.json` (résumé et détail par dossier).

Si la règle de comptage change, on recalcule à partir des brouillons déjà produits, sans nouvel appel au modèle (gratuit) :

```bash
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml run --rm --entrypoint python mesures /mesures/recalculer.py --donnees /mesures/donnees
```

### Le rapport de KPI

```bash
docker compose -p nb-mesures -f docker-compose.yml -f docker-compose.mesures.yml run --rm --entrypoint python mesures /mesures/rapport.py
```

Il produit `mesures/rapport_kpi.html` (à ouvrir dans un navigateur) : écarts relevés par dossier, écarts cachés retrouvés (au total et par catégorie), part des signalements justes et fausses alertes, part des écarts vus hors de BOSS (dans un appel ou un courriel), éléments non sourcés, temps économisé et délai évité par dossier, coût par dossier.

Le temps et le coût reposent sur `mesures/hypotheses.json` : des **hypothèses de l'équipe** (minutes de rédaction, minutes par aller-retour évité, etc.), à valider auprès de conseillers et à présenter comme telles.

Tests du cœur, sans réseau ni LLM : `python -m unittest discover tests`
