"""Nota Bene : interface du conseiller hypothécaire.

Parcours : choisir le dossier (barre latérale), puis suivre la frise
1 Ajout · 2 Consultation · 3 Analyse · 4 Consolidation · 5 Transmission.
"""
import os
from datetime import datetime

import requests
import streamlit as st

import ui

API = os.getenv("COPILOTE_URL", "http://localhost:8000")

st.set_page_config(page_title="Nota Bene", page_icon="static/favicon-32.png", layout="wide")
ui.appliquer_style()

ETAPES = [("ajout", "Ajout"), ("consultation", "Consultation"), ("analyse", "Analyse"),
          ("consolidation", "Consolidation"), ("transmission", "Transmission")]


# ---------- Accès au service ----------

def api(methode, chemin, **kwargs):
    try:
        rep = requests.request(methode, f"{API}{chemin}", timeout=kwargs.pop("timeout", 60), **kwargs)
    except requests.ConnectionError:
        st.error("Le service Nota Bene ne répond pas. Vérifiez que `docker compose up` tourne toujours, puis rechargez la page.")
        st.stop()
    if not rep.ok:
        try:
            detail = rep.json().get("detail", rep.text)
        except ValueError:
            detail = rep.text
        return None, detail
    return rep.json(), None


def etat(cle, defaut=None):
    return st.session_state.get(cle, defaut)


def aller_a(vue):
    st.session_state["vue"] = vue
    st.rerun()


def bouton_suivant(vue, texte):
    st.write("")
    if st.button(texte, icon=":material/arrow_forward:", key=f"suivant-{vue}"):
        aller_a(vue)


def dossier_modifie():
    """Un ajout change le dossier : l'analyse affichée ne reflète plus son contenu."""
    if etat("res"):
        st.session_state["analyse_perimee"] = True


# ---------- Barre latérale : le dossier ----------

dossiers, err = api("GET", "/dossiers")
if err or not dossiers:
    st.error(f"Aucun dossier disponible : {err or 'liste vide'}")
    st.stop()
sante, _ = api("GET", "/sante")
sante = sante or {"mode_llm": "inconnu", "modele": None}

with st.sidebar:
    st.markdown('<img src="app/static/nota-bene-logo-horizontal-fonce.svg" height="36" alt="Nota Bene">', unsafe_allow_html=True)
    st.markdown('<div class="rail-titre">Dossier</div>', unsafe_allow_html=True)
    choix = st.selectbox("Dossier", dossiers, format_func=lambda d: f"{d['id']} · {d['client']}", label_visibility="collapsed")
    if etat("dossier_id") != choix["id"]:  # nouveau dossier : on repart de zéro
        for cle in ("res", "decision", "analyse_perimee", "message"):
            st.session_state.pop(cle, None)
        st.session_state["dossier_id"] = choix["id"]
        st.session_state["vue"] = "ajout"

    dossier, _ = api("GET", f"/dossiers/{choix['id']}")
    sources, _ = api("GET", f"/dossiers/{choix['id']}/sources")
    sources = sources or {}
    f, prod = dossier["formulaire"], dossier["produit_demande"]

    st.markdown('<div class="rail-titre">Détails</div>', unsafe_allow_html=True)
    st.markdown("".join([
        ui.paire("Emprunteur", f["emprunteur"]["nom"]),
        ui.paire("Produit", prod["type"]),
        ui.paire("Terme", prod["terme"]),
        ui.paire("Montant demandé", ui.montant(prod["montant_demande"])),
        ui.paire("Prix d'achat", ui.montant(f["propriete"]["prix_achat"])),
    ]), unsafe_allow_html=True)

    def compte(type_):
        return len({c.split("-")[0] for c, s in sources.items() if s["type"] == type_})

    st.markdown('<div class="rail-titre">Sources au dossier</div>', unsafe_allow_html=True)
    st.markdown("".join([
        ui.paire("Courriels joints", compte("C")),
        ui.paire("Appels transcrits", compte("T")),
        ui.paire("Documents (BOSS)", compte("D")),
        ui.paire("Notes (BOSS)", compte("N")),
    ]), unsafe_allow_html=True)

    st.divider()
    if sante["mode_llm"] == "fictif":
        st.markdown(ui.etiquette("Mode fictif", "manquant"), unsafe_allow_html=True)
        st.caption("Réponses fixes, sans appel au modèle de langue.")
    else:
        st.markdown(ui.etiquette("Données synthétiques", "neutre"), unsafe_allow_html=True)
        st.caption(f"Modèle : `{sante.get('modele') or 'non défini'}`")

