-- =========================================================
-- Projet BI NASA NEO : chargement de Dim_Danger et Fait_Survol
-- Prerequis : Dim_Date (13 106 lignes) et Dim_Objet (34 163 lignes)
--             deja charges par SSIS depuis neo_close_approaches.csv
-- Ordre : PARTIE 0 dans SSMS -> flux SSIS "Charger Stg_Survol"
--         -> PARTIES 1 a 4 dans SSMS
-- Le script est rejouable (il vide Fait_Survol et Dim_Danger avant).
-- =========================================================

-- =========================================================
-- PARTIE 0 : table de staging (a executer AVANT le flux SSIS)
-- Tout en texte : la conversion se fait ensuite en SQL avec des
-- formats explicites, donc independante de la langue du serveur.
-- =========================================================
USE NEO_BI;
GO
IF OBJECT_ID('dbo.Stg_Survol') IS NOT NULL DROP TABLE dbo.Stg_Survol;
CREATE TABLE dbo.Stg_Survol (
    des    NVARCHAR(50) NULL,
    cd     NVARCHAR(50) NULL,   -- ex. '1990-01-01 01:05:00'
    dist   NVARCHAR(50) NULL,   -- distance nominale en UA
    v_rel  NVARCHAR(50) NULL,   -- vitesse relative en km/s
    h      NVARCHAR(50) NULL    -- magnitude absolue
);
GO

-- =========================================================
-- STOP ICI : lancer le flux SSIS qui remplit Stg_Survol,
-- puis verifier : SELECT COUNT(*) FROM Stg_Survol;  -> 72 671
-- =========================================================


-- =========================================================
-- PARTIE 1 : remise a zero (rend le script rejouable)
-- =========================================================
USE NEO_BI;
GO
TRUNCATE TABLE Fait_Survol;                 -- pas de FK pointant vers elle
IF EXISTS (SELECT 1 FROM Dim_Danger)
BEGIN
    DELETE FROM Dim_Danger;
    DBCC CHECKIDENT ('Dim_Danger', RESEED, 0);  -- les id repartent de 1
END
GO

-- =========================================================
-- PARTIE 2 : diametre estime de chaque objet a partir de h
-- Formule standard : D(km) = 1329 / sqrt(albedo) * 10^(-h/5)
--   albedo 0.25 -> 2658 * 10^(-h/5)  (diametre min, objet clair)
--   albedo 0.05 -> 5943 * 10^(-h/5)  (diametre max, objet sombre)
-- C'est la meme convention que NeoWs (estimated_diameter min/max).
-- ATTENTION : POWER(10.0, x) renvoie un DECIMAL(3,1) -> on force FLOAT.
-- =========================================================
WITH h_objet AS (
    SELECT des, AVG(TRY_CONVERT(FLOAT, NULLIF(h, ''))) AS h_moy
    FROM Stg_Survol
    GROUP BY des
)
UPDATE o
SET diametre_min_km = ROUND(2658.0 * POWER(CAST(10 AS FLOAT), -h.h_moy / 5.0), 4),
    diametre_max_km = ROUND(5943.0 * POWER(CAST(10 AS FLOAT), -h.h_moy / 5.0), 4)
FROM Dim_Objet o
JOIN h_objet h ON h.des = o.designation
WHERE h.h_moy IS NOT NULL;
GO

-- =========================================================
-- PARTIE 3 : Dim_Danger (dimension fourre-tout)
-- Toutes les combinaisons : 2 x 4 x 4 = 32 lignes
-- =========================================================
INSERT INTO Dim_Danger (est_pha, tranche_distance, tranche_taille)
SELECT p.v, d.v, t.v
FROM       (VALUES (0), (1)) AS p(v)
CROSS JOIN (VALUES (N'< 0.01 UA'), (N'0.01-0.05 UA'), (N'0.05-0.10 UA'), (N'0.10-0.20 UA')) AS d(v)
CROSS JOIN (VALUES (N'< 50 m'), (N'50-150 m'), (N'> 150 m'), (N'inconnu')) AS t(v);
GO

