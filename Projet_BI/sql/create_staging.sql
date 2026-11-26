USE NEO_BI;
GO

-- =========================================================
-- Tables de staging : données brutes avant transformation
-- À exécuter une seule fois, après create_schema.sql
-- =========================================================

-- Données brutes de l'API CAD (un survol = une ligne)
-- Tronquée et rechargée à chaque run de l'ETL historique
CREATE TABLE Stg_CAD (
    id_stg_cad      BIGINT          IDENTITY(1,1) PRIMARY KEY,
    des             NVARCHAR(50)    NOT NULL,       
    fullname        NVARCHAR(100)   NULL,
    orbit_id        NVARCHAR(20)    NULL,
    cd              DATETIME2       NOT NULL,       
    dist            DECIMAL(12,8)   NOT NULL,      
    dist_min        DECIMAL(12,8)   NULL,
    dist_max        DECIMAL(12,8)   NULL,
    v_rel           DECIMAL(10,4)   NULL,           
    v_inf           DECIMAL(10,4)   NULL,
    h               DECIMAL(6,3)    NULL,           -
    t_sigma_f       NVARCHAR(20)    NULL,
    date_chargement DATETIME2       NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Enrichissement NeoWs : diamètre estimé + flag PHA par désignation
-- Jointure sur designation = des (validée sur 433 Eros dans test_apis.py)
CREATE TABLE Stg_NeoWs (
    id_stg_neows    INT             IDENTITY(1,1) PRIMARY KEY,
    designation     NVARCHAR(50)    NOT NULL UNIQUE,
    diametre_min_km DECIMAL(10,4)   NULL,
    diametre_max_km DECIMAL(10,4)   NULL,
    classe_orbitale NVARCHAR(50)    NULL,
    est_pha         BIT             NOT NULL DEFAULT 0,
    date_chargement DATETIME2       NOT NULL DEFAULT SYSDATETIME()
);
GO
