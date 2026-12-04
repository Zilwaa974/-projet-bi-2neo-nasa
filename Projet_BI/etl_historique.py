"""
ETL historique : JPL SBDB CAD API (1990-2026) → SQL Server (schéma en étoile NEO_BI).

Étapes :
    1. Appel CAD API  → DataFrame (survols bruts)
    2. Appel NeoWs    → dict cache {designation: diametre, pha, classe}
    3. Tronquage + chargement des tables Stg_CAD / Stg_NeoWs
    4. Exécution de transform_staging_to_star.sql (staging → étoile)

Usage (direct ou via SSIS Execute Process Task) :
    python etl_historique.py
    python etl_historique.py --date-min 2020-01-01 --date-max 2026-12-31
    python etl_historique.py --skip-neows   # test rapide sans enrichissement
"""

import argparse
import os
import re
import sys
import time

import pandas as pd
import pyodbc
import requests
from dotenv import load_dotenv

load_dotenv()

NEOWS_API_KEY = os.environ.get("NEOWS_API_KEY", "DEMO_KEY")
SQL_SERVER    = os.environ.get("SQL_SERVER",   r"(localdb)\MSSQLLocalDB")
SQL_DATABASE  = os.environ.get("SQL_DATABASE", "NEO_BI")

# Délai entre requêtes NeoWs (secondes) pour respecter le rate limit
# DEMO_KEY : 30 req/h → 1 req/2 min (trop lent pour many pages → limite max_pages)
# Clé perso : 1000 req/h → 1 req/3.6 s
_NEOWS_SLEEP = 4.0 if NEOWS_API_KEY == "DEMO_KEY" else 3.6


# =============================================================================
# 1. FETCH CAD
# =============================================================================
def fetch_cad(date_min: str, date_max: str, dist_max: str) -> pd.DataFrame:
    url = "https://ssd-api.jpl.nasa.gov/cad.api"
    params = {
        "date-min": date_min,
        "date-max": date_max,
        "dist-max": dist_max,
        "fullname": "true",
    }
    print(f"[CAD] Appel API {date_min} → {date_max}, dist-max={dist_max} UA...")
    r = requests.get(url, params=params, timeout=120)
    r.raise_for_status()
    raw = r.json()
    print(f"[CAD] {raw['count']} survols reçus.")

    df = pd.DataFrame(raw["data"], columns=raw["fields"])

    for col in ["dist", "dist_min", "dist_max", "v_rel", "v_inf", "h"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Format API : "1990-Jan-01 01:05"
    df["cd"] = pd.to_datetime(df["cd"], format="%Y-%b-%d %H:%M")

    return df


# =============================================================================
# 2. FETCH NEOWS (enrichissement)
# =============================================================================
def fetch_neows_enrichissement(designations: set, max_pages: int = 50) -> dict:
    """
    Parcourt NeoWs browse (max_pages × 20 objets) et renvoie
    {designation: {diametre_min_km, diametre_max_km, classe_orbitale, est_pha}}.

    Avec DEMO_KEY : max_pages conseillé ≤ 10 (rate limit 30 req/h).
    Avec clé perso : max_pages = 200 pour couvrir ~4 000 objets.
    """
    if NEOWS_API_KEY == "DEMO_KEY":
        print("[NeoWs] Attention : DEMO_KEY détecté, enrichissement limité à 10 pages.")
        max_pages = min(max_pages, 10)

    url = "https://api.nasa.gov/neo/rest/v1/neo/browse"
    cache: dict = {}
    remaining = set(designations)

    print(f"[NeoWs] Enrichissement de {len(designations)} désignations (max {max_pages} pages)...")

    for page in range(max_pages):
        if not remaining:
            break

        try:
            r = requests.get(url, params={"page": page, "size": 20, "api_key": NEOWS_API_KEY}, timeout=30)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"[NeoWs] Erreur page {page} : {e}", file=sys.stderr)
            time.sleep(5)
            continue

        objects = r.json().get("near_earth_objects", [])
        if not objects:
            break

        for obj in objects:
            des = obj.get("designation", "")
            if des in remaining:
                diam = obj.get("estimated_diameter", {}).get("kilometers", {})
                cache[des] = {
                    "diametre_min_km": diam.get("estimated_diameter_min"),
                    "diametre_max_km": diam.get("estimated_diameter_max"),
                    "classe_orbitale": (obj.get("orbital_data") or {})
                                       .get("orbit_class", {}).get("orbit_class_type"),
                    "est_pha": 1 if obj.get("is_potentially_hazardous_asteroid") else 0,
                }
                remaining.discard(des)

        time.sleep(_NEOWS_SLEEP)

        if (page + 1) % 10 == 0:
            print(f"[NeoWs] Page {page + 1} — {len(cache)}/{len(designations)} enrichis.")

    print(f"[NeoWs] Terminé : {len(cache)}/{len(designations)} objets enrichis "
          f"({len(remaining)} sans données NeoWs → diamètre NULL, PHA=0).")
    return cache


