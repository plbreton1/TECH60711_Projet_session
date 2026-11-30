"""Signature visuelle de Nota Bene : jetons, CSS et petits composants.

Référence : signature-visuelle-nota-bene.md (sections 6 à 9).
"""
import html
from datetime import datetime

import streamlit as st

# ---------- Jetons ----------
MARINE_900, MARINE_800, MARINE_700, MARINE_50 = "#0B2440", "#112F52", "#17406B", "#E8EEF5"
OR_FOND_CLAIR = "#A87C32"   # or-600 : graphique seulement, jamais pour du texte
OR_FOND_FONCE = "#C29545"   # or-500
CREME, IVOIRE = "#F3EEE2", "#F7F5F0"
PIERRE = {500: "#5A6573", 400: "#8C939C", 300: "#C9D1DA", 200: "#DED9CF", 100: "#EEEAE2"}
ROUGE, VERT = "#B42318", "#1E6B3A"

# Losanges : style -> (texte, fond)
ETIQUETTES = {
    "non_source":    ("#FFFFFF", "#B42318"),
    "contradiction": ("#B42318", "#FDECEA"),
    "manquant":      ("#8A5300", "#FFF3D6"),
    "contexte":      ("#1F4E85", "#E7EFF9"),
    "succes":        ("#1E6B3A", "#E4F2E8"),
    "neutre":        ("#3D4A57", "#EEEAE2"),
}
TYPES_ECART = {  # type renvoyé par le modèle -> (libellé, style, ordre de gravité)
    "contradiction": ("Contradiction", "contradiction", 1),
    "manquant": ("Manquant", "manquant", 2),
    "contexte": ("Contexte", "contexte", 3),
}
ICONES_SOURCE = {"F": "description", "P": "description", "C": "mail", "T": "call", "D": "attach_file", "N": "sticky_note_2"}
NOMS_TYPE = {"F": "Formulaire", "P": "Produit demandé", "C": "Courriel", "T": "Appel", "D": "Document", "N": "Note"}
PROVENANCES = {"boss": "Dossier BOSS", "boite_courriel": "Boîte courriel", "nota_bene": "Ajouté dans Nota Bene"}
STATUTS_FAIT = {"nouveau": ("Nouveau", "contexte"), "contradiction": ("Contradiction", "contradiction"), "confirme": ("Confirmé", "succes")}

