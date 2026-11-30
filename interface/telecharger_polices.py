"""Télécharge les polices IBM Plex et Lora (licence SIL OFL) à la construction de l'image Docker.

Elles sont servies localement par l'application. Si le téléchargement échoue (pas de réseau),
l'interface utilise les polices de secours (Arial, Consolas, Georgia) : rien ne bloque.
"""
import pathlib
import urllib.request

BASE = "https://cdn.jsdelivr.net/npm/@fontsource/{famille}@5.1.0/files/{famille}-latin-{graisse}-normal.woff2"
POLICES = {
    "IBMPlexSans-Regular": ("ibm-plex-sans", 400),
    "IBMPlexSans-Medium": ("ibm-plex-sans", 500),
    "IBMPlexSans-SemiBold": ("ibm-plex-sans", 600),
    "IBMPlexMono-Regular": ("ibm-plex-mono", 400),
    "IBMPlexMono-Medium": ("ibm-plex-mono", 500),
    "Lora-SemiBold": ("lora", 600),
}
dossier = pathlib.Path(__file__).parent / "static" / "fonts"
dossier.mkdir(parents=True, exist_ok=True)
for nom, (famille, graisse) in POLICES.items():
    cible = dossier / f"{nom}.woff2"
    if cible.exists():
        continue
    try:
        with urllib.request.urlopen(BASE.format(famille=famille, graisse=graisse), timeout=10) as rep:
            cible.write_bytes(rep.read())
        print(f"Police téléchargée : {nom}")
    except Exception as e:  # pas de réseau : on garde les polices de secours
        print(f"Police non téléchargée ({nom}) : {e}")