res = etat("res")
decision = etat("decision")
nb_ecarts = len(res["signalements"]) if res else 0
nb_traites = sum(bool(etat(f"traite_{res['brouillon_id']}_{i}")) for i in range(nb_ecarts)) if res else 0
releve, _ = api("GET", f"/dossiers/{choix['id']}/courriels/releve")

# ---------- En-tête du dossier ----------

if decision and decision["approuve"]:
    statut = ui.etiquette("Note approuvée", "succes")
elif decision:
    statut = ui.etiquette("Brouillon rejeté", "neutre")
elif not res:
    statut = ui.etiquette("À analyser", "neutre")
elif nb_ecarts and nb_traites == nb_ecarts:
    statut = ui.etiquette("Prêt à transmettre", "contexte")
else:
    statut = ui.etiquette("En consolidation", "contexte")

st.markdown(
    f'<div class="ariane">Dossiers / {choix["id"]}</div>'
    f'<div class="entete"><span class="nom">{f["emprunteur"]["nom"]}</span>{statut}</div>'
    f'<div class="sous-titre"><span class="cle">{choix["id"]}</span> &nbsp;{prod["type"]} · {prod["terme"]} · '
    f'<span class="montant">{ui.montant(prod["montant_demande"])}</span></div>',
    unsafe_allow_html=True)

# ---------- Frise des étapes (cliquable) ----------

st.session_state.setdefault("vue", "ajout")
vue = st.session_state["vue"]
faits = {
    "ajout": bool(releve) or bool(dossier.get("courriels")),
    "consultation": bool(res),
    "analyse": bool(res),
    "consolidation": bool(res) and nb_ecarts > 0 and nb_traites == nb_ecarts,
    "transmission": bool(decision),
}
etats = [(rang, "encours" if cle == vue else "fait" if faits[cle] else "afaire")
         for rang, (cle, _) in enumerate(ETAPES, start=1)]
ui.css_frise(etats)
colonnes = st.columns(5)
for (rang, etat_), (cle, nom), colonne in zip(etats, ETAPES, colonnes):
    with colonne:
        if st.button(nom, key=f"pas-{rang}-{etat_}"):
            aller_a(cle)

if etat("message"):
    st.success(st.session_state.pop("message"), icon=":material/check:")


def extraits(cotes):
    """Texte complet des sources citées, avec leur provenance."""
    for cote in cotes or []:
        trouves = [(k, v) for k, v in sources.items() if k == cote or k.startswith(cote + ".") or k.startswith(cote + "-")]
        if not trouves:
            st.markdown(f":red[`{cote}` introuvable au dossier]")
        for k, v in trouves:
            st.markdown(f"{ui.puce(k)} · *{ui.PROVENANCES.get(v['provenance'], v['provenance'])}*  \n{v['texte']}")


# ---------- 1 Ajout ----------

