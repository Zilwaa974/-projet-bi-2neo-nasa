# Projet BI — NASA NEO

Projet BI 3IA IPSA 2025-2026. Thématique : survols d'objets géocroiseurs (Near Earth Objects), pour appuyer des décisions de surveillance planétaire (voir `01_Documentation/Plan de projet BI - NASA NEO.docx` pour le détail complet : cas d'usage, matrice du bus décisionnel, schéma en étoile).

## Structure du dépôt

```
01_Documentation/  -> sujet (99-projet BI.pptx), descriptif, plan de projet (version finale : cas d'usage, matrice du bus, grille de décision, nettoyage, retex), schéma en étoile (drawio)
02_Extraction/     -> fetch_neo.py (API CAD -> neo_close_approaches.csv) et exploration/ (tests API, tableau de bord local)
03_SQL/            -> create_schema.sql (schéma en étoile) et charger_danger_faits.sql (staging -> Dim_Danger + Fait_Survol)
04_SSIS/           -> projet SSIS « Système d'aide a la décision » (Dim_Date, Dim_Objet, Stg_Survol depuis le CSV)
05_SSAS/           -> projet SSAS ProjetMultidimensionnel1 (cube Cube_NEO)
06_Power_BI/       -> rapport Power BI
neo_close_approaches.csv -> données extraites (local, exclu de git, lu par SSIS à la racine)
.env.example       -> modèle de configuration (à copier en .env)
```

Chaîne de traitement : `fetch_neo.py` -> CSV -> SSIS (dimensions + staging) -> `charger_danger_faits.sql` -> SQL Server `NEO_BI` -> cube SSAS -> Power BI.

## 1. Mettre en place le `.env`

