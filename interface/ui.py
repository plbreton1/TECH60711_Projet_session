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
LUEUR = "radial-gradient(ellipse 110% 90% at 50% 0%, #174A78 0%, #0B2440 55%, #06182B 100%)"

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
PROVENANCES = {"boss": "Dossier BOSS", "nota_bene": "Ajouté dans Nota Bene"}

CSS = f"""
<style>
  .block-container {{ padding-top: 1.5rem; max-width: 1200px; }}
  [data-testid="stHeader"] {{ background: transparent; }}

  /* Barre latérale : la lueur marine, seul dégradé de l'interface */
  [data-testid="stSidebar"] > div:first-child {{ background: {LUEUR}; }}
  [data-testid="stSidebar"] code {{ color: {CREME}; }}

  /* Panneaux : st.container(border=True, key="panneau-...") */
  [class*="st-key-panneau"] {{ background: #FFFFFF; }}
  [class*="st-key-panneau-approbation"] {{ border-top: 3px solid {MARINE_700} !important; }}

  /* Ligne d'écart non sourcé : seul élément avec une bordure de couleur */
  [class*="st-key-nonsource"] {{ border-left: 3px solid {ROUGE}; padding-left: 12px; }}
  [class*="st-key-traite"] {{ opacity: .6; }}

  /* Chiffres tabulaires */
  [data-testid="stMetricValue"], .montant, .paire .val {{ font-variant-numeric: tabular-nums; }}

  /* Losanges */
  .etq {{ display:inline-block; font-size:11px; font-weight:600; line-height:16px; letter-spacing:.04em;
          text-transform:uppercase; padding:2px 6px; border-radius:3px; vertical-align:middle; white-space:nowrap; }}

  /* En-tête du dossier */
  .ariane {{ color:{PIERRE[500]}; font-size:12px; margin-bottom:2px; }}
  .entete {{ display:flex; align-items:center; justify-content:space-between; gap:16px; }}
  .entete .nom {{ font-size:22px; line-height:28px; font-weight:600; color:{MARINE_900}; }}
  .sous-titre {{ color:{PIERRE[500]}; font-size:14px; margin:4px 0 12px; }}
  .cle {{ font-family:"IBM Plex Mono", Consolas, monospace; font-weight:500; color:{MARINE_900}; }}
  .mono {{ font-family:"IBM Plex Mono", Consolas, monospace; }}

  /* Légende sous un titre de panneau */
  .legende {{ color:{PIERRE[500]}; font-size:12px; line-height:16px; margin:-4px 0 12px; }}

  /* Barre latérale : sections et paires libellé / valeur */
  .rail-titre {{ font-size:11px; font-weight:600; letter-spacing:.04em; text-transform:uppercase;
                 color:{PIERRE[400]}; margin:20px 0 6px; }}
  .paire {{ display:flex; justify-content:space-between; gap:12px; font-size:13px; padding:3px 0; }}
  .paire .lib {{ color:{PIERRE[300]}; }}
  .paire .val {{ color:{CREME}; text-align:right; }}

  /* Paires sur fond clair (récapitulatif d'approbation, reçu) */
  .paire.claire .lib {{ color:{PIERRE[500]}; }}
  .paire.claire .val {{ color:{MARINE_900}; }}

  /* Mesures sans boîte */
  .mesure .lib {{ display:block; color:{PIERRE[500]}; font-size:12px; }}
  .mesure .val {{ display:block; font-size:20px; line-height:28px; font-weight:500; font-variant-numeric: tabular-nums; }}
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