if vue == "ajout":
    with st.container(border=True, key="panneau-ajout"):
        st.subheader("Ce qui s'est dit hors de BOSS", anchor=False)
        ui.legende("BOSS ne capte ni vos courriels ni vos appels. Nota Bene les relève et les joint au dossier ; "
                   "chaque ajout reçoit une cote et devient une source de l'analyse.")
        t_courriel, t_appel = st.tabs([":material/mail: Boîte courriel", ":material/call: Appel avec le client"])

        with t_courriel:
            g, d = st.columns([3, 2])
            with g:
                st.markdown("Nota Bene parcourt votre boîte courriel et ne retient que les courriels qui concernent **ce dossier**, "
                            "même s'ils ne viennent pas du client, avec ce que chacun apporte.")
                st.caption("Boîte courriel simulée pour le prototype.")
            with d:
                if st.button("Parcourir la boîte courriel" if not releve else "Parcourir de nouveau",
                             icon=":material/travel_explore:", type="primary" if not releve else "secondary"):
                    with st.spinner("Lecture de la boîte courriel… (environ 10 à 30 s)"):
                        r, err = api("POST", f"/dossiers/{choix['id']}/courriels/releve", timeout=300)
                    if err:
                        st.error(f"Le relevé n'a pas abouti : {err}")
                    else:
                        st.rerun()
            if releve:
                retenus = releve["courriels"]
                a_joindre = [c for c in retenus if not c.get("cote")]
                st.caption(f"Relevé du {releve['date'].replace('T', ' à ')} · {ui.pluriel(releve['parcourus'], 'courriel parcouru', 'courriels parcourus')} · "
                           f"{ui.pluriel(len(retenus), 'retenu')} pour ce dossier")
                if not retenus:
                    st.caption("Aucun courriel ne concerne ce dossier.")
                for c in retenus:
                    with st.container(border=True, key=f"carte-{c['id']}"):
                        h, b = st.columns([4, 1])
                        h.markdown(f"**{c['objet']}**  \n:gray[{c['date']} · {c['de']}]")
                        if c.get("cote"):
                            b.markdown(ui.etiquette(f"Joint · {c['cote']}", "succes"), unsafe_allow_html=True)
                        elif b.button("Joindre", key=f"joindre-{c['id']}", icon=":material/add:"):
                            j, err = api("POST", f"/dossiers/{choix['id']}/courriels/joindre", json={"boite_id": c["id"]})
                            if err:
                                st.error(err)
                            else:
                                dossier_modifie()
                                st.session_state["message"] = f"Courriel joint au dossier sous la cote {j['id']}."
                                st.rerun()
                        if c.get("raison"):
                            st.caption(c["raison"])
                        for fait in c.get("faits", []):
                            libelle, style = ui.STATUTS_FAIT.get(fait["statut"], ("Nouveau", "contexte"))
                            cotes = f" &nbsp; {ui.puces(fait['cotes'])}" if fait.get("cotes") else ""
                            st.markdown(f"{ui.etiquette(libelle, style)} &nbsp; {fait['texte']}{cotes}", unsafe_allow_html=True)
                        with st.expander("Lire le courriel"):
                            st.markdown(c["corps"])
                if len(a_joindre) > 1 and st.button(f"Joindre les {len(a_joindre)} courriels retenus", icon=":material/done_all:"):
                    for c in a_joindre:
                        api("POST", f"/dossiers/{choix['id']}/courriels/joindre", json={"boite_id": c["id"]})
                    dossier_modifie()
                    st.session_state["message"] = f"{len(a_joindre)} courriels joints au dossier."
                    st.rerun()

        with t_appel:
            consentement = st.checkbox("Le client a consenti à l'enregistrement et à l'analyse de l'appel.")
            if not consentement:
                st.caption(":material/lock: Consentement requis pour enregistrer ou transcrire.")
            mode = st.radio("Source de l'audio", ["Enregistrer au micro", "Téléverser un fichier"], horizontal=True,
                            label_visibility="collapsed", disabled=not consentement)
            if mode == "Enregistrer au micro":
                audio = st.audio_input("Enregistrer l'appel", disabled=not consentement, label_visibility="collapsed")
            else:
                audio = st.file_uploader("Fichier audio", type=["wav", "mp3", "m4a", "ogg", "webm"],
                                         disabled=not consentement, label_visibility="collapsed")
            st.caption("L'appel est transcrit sur votre poste ; l'audio n'est ni envoyé ailleurs ni conservé.")
            if st.button("Transcrire l'appel", icon=":material/graphic_eq:", type="primary", disabled=not (consentement and audio)):
                with st.spinner("Transcription… La première fois, le modèle de transcription se télécharge (quelques minutes)."):
                    t, err = api("POST", f"/dossiers/{choix['id']}/appels", params={"consentement": "true"},
                                 data=audio.getvalue(), headers={"Content-Type": "application/octet-stream"}, timeout=900)
                if err:
                    st.error(f"La transcription n'a pas abouti : {err}")
                else:
                    dossier_modifie()
                    st.session_state["message"] = (f"{t['id']} ajouté au dossier · {ui.pluriel(len(t['tours']), 'segment')} · "
                                                   f"{t['duree_audio_s']} s d'audio transcrites en {t['duree_traitement_s']} s")
                    st.rerun()

    bouton_suivant("consultation", "Consulter le dossier")

