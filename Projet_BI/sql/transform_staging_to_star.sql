USE NEO_BI;
GO

-- =========================================================
-- Transformation staging → schéma en étoile
-- Toutes les colonnes Stg_CAD sont VARCHAR : TRY_CAST explicite
-- pour éviter les erreurs de conversion implicite varchar→numeric
-- =========================================================

-- ---------------------------------------------------------
-- 1. Dim_Objet
-- ---------------------------------------------------------
INSERT INTO Dim_Objet (designation, diametre_min_km, diametre_max_km, classe_orbitale)
SELECT DISTINCT
    s.des,
    n.diametre_min_km,
    n.diametre_max_km,
    n.classe_orbitale
FROM Stg_CAD s
LEFT JOIN Stg_NeoWs n ON n.designation = s.des
WHERE NOT EXISTS (
    SELECT 1 FROM Dim_Objet d WHERE d.designation = s.des
);
GO

-- ---------------------------------------------------------
-- 2. Dim_Date
-- TRY_CAST(cd AS DATETIME) : évite l'erreur d'implict varchar→date
-- ---------------------------------------------------------
WITH CdParsed AS (
    SELECT DISTINCT TRY_CAST(cd AS DATETIME) AS d_cd
    FROM Stg_CAD
    WHERE TRY_CAST(cd AS DATETIME) IS NOT NULL
)
INSERT INTO Dim_Date (id_date, date_complete, jour, mois, annee, trimestre, jour_semaine)
SELECT DISTINCT
    YEAR(d_cd) * 10000 + MONTH(d_cd) * 100 + DAY(d_cd),
    CAST(d_cd AS DATE),
    DAY(d_cd),
    MONTH(d_cd),
    YEAR(d_cd),
    DATEPART(QUARTER, d_cd),
    DATENAME(WEEKDAY, d_cd)
FROM CdParsed
WHERE NOT EXISTS (
    SELECT 1 FROM Dim_Date d
    WHERE d.id_date = YEAR(CdParsed.d_cd) * 10000 + MONTH(CdParsed.d_cd) * 100 + DAY(CdParsed.d_cd)
);
GO

-- ---------------------------------------------------------
-- 3. Dim_Danger
-- TRY_CAST(dist AS FLOAT) : dist est VARCHAR dans Stg_CAD
-- ---------------------------------------------------------
WITH CadCast AS (
    SELECT
        s.des,
        TRY_CAST(NULLIF(s.dist, '') AS FLOAT) AS f_dist,
        n.est_pha,
        n.diametre_max_km
    FROM Stg_CAD s
    LEFT JOIN Stg_NeoWs n ON n.designation = s.des
)
INSERT INTO Dim_Danger (est_pha, tranche_distance, tranche_taille)
SELECT DISTINCT
    ISNULL(est_pha, 0),
    CASE
        WHEN f_dist < 0.01  THEN '< 0.01 UA'
        WHEN f_dist < 0.05  THEN '0.01-0.05 UA'
        WHEN f_dist < 0.10  THEN '0.05-0.10 UA'
        ELSE                     '> 0.10 UA'
    END,
    CASE
        WHEN diametre_max_km IS NULL  THEN 'inconnu'
        WHEN diametre_max_km < 0.05   THEN '< 50m'
        WHEN diametre_max_km < 0.15   THEN '50-150m'
        ELSE                               '> 150m'
    END
FROM CadCast
WHERE f_dist IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM Dim_Danger d
    WHERE d.est_pha          = ISNULL(CadCast.est_pha, 0)
      AND d.tranche_distance = CASE
            WHEN f_dist < 0.01  THEN '< 0.01 UA'
            WHEN f_dist < 0.05  THEN '0.01-0.05 UA'
            WHEN f_dist < 0.10  THEN '0.05-0.10 UA'
            ELSE                     '> 0.10 UA'
          END
      AND d.tranche_taille   = CASE
            WHEN diametre_max_km IS NULL  THEN 'inconnu'
            WHEN diametre_max_km < 0.05   THEN '< 50m'
            WHEN diametre_max_km < 0.15   THEN '50-150m'
            ELSE                               '> 150m'
          END
);
GO

-- ---------------------------------------------------------
-- 4. Fait_Survol
-- ---------------------------------------------------------
WITH CteSource AS (
    SELECT
        s.des,
        TRY_CAST(s.cd AS DATETIME)                AS d_cd,
        TRY_CAST(NULLIF(s.dist,  '') AS FLOAT)    AS f_dist,
        TRY_CAST(NULLIF(s.v_rel, '') AS FLOAT)    AS f_v_rel,
        TRY_CAST(NULLIF(s.h,     '') AS FLOAT)    AS f_h,
        ISNULL(n.est_pha, 0)                       AS est_pha,
        n.diametre_max_km,
        CASE
            WHEN TRY_CAST(NULLIF(s.dist,'') AS FLOAT) < 0.01 THEN '< 0.01 UA'
            WHEN TRY_CAST(NULLIF(s.dist,'') AS FLOAT) < 0.05 THEN '0.01-0.05 UA'
            WHEN TRY_CAST(NULLIF(s.dist,'') AS FLOAT) < 0.10 THEN '0.05-0.10 UA'
            ELSE                                                    '> 0.10 UA'
        END AS tranche_distance,
        CASE
            WHEN n.diametre_max_km IS NULL  THEN 'inconnu'
            WHEN n.diametre_max_km < 0.05   THEN '< 50m'
            WHEN n.diametre_max_km < 0.15   THEN '50-150m'
            ELSE                                 '> 150m'
        END AS tranche_taille
    FROM Stg_CAD s
    LEFT JOIN Stg_NeoWs n ON n.designation = s.des
    WHERE TRY_CAST(s.cd AS DATETIME) IS NOT NULL
      AND TRY_CAST(NULLIF(s.dist,  '') AS FLOAT) IS NOT NULL
      AND TRY_CAST(NULLIF(s.v_rel, '') AS FLOAT) IS NOT NULL
)
INSERT INTO Fait_Survol (id_objet, id_date, id_danger, distance_min_ua, vitesse_relative_km_s, magnitude_absolue, source_chargement)
SELECT
    o.id_objet,
    YEAR(src.d_cd) * 10000 + MONTH(src.d_cd) * 100 + DAY(src.d_cd),
    d.id_danger,
    src.f_dist,
    src.f_v_rel,
    src.f_h,
    'CAD_HISTORIQUE'
FROM CteSource src
JOIN Dim_Objet  o ON o.designation      = src.des
JOIN Dim_Danger d ON d.est_pha          = src.est_pha
                 AND d.tranche_distance = src.tranche_distance
                 AND d.tranche_taille   = src.tranche_taille
WHERE NOT EXISTS (
    SELECT 1
    FROM   Fait_Survol f
    JOIN   Dim_Objet   oo ON oo.id_objet = f.id_objet
    WHERE  oo.designation  = src.des
      AND  f.id_date        = YEAR(src.d_cd) * 10000 + MONTH(src.d_cd) * 100 + DAY(src.d_cd)
      AND  f.distance_min_ua = src.f_dist
);
GO
