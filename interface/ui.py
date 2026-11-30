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
  @font-face {{ font-family: "Lora"; font-weight: 600; font-style: normal;
                src: url("app/static/fonts/Lora-SemiBold.woff2") format("woff2"); }}

  .block-container {{ padding-top: 1.75rem; max-width: 1200px; }}
  [data-testid="stHeader"] {{ background: transparent; }}
  .mono {{ font-family:"IBM Plex Mono", Consolas, monospace; }}
  .legende {{ color:{PIERRE[500]}; font-size:13px; line-height:18px; margin:-6px 0 14px; }}

  /* ===== Barre latérale : bloc de marque marine, puis liste des clients ===== */
  [data-testid="stSidebar"] {{ border-right: 1px solid #E1E7EF; overflow-x: hidden; }}
  [data-testid="stSidebarContent"] {{ background: #FFFFFF; }}
  /* En-tête (bouton de repli) et bloc de marque restent fixes ; la liste défile dessous. */
  [data-testid="stSidebarHeader"] {{ background: {MARINE_900}; position: sticky; top: 0; z-index: 5;
                                      height: 3.75rem; min-height: 3.75rem; box-sizing: border-box; margin-bottom: 0;
                                      box-shadow: -60px 0 0 {MARINE_900}, 60px 0 0 {MARINE_900}; }}
  [data-testid="stSidebarHeader"] button, [data-testid="stSidebarHeader"] svg {{ color: {CREME} !important; }}
  [class*="st-key-rail-haut"],
  [data-testid="stLayoutWrapper"]:has(> [class*="st-key-rail-haut"]) {{
      position: sticky; top: 3.75rem; z-index: 4; background: #FFFFFF; }}
  [class*="st-key-rail-haut"] {{ padding-bottom: 10px; border-bottom: 1px solid #E1E7EF;
                                  box-shadow: -60px 0 0 #FFFFFF, 60px 0 0 #FFFFFF; }}
  .marque {{ background: {MARINE_900}; margin: -1.25rem -60px 8px; padding: 6px 60px 34px; }}
  .marque img {{ width: 172px; display: block; }}
  .rail-titre {{ font-size:11px; font-weight:600; letter-spacing:.06em; text-transform:uppercase;
                 color:{PIERRE[500]}; margin:4px 0 6px; }}

  [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {{ gap: 2px; }}
  [data-testid="stSidebar"] [data-testid="stRadio"] label {{ width:100%; padding:8px 10px; margin:0; border-radius:8px;
      border-left:3px solid transparent; cursor:pointer; transition: background .15s; }}
  /* Pas de pastille ronde : la ligne entière sert de bouton. */
  [data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child:not(:has(p)),
  [data-testid="stSidebar"] [data-testid="stRadio"] label > div:not(:has(p, [data-testid="stMarkdownContainer"])) {{ display:none !important; }}
  [data-testid="stSidebar"] [data-testid="stRadio"] label input {{ display:none; }}
  [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{ background:{MARINE_50}; }}
  [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{ background:{MARINE_50}; border-left-color:{OR_FOND_CLAIR}; }}
  [data-testid="stSidebar"] [data-testid="stRadio"] label p {{ font-weight:600; color:{MARINE_900}; }}

  /* ===== Le dossier : un onglet de chemise posé sur une feuille ===== */
  .dossier {{ margin: 0 0 18px; }}
  .onglet {{ display:inline-block; background:{MARINE_900}; color:{CREME}; border-radius:10px 10px 0 0;
             padding:7px 18px 6px; font-size:12px; letter-spacing:.12em; border-top:2px solid {OR_FOND_FONCE}; }}
  .onglet .mono {{ font-weight:500; }}
  .feuille {{ position:relative; overflow:hidden; background:#FBF8F1; border:1px solid #E6DCC6;
              border-radius:0 14px 14px 14px; padding:22px 26px 16px; box-shadow: 0 1px 2px rgba(11,36,64,.05); }}
  .toit-filigrane {{ position:absolute; right:-30px; top:-6px; width:300px; opacity:.13; pointer-events:none; }}
  .f-haut {{ display:flex; justify-content:space-between; align-items:flex-start; gap:20px; position:relative; }}
  .f-identite {{ border-left:3px solid {OR_FOND_CLAIR}; padding-left:14px; }}
  .f-nom {{ font-family:"Lora", Georgia, serif; font-weight:600; font-size:32px; line-height:38px; color:{MARINE_900}; }}
  .f-sous {{ color:{PIERRE[500]}; font-size:13px; margin-top:4px; }}
  .tampon {{ font-size:12px; font-weight:600; letter-spacing:.14em; text-transform:uppercase; padding:6px 12px;
             border:2px solid currentColor; outline:1px solid currentColor; outline-offset:2px; border-radius:3px;
             transform: rotate(-3deg); white-space:nowrap; margin:6px 6px 0 0; background:rgba(255,255,255,.55); }}
  .registre {{ display:grid; grid-template-columns: repeat(5, 1fr); margin-top:20px; border-top:1px solid #E6DCC6;
               position:relative; }}
  .registre > div {{ padding:12px 16px 4px; border-left:1px solid #E6DCC6; }}
  .registre > div:first-child {{ border-left:none; padding-left:0; }}
  .registre .lib {{ display:block; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:{PIERRE[500]}; }}
  .registre .val {{ display:block; font-size:22px; line-height:30px; font-weight:600; color:{MARINE_900};
                    font-variant-numeric: tabular-nums; }}
  .f-pied {{ color:{PIERRE[500]}; font-size:12px; margin-top:10px; position:relative; }}

  /* ===== Frise des étapes : chevrons accolés, comme le toit du logo ===== */
  /* La frise reste fixée en haut au défilement, avec l'essentiel du dossier. */
  [class*="st-key-carte-frise"],
  [data-testid="stLayoutWrapper"]:has(> [class*="st-key-carte-frise"]) {{
      position: sticky; top: 0; z-index: 999991; background: #EDF1F6; }}
  [class*="st-key-carte-frise"] {{ padding: 10px 0 12px; margin-bottom: 6px; border-bottom: 1px solid #DCE4EE;
                                    box-shadow: -32px 0 0 #EDF1F6, 32px 0 0 #EDF1F6; }}
  .frise-titre {{ display:flex; justify-content:space-between; align-items:baseline; gap:16px; flex-wrap:wrap;
                  font-size:12px; color:{PIERRE[500]}; margin-bottom:2px; }}
  .frise-titre b {{ color:{MARINE_900}; font-weight:600; }}
  .frise-client {{ font-size:14px; color:{MARINE_900}; }}
  .frise-client .nom {{ font-family:"Lora", Georgia, serif; font-weight:600; font-size:17px; }}
  .frise-client .mono {{ font-size:12px; color:{PIERRE[500]}; margin-right:8px; }}
  .frise-client .chiffres {{ color:{PIERRE[500]}; font-size:13px; margin-left:10px; }}
  [class*="st-key-carte-frise"] [data-testid="stHorizontalBlock"] {{ gap: 4px !important; }}
  [class*="st-key-pas-"] {{ width:100% !important; }}
  [class*="st-key-pas-"] .stButton, [class*="st-key-pas-"] button {{ width:100%; }}
  [class*="st-key-pas-"] button {{ min-height:46px; border:none !important; box-shadow:none !important; border-radius:0 !important;
      padding:0 26px !important; cursor:pointer; transition: filter .15s;
      clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%, 16px 50%); }}
  [class*="st-key-pas-1-"] button {{ clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%);
      border-radius: 10px 0 0 10px !important; }}
  [class*="st-key-pas-5-"] button {{ clip-path: polygon(0 0, 100% 0, 100% 100%, 0 100%, 16px 50%);
      border-radius: 0 10px 10px 0 !important; }}
  [class*="st-key-pas-"] button p {{ font-size:13px; font-weight:500; white-space:nowrap; }}
  [class*="st-key-pas-"][class*="-fait"] button {{ background:{MARINE_700} !important; }}
  [class*="st-key-pas-"][class*="-fait"] button p {{ color:{CREME}; }}
  [class*="st-key-pas-"][class*="-encours"] button {{ background:{OR_FOND_FONCE} !important; }}
  [class*="st-key-pas-"][class*="-encours"] button p {{ color:{MARINE_900}; font-weight:700; }}
  [class*="st-key-pas-"][class*="-afaire"] button {{ background:#DCE4EE !important; }}
  [class*="st-key-pas-"][class*="-afaire"] button p {{ color:{MARINE_700}; }}
  [class*="st-key-pas-"] button:hover {{ filter: brightness(1.1); }}
  [class*="st-key-pas-"] button:hover p {{ text-decoration: underline; text-underline-offset: 3px; }}

  /* ===== Panneaux ===== */
  [class*="st-key-panneau"] {{ background:#FFFFFF; border-radius:14px !important; border-color:#E1E7EF !important;
                               box-shadow: 0 1px 2px rgba(11,36,64,.04), 0 2px 8px rgba(11,36,64,.04); }}
  [class*="st-key-panneau"] h3 {{ color:{MARINE_900}; }}
  [class*="st-key-panneau-approbation"] {{ border-top: 3px solid {MARINE_700} !important; }}
  [class*="st-key-carte-M"] {{ border-radius:10px !important; border-color:#E1E7EF !important; background:#FFFFFF; }}
  [class*="st-key-nonsource"] {{ border-left: 3px solid {ROUGE}; padding-left: 12px; }}
  [class*="st-key-traite"] {{ opacity: .55; }}

  /* ===== Petits composants ===== */
  .etq {{ display:inline-block; font-size:11px; font-weight:600; line-height:16px; letter-spacing:.04em;
          text-transform:uppercase; padding:2px 8px; border-radius:6px; vertical-align:middle; white-space:nowrap; }}
  .paire {{ display:flex; justify-content:space-between; gap:12px; font-size:13px; padding:4px 0; border-bottom:1px solid #F0EDE7; }}
  .paire:last-child {{ border-bottom:none; }}
  .paire .lib {{ color:{PIERRE[500]}; }}
  .paire .val {{ color:{MARINE_900}; font-weight:500; text-align:right; font-variant-numeric: tabular-nums; }}
  .mesure {{ background:{MARINE_50}; border-radius:10px; padding:12px 16px; margin-bottom:14px; min-height:78px;
              box-sizing:border-box; }}
  .mesure .lib {{ display:block; color:{PIERRE[500]}; font-size:12px; }}
  .mesure .val {{ display:block; font-size:22px; line-height:30px; font-weight:600; color:{MARINE_900};
                  font-variant-numeric: tabular-nums; }}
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


TOIT_SVG = ('<svg class="toit-filigrane" viewBox="8 9 32 11.5" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
            '<path d="M8.0,20.0 L24.0,9.5 L40.0,20.0 L24.0,13.9 Z" fill="#A87C32"/></svg>')
COULEURS_TAMPON = {"succes": "#1E6B3A", "contexte": "#1F4E85", "neutre": "#5A6573", "manquant": "#8A5300"}


def tampon(texte, style="neutre"):
    return f'<div class="tampon" style="color:{COULEURS_TAMPON.get(style, "#5A6573")}">{html.escape(texte)}</div>'
