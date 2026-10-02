#!/usr/bin/env python3
"""
Générateur de schémas draw.io par commande vocale.

Usage :
  1. Lance ce script : python voice_diagram.py
  2. Appuie sur Entrée pour activer le micro
  3. Décris ton schéma en français
  4. Le fichier .drawio s'ouvre automatiquement dans draw.io
"""

import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

# Force UTF-8 sur le terminal Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import speech_recognition as sr
from google import genai
from google.genai import types

# ── Configuration ──────────────────────────────────────────────────────────────
SAVE_DIR = Path(__file__).parent / "schemas"
DRAWIO_EXE = r"C:\Program Files\draw.io\draw.io.exe"
LANGUAGE = "fr-FR"

SYSTEM_PROMPT = """\
Tu génères du XML draw.io valide à partir d'une description verbale de schéma.

Réponds UNIQUEMENT avec ce JSON (sans markdown, sans texte autour) :
{
  "filename": "nom_court_sans_espaces",
  "title": "Titre lisible du schéma",
  "xml": "<mxGraphModel ...>...</mxGraphModel>"
}

=== RÈGLES XML DRAW.IO ===

Structure minimale :
<mxGraphModel dx="1422" dy="762" grid="1" gridSize="10" pageWidth="1654" pageHeight="1169">
  <root>
    <mxCell id="0"/>
    <mxCell id="1" parent="0"/>
    ...tables et connexions ici...
  </root>
</mxGraphModel>

Table (swimlane) :
<mxCell id="T1" value="NOM_TABLE"
  style="swimlane;fontStyle=1;align=center;startSize=26;fillColor=COULEUR;strokeColor=STROKE;fontSize=12;"
  vertex="1" parent="1">
  <mxGeometry x="X" y="Y" width="200" height="HAUTEUR" as="geometry"/>
</mxCell>

Attribut (enfant de la table) :
<mxCell id="A11" value="PK  id_table"
  style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=6;fontSize=11;fontStyle=1;"
  vertex="1" parent="T1">
  <mxGeometry y="26" width="200" height="22" as="geometry"/>
</mxCell>
<!-- attributs suivants : y=48, y=70, y=92, y=114... (+=22 à chaque fois) -->
<!-- attributs normaux : même style sans fontStyle=1 -->
<!-- attributs FK : préfixe "FK  " dans le value, sans fontStyle=1 -->

Hauteur de table = 26 + (nb_attributs × 22) + 10

Connexion FK → PK :
<mxCell id="E1" value="" style="edgeStyle=orthogonalEdgeStyle;rounded=0;endArrow=open;endFill=0;"
  edge="1" source="T_source" target="T_cible" parent="1">
  <mxGeometry relative="1" as="geometry"/>
</mxCell>

=== COULEURS ===
- Table de faits    : fillColor=#ffe6cc  strokeColor=#d6b656
- Dimension princ.  : fillColor=#dae8fc  strokeColor=#6c8ebf
- Sous-dimension    : fillColor=#d5e8d4  strokeColor=#82b366

=== POSITIONNEMENT ===
Schéma en étoile → fait au centre (550,350), dims à 280px autour
Schéma en flocon → fait au centre (700,420), dims à 300px, sous-dims à 250px des dims
MCD / autre        → adapte au contexte décrit

=== IDs ===
Tables : T1, T2, T3...
Attributs : A11, A12... (premiers chiffres = numéro table)
Connexions : E1, E2, E3...

Génère TOUTES les tables et TOUTES les connexions demandées.
"""


def listen() -> str:
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("  Micro actif — parle maintenant...", flush=True)
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = recognizer.listen(source, timeout=20, phrase_time_limit=60)
    print("  Transcription en cours...", flush=True)
    return recognizer.recognize_google(audio, language=LANGUAGE)


def generate(description: str) -> tuple[str, str, str]:
    client = genai.Client()
    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents=description,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=8000,
            temperature=0.2,
        ),
    )
    raw = response.text.strip()
    # Retire les balises markdown si Gemini en met
    if raw.startswith("```"):
        lines = raw.split("\n")
        end = -1 if lines[-1].strip() == "```" else len(lines)
        raw = "\n".join(lines[1:end])
    data = json.loads(raw)
    return data["filename"], data["title"], data["xml"]


def save_and_open(filename: str, xml: str) -> Path:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = SAVE_DIR / f"{filename}_{ts}.drawio"
    path.write_text(xml, encoding="utf-8")

    if os.path.exists(DRAWIO_EXE):
        subprocess.Popen([DRAWIO_EXE, str(path)])
        print("  Ouvert dans draw.io !", flush=True)
    else:
        print(f"  draw.io introuvable. Fichier : {path}", flush=True)
    return path


def check_api_key() -> bool:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        print("⚠  GEMINI_API_KEY non définie.")
        print("   Lance d'abord dans le terminal :")
        print('   $env:GEMINI_API_KEY = "AIza..."')
        print()
        print("   Clé gratuite sur : https://aistudio.google.com/app/apikey")
        print()
        return False
    os.environ["GEMINI_API_KEY"] = key
    return True


def main():
    print()
    print("╔══════════════════════════════════════════════════╗")
    print("║    Générateur de Schémas — Commande Vocale       ║")
    print("╚══════════════════════════════════════════════════╝")
    print()
    print("Exemples de ce que tu peux dire :")
    print('  "Crée un schéma en étoile avec une table faits_ventes,')
    print('   et des dimensions temps, produit, client et vendeur"')
    print()
    print('  "Fais un schéma en flocon pour un labo pharma avec des')
    print('   dimensions médecin, produit, secteur et temps"')
    print()
    print('  "Génère un MCD avec les entités client, commande et produit"')
    print()

    if not check_api_key():
        return

    while True:
        print("─" * 50)
        try:
            input("  [Entrée] pour parler  |  [Ctrl+C] pour quitter\n")
        except (KeyboardInterrupt, EOFError):
            print("\n  Au revoir !")
            break

        try:
            text = listen()
            print(f'\n  Tu as dit : "{text}"')
            print("  Génération du schéma par Gemini...", flush=True)

            filename, title, xml = generate(text)
            print(f"  Schéma : {title}")

            path = save_and_open(filename, xml)
            print(f"  Fichier : {path.name}")

        except KeyboardInterrupt:
            print("\n  Au revoir !")
            break
        except sr.WaitTimeoutError:
            print("  Aucun son détecté — réessaie.")
        except sr.UnknownValueError:
            print("  Parole non comprise — réessaie.")
        except sr.RequestError as e:
            print(f"  Erreur Google STT : {e}")
            print("  Vérifie ta connexion internet.")
        except json.JSONDecodeError:
            print("  Erreur de génération — réessaie avec une description plus claire.")
        except Exception as e:
            if "API_KEY" in str(e).upper() or "401" in str(e):
                print("  Clé API Gemini invalide — vérifie GEMINI_API_KEY.")
                break
            print(f"  Erreur inattendue : {e}")


if __name__ == "__main__":
    main()