CSS = f"""
<style>
  .block-container {{ padding-top: 1.75rem; max-width: 1200px; }}
  [data-testid="stHeader"] {{ background: transparent; }}

  /* Barre latérale claire */
  [data-testid="stSidebar"] {{ border-right: 1px solid #E1E7EF; }}

  /* Panneaux : st.container(border=True, key="panneau-...") */
  [class*="st-key-panneau"] {{ background: #FFFFFF; border-radius: 14px !important; border-color: #E1E7EF !important;
                               box-shadow: 0 1px 2px rgba(11,36,64,.04), 0 2px 8px rgba(11,36,64,.04); }}
  [class*="st-key-panneau-approbation"] {{ border-top: 3px solid {MARINE_700} !important; }}
  [class*="st-key-carte"] {{ border-radius: 10px !important; border-color: #E7E3DA !important; background:#FFFFFF; }}

  /* Ligne d'écart non sourcé : seul élément avec une bordure de couleur */
  [class*="st-key-nonsource"] {{ border-left: 3px solid {ROUGE}; padding-left: 12px; }}
  [class*="st-key-traite"] {{ opacity: .55; }}

  /* Chiffres tabulaires */
  .montant, .paire .val, .mesure .val {{ font-variant-numeric: tabular-nums; }}

  /* Losanges */
  .etq {{ display:inline-block; font-size:11px; font-weight:600; line-height:16px; letter-spacing:.04em;
          text-transform:uppercase; padding:2px 8px; border-radius:6px; vertical-align:middle; white-space:nowrap; }}

  /* En-tête du dossier */
  .ariane {{ color:{PIERRE[500]}; font-size:12px; margin-bottom:4px; }}
  .entete {{ display:flex; align-items:center; gap:12px; }}
  .entete .nom {{ font-size:26px; line-height:32px; font-weight:600; color:{MARINE_900}; letter-spacing:-.01em; }}
  .sous-titre {{ color:{PIERRE[500]}; font-size:14px; margin:6px 0 8px; }}
  .cle {{ font-family:"IBM Plex Mono", Consolas, monospace; font-weight:500; color:{MARINE_900};
          background:{PIERRE[100]}; padding:1px 6px; border-radius:4px; }}
  .mono {{ font-family:"IBM Plex Mono", Consolas, monospace; }}

  /* Légende sous un titre */
  .legende {{ color:{PIERRE[500]}; font-size:13px; line-height:18px; margin:-6px 0 14px; }}

  /* Barre latérale : sections et paires libellé / valeur */
  .rail-titre {{ font-size:11px; font-weight:600; letter-spacing:.06em; text-transform:uppercase;
                 color:{PIERRE[500]}; margin:22px 0 6px; }}
  .paire {{ display:flex; justify-content:space-between; gap:12px; font-size:13px; padding:4px 0;
            border-bottom:1px solid #F0EDE7; }}
  .paire:last-child {{ border-bottom:none; }}
  .paire .lib {{ color:{PIERRE[500]}; }}
  .paire .val {{ color:{MARINE_900}; font-weight:500; text-align:right; }}

  /* Mesures */
  .mesure {{ background:#F6F5F2; border-radius:10px; padding:10px 14px; }}
  .mesure .lib {{ display:block; color:{PIERRE[500]}; font-size:12px; }}
  .mesure .val {{ display:block; font-size:22px; line-height:30px; font-weight:600; color:{MARINE_900}; }}

  /* Frise des étapes : boutons ronds reliés par une ligne */
  [class*="st-key-pas-"] {{ position: relative; width: 100% !important; }}
  [class*="st-key-pas-"] .stButton, [class*="st-key-pas-"] button {{ width: 100%; }}
  [class*="st-key-pas-"] button {{ background: transparent !important; border: none !important; box-shadow: none !important;
                                   padding: 46px 4px 2px !important; min-height: 0 !important; position: relative; }}
  [class*="st-key-pas-"] button p {{ font-size: 13px; font-weight: 500; color: {PIERRE[500]}; }}
  [class*="st-key-pas-"] button:hover p {{ color: {MARINE_700}; }}
  [class*="st-key-pas-"] button::before {{ position: absolute; top: 2px; left: 50%; transform: translateX(-50%); z-index: 2;
      width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
      font: 600 14px "IBM Plex Mono", Consolas, monospace; background: #FFFFFF; color: {PIERRE[500]};
      border: 2px solid {PIERRE[200]}; box-sizing: border-box; }}
  [class*="st-key-pas-"]:not([class*="-5-"])::after {{ content: ""; position: absolute; top: 20px; height: 2px; z-index: 0;
      left: calc(50% + 24px); right: calc(-50% - 1rem + 24px); background: {PIERRE[200]}; }}
  [class*="st-key-pas-"][class*="-fait"]::after {{ background: {MARINE_700} !important; }}
  [class*="st-key-pas-"][class*="-fait"] button::before {{ background: {MARINE_700}; border-color: {MARINE_700}; color: #FFFFFF; }}
  [class*="st-key-pas-"][class*="-encours"] button::before {{ background: {MARINE_900}; border-color: {MARINE_900}; color: #FFFFFF;
      box-shadow: 0 0 0 4px rgba(194,149,69,.35); }}
  [class*="st-key-pas-"][class*="-encours"] button p {{ color: {MARINE_900}; font-weight: 600; }}
  /* Bandeau du dossier : la couleur de la marque en haut de page */
  .bandeau {{ background: {MARINE_900}; border-radius: 14px; padding: 20px 24px 18px; margin: 0 0 16px;
              border-bottom: 3px solid {OR_FOND_FONCE}; color: {CREME}; }}
  .b-haut {{ display:flex; justify-content:space-between; align-items:flex-start; gap:16px; }}
  .b-ariane {{ color:{PIERRE[300]}; font-size:12px; }}
  .b-ariane .mono {{ color:#FFFFFF; }}
  .b-nom {{ font-size:26px; line-height:34px; font-weight:600; color:#FFFFFF; letter-spacing:-.01em; }}
  .b-sous {{ color:{PIERRE[300]}; font-size:13px; margin-top:2px; }}
  .b-chiffres {{ display:flex; gap:10px; margin-top:16px; flex-wrap:wrap; }}
  .b-chiffre {{ flex:1; min-width:130px; background: rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.10);
                border-radius:10px; padding:8px 12px; }}
  .b-chiffre .lib {{ display:block; color:{PIERRE[300]}; font-size:12px; }}
  .b-chiffre .val {{ display:block; color:#FFFFFF; font-size:18px; line-height:26px; font-weight:600; font-variant-numeric: tabular-nums; }}

  /* Liste des clients (barre latérale) : boutons radio présentés en lignes */
  [class*="st-key-liste-clients"] [role="radiogroup"] {{ gap: 2px; }}
  [class*="st-key-liste-clients"] label[data-baseweb="radio"] {{ width:100%; padding:8px 10px; margin:0; border-radius:8px;
      border-left:3px solid transparent; cursor:pointer; transition: background .15s; }}
  [class*="st-key-liste-clients"] label[data-baseweb="radio"] > div:first-child {{ display:none; }}
  [class*="st-key-liste-clients"] label[data-baseweb="radio"]:hover {{ background:{MARINE_50}; }}
  [class*="st-key-liste-clients"] label[data-baseweb="radio"]:has(input:checked) {{ background:{MARINE_50};
      border-left-color:{OR_FOND_CLAIR}; }}
  [class*="st-key-liste-clients"] label[data-baseweb="radio"] p {{ font-weight:600; color:{MARINE_900}; }}

  /* Carte de la frise : les étapes se lisent comme des boutons */
  [class*="st-key-carte-frise"] {{ background:#FFFFFF; border:1px solid #E1E7EF; border-radius:14px; padding:12px 16px 6px; }}
  .frise-titre {{ font-size:12px; font-weight:600; color:{MARINE_900}; text-transform:uppercase; letter-spacing:.06em; }}
  .frise-titre span {{ text-transform:none; letter-spacing:0; font-weight:400; color:{PIERRE[500]}; }}
  [class*="st-key-pas-"] button {{ cursor:pointer; border-radius:10px !important; transition: background .15s; }}
  [class*="st-key-pas-"] button:hover {{ background:{MARINE_50} !important; }}
  [class*="st-key-pas-"] button:hover::before {{ border-color:{MARINE_700}; }}
  [class*="st-key-pas-"] button:hover p {{ text-decoration: underline; text-underline-offset: 3px; }}
  [class*="st-key-pas-"][class*="-afaire"] button::before {{ background:{MARINE_50}; border-color:#C5D3E3; color:{MARINE_700}; }}

  /* Titres de panneau en marine, onglets et mesures teintés */
  [class*="st-key-panneau"] h3 {{ color:{MARINE_900}; }}
  .mesure {{ background:{MARINE_50} !important; }}
</style>
"""