Chaque membre du groupe a besoin de sa propre clé API NeoWs pour `02_Extraction/exploration/test_apis.py` (le reste de la chaîne n'en a pas besoin). Cette clé ne doit **jamais** être commitée sur GitHub.

1. Va sur [api.nasa.gov](https://api.nasa.gov), remplis le formulaire (nom + email) — la clé s'affiche instantanément, gratuite, aucune carte bancaire.
2. À la racine du dépôt, copie `.env.example` en `.env` :
   ```
   cp .env.example .env
   ```
3. Ouvre `.env` et remplace `colle_ta_cle_ici` par ta clé :
   ```
   NEOWS_API_KEY=ta_vraie_cle
   ```
4. `.env` est déjà listé dans `.gitignore` : il reste sur ta machine, jamais sur GitHub. Seul `.env.example` (sans vraie clé) est versionné.

## 2. Installer les dépendances

```
pip install requests python-dotenv
```

## 3. Lancer le tableau de bord en direct

```
cd 02_Extraction/exploration
python launch_dashboard.py
```

Ce script :
- démarre un petit serveur local sur `http://localhost:8000` ;
- ouvre automatiquement `dashboard_live.html` dans ton navigateur ;
- relaie les appels à l'API JPL SBDB (Close-Approach Data, CAD) côté serveur Python — **pas** côté navigateur, car cette API refuse les appels directs depuis une page web (pas d'en-tête CORS, testé et confirmé).

Laisse la fenêtre du terminal ouverte tant que tu utilises la page. `Ctrl+C` arrête le serveur.

## 4. Comprendre l'interface du tableau de bord

| Élément | Rôle |
| --- | --- |
| **Date min / Date max** | La plage de dates sur laquelle chercher des survols. Par défaut : 30 jours avant/après aujourd'hui. |
| **Distance max (UA)** | Ne garde que les survols plus proches que cette distance, en unités astronomiques (0.05 UA ≈ 7,5 millions de km). Plus la valeur est petite, moins d'objets, mais plus proches. |
| **Charger les données** | Envoie la plage choisie au serveur local, qui interroge l'API et renvoie les résultats à jour — jamais de données en cache. |
| **Cartes de statistiques** | *Survols trouvés* (total sur la plage), *à moins de 0.01 UA* (les plus proches), *vitesse moy.* (km/s), *approche la plus proche* (UA) — une vue rapide avant de regarder le détail. |
| **Tableau** | Une ligne par survol, triée par distance croissante. Colonnes : désignation de l'objet (`des` dans l'API), date et heure du survol, distance minimale, vitesse relative, magnitude absolue (plus la magnitude est basse, plus l'objet est gros/brillant). |
| **Pastille « proche / normal »** | Seuil arbitraire (< 0.01 UA) choisi pour illustrer une alerte, **pas** une classification officielle de danger — l'API CAD ne fournit pas de champ de dangerosité (voir note plus bas). |

## 5. Les autres scripts

**`02_Extraction/exploration/test_apis.py`** — script de test/exploration des deux API (CAD et NeoWs), utilisé pour valider le format des données avant de construire l'ETL. Pas nécessaire pour faire tourner le tableau de bord, utile pour comprendre d'où viennent les champs.

**`03_SQL/create_schema.sql`** — crée le schéma en étoile dans SQL Server (`Dim_Objet`, `Dim_Date`, `Dim_Danger`, `Fait_Survol`). Chaque colonne est commentée avec sa source exacte (API + champ).

## 6. Relancer toute la chaîne (SQL Server → SSIS → SSAS → Power BI)

1. **Extraction** : `python 02_Extraction/fetch_neo.py` (lancé depuis la racine) génère `neo_close_approaches.csv` à la racine (72 671 survols, 1990-2026, distance ≤ 0,2 UA).
2. **Schéma** : exécuter `03_SQL/create_schema.sql` dans SSMS (instance `localhost\MYSQL_PROJET`, base `NEO_BI`).
3. **Staging** : exécuter la **partie 0** de `03_SQL/charger_danger_faits.sql` (crée `Stg_Survol`).
4. **SSIS** : ouvrir `04_SSIS/.../Système d'aide a la décision.slnx`, exécuter les flux `Charger Dim_Date`, `Charger Dim_Objet` et `Charger Stg_Survol` (vérifier le chemin du CSV dans le gestionnaire de connexions de fichiers plats).
5. **Transformation** : exécuter les **parties 1 à 4** de `03_SQL/charger_danger_faits.sql` (diamètres, `Dim_Danger`, `Fait_Survol`) ; les requêtes de vérification à la fin doivent donner 72 671.
6. **SSAS** : ouvrir `05_SSAS/ProjetMultidimensionnel1/ProjetMultidimensionnel1.slnx`, vérifier la source de données `NEO BI.ds` (serveur `localhost\MYSQL_PROJET`, *Trust Server Certificate* = True), puis **Déployer** vers l'instance Analysis Services `localhost`. Le compte `NT SERVICE\MSSQLServerOLAPService` doit avoir `db_datareader` sur `NEO_BI`.
7. **Power BI** : ouvrir `06_Power_BI/POWER_BI_NEO.pbix` (connexion directe au cube `Cube_NEO` sur `localhost`).

## 7. Choix et limites à connaître

- **Une seule source : CAD.** Elle ne fournit ni diamètre ni statut PHA. Le **diamètre** est estimé depuis la magnitude `h` (D = 1329/√albédo × 10^(−h/5), albédo 0,25 et 0,05 : même convention que NeoWs). Un objet est **PHA** s'il a au moins un survol à ≤ 0,05 UA avec `h` ≤ 22 (condition suffisante du critère officiel MOID ≤ 0,05 UA ; un PHA jamais passé aussi près entre 1990 et 2026 n'est pas détecté).
- **Dates** : `cd` est chargé en texte puis converti avec un format explicite (`TRY_CONVERT(DATE, …, 23)`), car un `CAST` en `DATETIME` sur un serveur en français inverse jour et mois.
- **Lecture des résultats** : la hausse des survols depuis 2005 reflète surtout les progrès de la détection (les survols d'objets PHA restent stables) ; 2026 ne contient que les passages prévus d'objets déjà connus.
- **Documentation complète** (cas d'usage, matrice du bus, grille de décision, nettoyage, retour d'expérience) : `01_Documentation/Plan de projet BI - NASA NEO.docx` ; schéma : `01_Documentation/schema_etoile_NEO.drawio`.