# =============================================================================
# 3. CHARGEMENT STAGING
# =============================================================================
def _connect() -> pyodbc.Connection:
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str, autocommit=False)


def _none(val):
    """Convertit pandas NaN/NaT en None (pyodbc → SQL NULL)."""
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return val


def load_staging(df_cad: pd.DataFrame, enrichissement: dict) -> None:
    conn = _connect()
    cur  = conn.cursor()

    print("[SQL] Tronquage des tables staging...")
    # Stg_CAD en premier car Stg_NeoWs n'a pas de FK vers elle
    cur.execute("TRUNCATE TABLE Stg_CAD")
    cur.execute("TRUNCATE TABLE Stg_NeoWs")

    # --- Stg_NeoWs ---
    print(f"[SQL] Chargement Stg_NeoWs ({len(enrichissement)} lignes)...")
    if enrichissement:
        cur.fast_executemany = True
        cur.executemany(
            "INSERT INTO Stg_NeoWs (designation, diametre_min_km, diametre_max_km, classe_orbitale, est_pha) "
            "VALUES (?,?,?,?,?)",
            [
                (des, d["diametre_min_km"], d["diametre_max_km"], d["classe_orbitale"], d["est_pha"])
                for des, d in enrichissement.items()
            ],
        )

    # --- Stg_CAD ---
    print(f"[SQL] Chargement Stg_CAD ({len(df_cad)} lignes)...")
    rows = [
        (
            _none(row["des"]),
            _none(row.get("fullname")),
            _none(row.get("orbit_id")),
            row["cd"].to_pydatetime(),       # pandas Timestamp → datetime Python
            _none(row["dist"]),
            _none(row.get("dist_min")),
            _none(row.get("dist_max")),
            _none(row.get("v_rel")),
            _none(row.get("v_inf")),
            _none(row.get("h")),
            _none(row.get("t_sigma_f")),
        )
        for _, row in df_cad.iterrows()
    ]
    cur.fast_executemany = True
    cur.executemany(
        "INSERT INTO Stg_CAD (des, fullname, orbit_id, cd, dist, dist_min, dist_max, "
        "v_rel, v_inf, h, t_sigma_f) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )

    conn.commit()
    conn.close()
    print("[SQL] Staging chargé.")


# =============================================================================
# 4. TRANSFORMATION STAGING → ÉTOILE
# =============================================================================
def run_transform() -> None:
    sql_path = os.path.join(os.path.dirname(__file__), "sql", "transform_staging_to_star.sql")
    with open(sql_path, encoding="utf-8") as f:
        sql = f.read()

    # Découpe sur GO (ligne seule, insensible à la casse)
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", sql, flags=re.MULTILINE | re.IGNORECASE)]

    conn = _connect()
    cur  = conn.cursor()

    for batch in batches:
        if batch:
            cur.execute(batch)

    conn.commit()
    conn.close()
    print("[SQL] Transformation staging → étoile terminée.")


# =============================================================================
# MAIN
# =============================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ETL historique NEO CAD → SQL Server NEO_BI")
    parser.add_argument("--date-min",    default="1990-01-01", help="Date de début (YYYY-MM-DD)")
    parser.add_argument("--date-max",    default="2026-12-31", help="Date de fin (YYYY-MM-DD)")
    parser.add_argument("--dist-max",    default="0.2",        help="Distance max en UA")
    parser.add_argument("--max-pages",   default=50, type=int, help="Pages NeoWs browse (20 objets/page)")
    parser.add_argument("--skip-neows",  action="store_true",  help="Sauter l'enrichissement NeoWs")
    args = parser.parse_args()

    # 1. CAD
    df_cad = fetch_cad(args.date_min, args.date_max, args.dist_max)

    # 2. NeoWs
    if args.skip_neows:
        print("[NeoWs] Enrichissement ignoré (--skip-neows).")
        enrichissement = {}
    else:
        designations  = set(df_cad["des"].dropna().unique())
        enrichissement = fetch_neows_enrichissement(designations, max_pages=args.max_pages)

    # 3. Staging
    load_staging(df_cad, enrichissement)

    # 4. Étoile
    run_transform()

    print("\nETL historique terminé avec succès.")