def appliquer_style():
    st.markdown(CSS, unsafe_allow_html=True)


def etiquette(texte, style="neutre"):
    fg, bg = ETIQUETTES[style]
    return f'<span class="etq" style="color:{fg};background:{bg}">{html.escape(texte)}</span>'


def type_cote(cote):
    return "F" if cote.startswith("F:") else "P" if cote.startswith("P:") else (cote[:1] or "?")


def puce(cote):
    """Puce de source en Markdown : icône du type + cote en chasse fixe (code en ligne stylé par le thème)."""
    return f":material/{ICONES_SOURCE.get(type_cote(cote), 'link')}: `{cote}`"


def puces(cotes):
    return " &nbsp; ".join(puce(c) for c in cotes or []) or "_aucune cote_"


def montant(n):
    try:
        return f"{int(n):,}".replace(",", " ") + " $"
    except (TypeError, ValueError):
        return str(n)


def paire(libelle, valeur, claire=False):
    classe = "paire claire" if claire else "paire"
    return f'<div class="{classe}"><span class="lib">{html.escape(str(libelle))}</span><span class="val">{valeur}</span></div>'


def mesure(libelle, valeur, couleur=None):
    style = f' style="color:{couleur}"' if couleur else ""
    return f'<div class="mesure"><span class="lib">{html.escape(libelle)}</span><span class="val"{style}>{valeur}</span></div>'


def legende(texte):
    st.markdown(f'<p class="legende">{texte}</p>', unsafe_allow_html=True)


def libelle_champ(champ):
    """« document:lettre_emploi » -> « Lettre emploi » ; « mise_de_fonds » -> « Mise de fonds »."""
    champ = (champ or "").split(":", 1)[-1].split(".")[0]
    propre = champ.replace("_", " ").strip()
    return propre[:1].upper() + propre[1:] if propre else "Dossier"


def pluriel(n, singulier, pluriel_=None):
    return f"{n} {singulier if n == 1 else (pluriel_ or singulier + 's')}"


def heure_qc(moment=None):
    moment = moment or datetime.now()
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juill.", "août", "sept.", "oct.", "nov.", "déc."]
    return f"{moment.day} {mois[moment.month - 1]} {moment.year}, {moment.hour} h {moment.minute:02d}"


def css_frise(etapes):
    """Numéro (ou crochet) dans le rond de chaque étape de la frise. etapes : liste de (rang, etat)."""
    regles = [f'.st-key-pas-{rang}-{etat} button::before {{ content: "{"✓" if etat == "fait" else rang}"; }}'
              for rang, etat in etapes]
    st.markdown("<style>" + "\n".join(regles) + "</style>", unsafe_allow_html=True)


def date_courte(iso):
    """« 2026-11-29T19:12 » -> « 29 nov. » (ou « 29 nov. 2025 » si ce n'est pas l'année en cours)."""
    try:
        moment = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return "—"
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juill.", "août", "sept.", "oct.", "nov.", "déc."]
    texte = f"{moment.day} {mois[moment.month - 1]}"
    return texte if moment.year == datetime.now().year else f"{texte} {moment.year}"


def pastille_statut(statut):
    """Statut du dossier dans la liste, en couleur (Markdown de Streamlit)."""
    couleur = {"Note approuvée": "green", "Analysé": "blue", "Brouillon rejeté": "gray"}.get(statut, "orange")
    return f":{couleur}[{statut}]"