# ---------- 2 Consultation ----------

elif vue == "consultation":
    with st.container(border=True, key="panneau-consultation"):
        st.subheader("Contenu du dossier", anchor=False)
        ui.legende("Toutes les sources que l'analyse lira, avec leur cote et leur provenance.")
        col_boss, col_nb = st.columns(2, gap="large")

        def liste(provenances, titre, colonne, vide):
            with colonne:
                st.markdown(f"**{titre}**")
                if "boss" in provenances:
                    with st.expander(":material/description: Formulaire et produit demandé"):
                        lignes = ["| Cote | Valeur |", "|---|---|"]
                        lignes += [f"| `{c}` | {s['texte']} |" for c, s in sources.items() if s["type"] in ("F", "P")]
                        st.markdown("\n".join(lignes))
                elements = {c: s for c, s in sources.items() if s["provenance"] in provenances and s["type"] not in ("F", "P")}
                if not elements:
                    st.caption(vide)
                groupes = {}  # les segments d'un même appel sous un seul dépliant
                for c, s in elements.items():
                    groupes.setdefault(c.split("-")[0] if s["type"] == "T" else c, []).append((c, s))
                for cle, items in groupes.items():
                    s0 = items[0][1]
                    titre_e = f":material/{ui.ICONES_SOURCE[s0['type']]}: `{cle}` · {ui.NOMS_TYPE[s0['type']]}"
                    if s0["provenance"] != "boss":
                        titre_e += f" · {ui.PROVENANCES.get(s0['provenance'], '')}"
                    if s0["type"] == "T":
                        titre_e += f" · {ui.pluriel(len(items), 'segment')}"
                    with st.expander(titre_e):
                        for c, s in items:
                            st.markdown(f"`{c}` {s['texte']}" if s0["type"] == "T" else s["texte"])

        liste({"boss"}, "Dossier BOSS", col_boss, "Aucun appel, note ou document.")
        liste({"boite_courriel", "nota_bene"}, "Ajouté dans Nota Bene", col_nb,
              "Rien pour l'instant : joignez des courriels ou transcrivez un appel à l'étape 1.")

    bouton_suivant("analyse", "Passer à l'analyse")

# ---------- 3 Analyse ----------

elif vue == "analyse":
    with st.container(border=True, key="panneau-analyse"):
        st.subheader("Analyse du dossier", anchor=False)
        ui.legende("Lecture du formulaire, des courriels joints, des appels, des notes et des documents, puis relevé des écarts "
                   "et rédaction du brouillon de note-client.")
        if etat("analyse_perimee"):
            st.warning("Le dossier a changé depuis la dernière analyse. Relancez l'analyse pour en tenir compte.", icon=":material/update:")
        if st.button("Analyser le dossier" if not res else "Relancer l'analyse", type="primary", icon=":material/manage_search:"):
            with st.spinner("Lecture du dossier et rédaction… (environ 20 à 60 s)"):
                r, err = api("POST", f"/dossiers/{choix['id']}/brouillon", timeout=300)
            if err:
                st.error(f"L'analyse n'a pas abouti : {err}")
                st.caption("Si le message concerne la clé, le modèle ou les crédits, vérifiez le fichier .env, puis relancez Docker. "
                           "Pour tester sans crédits : LLM_MODE=fictif.")
            else:
                st.session_state["res"] = r
                for cle in ("decision", "analyse_perimee"):
                    st.session_state.pop(cle, None)
                st.rerun()
        if res:
            st.write("")
            c = res["controles"]
            m = st.columns(4)
            m[0].markdown(ui.mesure("Écarts relevés", len(res["signalements"])), unsafe_allow_html=True)
            sans_source = c["elements_non_sources"]
            m[1].markdown(ui.mesure("Sans source", sans_source, ui.ROUGE if sans_source else ui.VERT), unsafe_allow_html=True)
            m[2].markdown(ui.mesure("Citations introuvables", c["citations_invalides"]), unsafe_allow_html=True)
            m[3].markdown(ui.mesure("Durée", f"{str(res['duree_s']).replace('.', ',')} s"), unsafe_allow_html=True)
        else:
            st.caption("Les écarts, la note et le résumé s'afficheront après l'analyse.")
    if res:
        bouton_suivant("consolidation", "Passer à la consolidation")