-- =========================================================
-- PARTIE 4 : Fait_Survol
-- est_pha (critere officiel : MOID <= 0.05 UA et h <= 22) :
--   CAD ne donne pas la MOID, mais une distance de survol <= 0.05 UA
--   prouve que MOID <= 0.05 UA. Un objet ayant au moins un survol
--   <= 0.05 UA avec h <= 22 remplit donc le critere PHA.
--   (Limite : un PHA sans survol aussi proche sur 1990-2026 reste a 0.)
-- tranche_taille : diametre "typique" (albedo 0.14) = 3552 * 10^(-h/5)
-- =========================================================
WITH src AS (
    SELECT
        s.des,
        TRY_CONVERT(DATE,  LEFT(s.cd, 10), 23)   AS d,      -- style 23 = yyyy-mm-dd, sans ambiguite
        TRY_CONVERT(FLOAT, NULLIF(s.dist,  ''))  AS dist,
        TRY_CONVERT(FLOAT, NULLIF(s.v_rel, ''))  AS v_rel,
        TRY_CONVERT(FLOAT, NULLIF(s.h,     ''))  AS h
    FROM Stg_Survol s
),
objet AS (
    SELECT des,
           MAX(CASE WHEN dist <= 0.05 AND h <= 22 THEN 1 ELSE 0 END) AS est_pha,
           AVG(h) AS h_moy
    FROM src
    GROUP BY des
),
calc AS (
    SELECT
        src.*,
        ob.est_pha,
        CASE WHEN src.dist < 0.01 THEN N'< 0.01 UA'
             WHEN src.dist < 0.05 THEN N'0.01-0.05 UA'
             WHEN src.dist < 0.10 THEN N'0.05-0.10 UA'
             ELSE                      N'0.10-0.20 UA' END AS tranche_distance,
        CASE WHEN ob.h_moy IS NULL THEN N'inconnu'
             WHEN 3552.0 * POWER(CAST(10 AS FLOAT), -ob.h_moy / 5.0) < 0.05 THEN N'< 50 m'
             WHEN 3552.0 * POWER(CAST(10 AS FLOAT), -ob.h_moy / 5.0) < 0.15 THEN N'50-150 m'
             ELSE N'> 150 m' END AS tranche_taille
    FROM src
    JOIN objet ob ON ob.des = src.des
    WHERE src.d IS NOT NULL AND src.dist IS NOT NULL AND src.v_rel IS NOT NULL
)
INSERT INTO Fait_Survol (id_objet, id_date, id_danger, distance_min_ua,
                         vitesse_relative_km_s, magnitude_absolue, source_chargement)
SELECT o.id_objet, dd.id_date, g.id_danger, c.dist, c.v_rel, c.h, N'CAD_HISTORIQUE'
FROM calc c
JOIN Dim_Objet  o  ON o.designation      = c.des
JOIN Dim_Date   dd ON dd.date_complete   = c.d
JOIN Dim_Danger g  ON g.est_pha          = c.est_pha
                  AND g.tranche_distance = c.tranche_distance
                  AND g.tranche_taille   = c.tranche_taille;
GO

-- =========================================================
-- VERIFICATIONS
-- =========================================================
-- 1) Doit valoir 72 671 (meme nombre que Stg_Survol)
SELECT (SELECT COUNT(*) FROM Stg_Survol) AS lignes_csv,
       (SELECT COUNT(*) FROM Fait_Survol) AS lignes_faits;

-- 2) Les jours 13 a 31 doivent etre presents (le bug du PBIX de Ryan les perdait)
SELECT d.jour, COUNT(*) AS nb
FROM Fait_Survol f JOIN Dim_Date d ON d.id_date = f.id_date
GROUP BY d.jour ORDER BY d.jour;

-- 3) Repartition du danger
SELECT g.est_pha, g.tranche_distance, g.tranche_taille, COUNT(*) AS nb
FROM Fait_Survol f JOIN Dim_Danger g ON g.id_danger = f.id_danger
GROUP BY g.est_pha, g.tranche_distance, g.tranche_taille
ORDER BY g.est_pha DESC, g.tranche_distance, g.tranche_taille;