# ---------- 4 Consolidation ----------

elif vue == "consolidation":
    if not res:
        st.caption("Lancez d'abord l'analyse du dossier.")
        bouton_suivant("analyse", "Aller à l'analyse")
        st.stop()
    with st.container(border=True, key="panneau-consolidation"):
        g, d = st.columns([4, 1])
        g.subheader("Consolidation", anchor=False)
        if nb_ecarts:
            d.caption(f"{nb_traites} sur {nb_ecarts} traités")
        ui.legende("Réglez chaque écart avec le client, puis cochez-le.")
        gravite = lambda s: (0 if s.get("non_source") else 1, ui.TYPES_ECART.get(s.get("type"), ("", "", 9))[2])
        signalements = sorted(enumerate(res["signalements"]), key=lambda p: gravite(p[1]))
        if not signalements:
            st.caption("Aucun écart relevé.")
        for rang, (i, s) in enumerate(signalements):
            cle_case = f"traite_{res['brouillon_id']}_{i}"
            fait = bool(etat(cle_case))
            libelle, style, _ = ui.TYPES_ECART.get(s.get("type"), (s.get("type", "Écart"), "neutre", 9))
            cle_ligne = ("nonsource" if s.get("non_source") else "traite" if fait else "ecart") + f"-{i}"
            with st.container(key=cle_ligne):
                g, d = st.columns([5, 1])
                losanges = ui.etiquette(libelle, "neutre" if fait else style)
                if s.get("non_source"):
                    losanges = ui.etiquette("Non sourcé", "non_source") + " " + losanges
                g.markdown(f"{losanges} &nbsp; **{ui.libelle_champ(s.get('champ'))}**", unsafe_allow_html=True)
                d.checkbox("Traité", key=cle_case)
                st.markdown(s.get("description", ""))
                if s.get("action"):
                    st.markdown(f":material/arrow_forward: {s['action']}")
                if s.get("non_source"):
                    st.markdown(":red[Aucune cote valide. À vérifier ou retirer.]")
                st.markdown(ui.puces(s.get("sources")), unsafe_allow_html=True)
                with st.expander("Voir les extraits"):
                    extraits(s.get("sources"))
            if rang < len(signalements) - 1:
                st.divider()
        if nb_ecarts:
            st.progress(nb_traites / nb_ecarts)
    bouton_suivant("transmission", "Passer à la transmission")

# ---------- 5 Transmission ----------

elif vue == "transmission":
    if not res:
        st.caption("Lancez d'abord l'analyse du dossier.")
        bouton_suivant("analyse", "Aller à l'analyse")
        st.stop()
    with st.container(border=True, key="panneau-transmission"):
        st.subheader("Transmission au souscripteur", anchor=False)
        ui.legende("Corrigez au besoin le résumé et la note avant l'approbation.")
        gauche, droite = st.columns([2, 3], gap="large")
        with gauche:
            st.markdown("**Points d'attention**")
            if not res["points_attention"]:
                st.caption("Aucun point d'attention particulier.")
            for p in res["points_attention"]:
                hors = " " + ui.etiquette("Hors liste", "manquant") if p.get("hors_liste") else ""
                st.markdown(f"**{p.get('libelle')}**{hors}", unsafe_allow_html=True)
                st.markdown(p.get("constat", ""))
                st.markdown(ui.puces(p.get("sources")), unsafe_allow_html=True)
        with droite:
            resume = st.text_area("Résumé pour le souscripteur", res["resume"].get("texte", ""), height=180,
                                  key=f"resume_{res['brouillon_id']}")
            st.markdown(ui.puces(res["resume"].get("sources")), unsafe_allow_html=True)
        note = st.text_area("Brouillon de note-client", res["note_texte"], height=380, key=f"note_{res['brouillon_id']}")
        with st.expander("Sources par section"):
            for s in res["note"]:
                marque = " " + ui.etiquette("Non sourcé", "non_source") if s.get("non_source") else ""
                st.markdown(f"**{s['section']}**{marque}", unsafe_allow_html=True)
                extraits(s.get("sources"))

    # Panneau d'approbation : le seul endroit où l'on parle de contrôle humain
    with st.container(border=True, key="panneau-approbation"):
        if decision:
            if decision["approuve"]:
                e = decision["ecriture_boss"]
                st.markdown(ui.etiquette("Note approuvée", "succes"), unsafe_allow_html=True)
                st.markdown(
                    f'Écrite au dossier BOSS <span class="mono">{choix["id"]}</span> · Référence '
                    f'<span class="mono">{e["id"]}</span> · <span class="mono">{decision["heure"]}</span>  \n'
                    f'Approuvée par {decision["conseiller"]} · Brouillon modifié à {decision["ampleur_correction_note"]:.0%}',
                    unsafe_allow_html=True)
                st.caption("L'écart entre le brouillon et la note approuvée est conservé pour évaluer la qualité des brouillons.")
            else:
                st.markdown(ui.etiquette("Brouillon rejeté", "neutre"), unsafe_allow_html=True)
                st.markdown("Rien n'a été écrit dans BOSS.")
        else:
            st.subheader("Approbation", anchor=False)
            nb_sections = len(res["note"])
            couleur_traites = "#8A5300" if nb_traites < nb_ecarts else ui.MARINE_900
            st.markdown("".join([
                ui.paire("Destination", f'Dossier BOSS <span class="mono">{choix["id"]}</span>'),
                ui.paire("Contenu", f"Note-client ({ui.pluriel(nb_sections, 'section')}) et résumé pour le souscripteur"),
                ui.paire("Écarts traités", f'<span style="color:{couleur_traites}">{nb_traites} sur {nb_ecarts}</span>'),
            ]), unsafe_allow_html=True)
            st.write("")
            c1, c2 = st.columns(2)
            conseiller = c1.text_input("Conseiller responsable", "Conseiller test")
            commentaire = c2.text_input("Commentaire (facultatif)")
            st.markdown(f"<span style='color:{ui.MARINE_800}'>En approuvant, vous confirmez avoir relu la note. Elle sera écrite "
                        f"au dossier BOSS {choix['id']} en votre nom. Rien n'est écrit tant que vous n'approuvez pas.</span>",
                        unsafe_allow_html=True)
            if nb_ecarts > nb_traites:
                st.caption(f"{ui.pluriel(nb_ecarts - nb_traites, 'écart non coché', 'écarts non cochés')}. L'approbation reste possible.")
            b1, b2, _ = st.columns([2, 2, 3])
            for colonne, approuver in ((b1, True), (b2, False)):
                texte_b = "Approuver et écrire dans BOSS" if approuver else "Rejeter le brouillon"
                if colonne.button(texte_b, type="primary" if approuver else "secondary",
                                  icon=":material/check:" if approuver else ":material/close:"):
                    d, err = api("POST", f"/brouillons/{res['brouillon_id']}/decision",
                                 json={"conseiller": conseiller, "approuver": approuver, "note_texte": note,
                                       "resume_texte": resume, "commentaire": commentaire})
                    if err:
                        st.error(err)
                    else:
                        st.session_state["decision"] = {**d, "conseiller": conseiller, "heure": ui.heure_qc(datetime.now())}
                        st.rerun()
