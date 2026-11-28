-- =====================================================================
-- schema.sql - Base "Saude, educacao e malha viaria da Regiao
-- Geografica Intermediaria de Ipatinga (MG)"  (bdg_ri_ipatinga)
--
-- Execute em um banco vazio:  psql -d <banco> -f sql/schema.sql
-- Depois carregue os dados:   psql -d <banco> -f sql/dados.sql
-- SRID de todas as geometrias: 4674 (SIRGAS 2000, geograficas)
-- =====================================================================
SET client_encoding = 'UTF8';
SET client_min_messages = warning;

CREATE EXTENSION IF NOT EXISTS postgis;

DROP TABLE IF EXISTS trecho_viario, equipamento, municipio,
                     classe_via, tipo_equipamento, regiao_imediata CASCADE;

-- ---------------------------------------------------------------------
-- Tabelas de dominio (sem geometria)
-- ---------------------------------------------------------------------
CREATE TABLE regiao_imediata (
    cod_rgi   integer      PRIMARY KEY CHECK (cod_rgi BETWEEN 310000 AND 319999),
    nome      varchar(100) NOT NULL UNIQUE
);
COMMENT ON TABLE regiao_imediata IS 'Regioes Geograficas Imediatas (IBGE, 2017) que compoem a Regiao Intermediaria de Ipatinga.';

CREATE TABLE tipo_equipamento (
    cod_tipo   smallint     PRIMARY KEY CHECK (cod_tipo BETWEEN 1 AND 7),
    categoria  varchar(8)   NOT NULL CHECK (categoria IN ('SAUDE', 'EDUCACAO')),
    descricao  varchar(80)  NOT NULL UNIQUE,
    regra_osm  varchar(120) NOT NULL
);
COMMENT ON TABLE tipo_equipamento IS 'Classificacao interna dos equipamentos e etiqueta OSM de origem.';

CREATE TABLE classe_via (
    cod_classe smallint    PRIMARY KEY CHECK (cod_classe BETWEEN 1 AND 5),
    tag_osm    varchar(20) NOT NULL UNIQUE,
    descricao  varchar(80) NOT NULL
);
COMMENT ON TABLE classe_via IS 'Classes de via correspondentes ao valor da etiqueta highway do OSM.';

-- ---------------------------------------------------------------------
-- Tabelas espaciais
-- ---------------------------------------------------------------------
CREATE TABLE municipio (
    cod_ibge        integer       PRIMARY KEY CHECK (cod_ibge BETWEEN 3100000 AND 3199999),
    nome            varchar(100)  NOT NULL,
    uf              char(2)       NOT NULL DEFAULT 'MG' CHECK (uf = 'MG'),
    cod_rgi         integer       NOT NULL REFERENCES regiao_imediata (cod_rgi),
    area_km2        numeric(12,3) NOT NULL CHECK (area_km2 > 0),
    populacao_2022  integer       CHECK (populacao_2022 >= 0),
    geom            geometry(MultiPolygon, 4674) NOT NULL
                    CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom)),
    UNIQUE (nome, uf)
);
COMMENT ON TABLE municipio IS 'Limites municipais (IBGE) dos 44 municipios da Regiao Intermediaria de Ipatinga.';

CREATE TABLE equipamento (
    id_equipamento integer      PRIMARY KEY,
    osm_tipo       varchar(8)   NOT NULL CHECK (osm_tipo IN ('node', 'way', 'relation')),
    osm_id         bigint       NOT NULL CHECK (osm_id > 0),
    nome           varchar(200),
    cod_tipo       smallint     NOT NULL REFERENCES tipo_equipamento (cod_tipo),
    cod_ibge       integer      NOT NULL REFERENCES municipio (cod_ibge),
    operador       varchar(200),
    logradouro     varchar(200),
    geom           geometry(Point, 4674) NOT NULL
                   CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom)),
    UNIQUE (osm_tipo, osm_id)
);
COMMENT ON TABLE equipamento IS 'Equipamentos de saude e educacao mapeados no OpenStreetMap (ponto ou centroide).';

CREATE TABLE trecho_viario (
    id_trecho   integer       PRIMARY KEY,
    osm_id      bigint        NOT NULL CHECK (osm_id > 0),
    cod_classe  smallint      NOT NULL REFERENCES classe_via (cod_classe),
    ref         varchar(60),
    nome        varchar(200),
    jurisdicao  varchar(8)    CHECK (jurisdicao IN ('FEDERAL', 'ESTADUAL')),
    superficie  varchar(15)   CHECK (superficie IN ('PAVIMENTADA', 'NAO_PAVIMENTADA')),
    cod_ibge    integer       NOT NULL REFERENCES municipio (cod_ibge),
    extensao_km numeric(10,3) NOT NULL CHECK (extensao_km > 0),
    geom        geometry(MultiLineString, 4674) NOT NULL
                CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom)),
    UNIQUE (osm_id, cod_ibge)
);
COMMENT ON TABLE trecho_viario IS 'Vias principais do OSM recortadas pelos limites municipais (um registro por via x municipio).';

-- ---------------------------------------------------------------------
-- Indices
-- ---------------------------------------------------------------------
CREATE INDEX municipio_geom_gix      ON municipio     USING GIST (geom);
CREATE INDEX equipamento_geom_gix    ON equipamento   USING GIST (geom);
CREATE INDEX trecho_viario_geom_gix  ON trecho_viario USING GIST (geom);

CREATE INDEX municipio_cod_rgi_idx       ON municipio (cod_rgi);
CREATE INDEX equipamento_cod_ibge_idx    ON equipamento (cod_ibge);
CREATE INDEX equipamento_cod_tipo_idx    ON equipamento (cod_tipo);
CREATE INDEX trecho_viario_cod_ibge_idx  ON trecho_viario (cod_ibge);
CREATE INDEX trecho_viario_cod_classe_idx ON trecho_viario (cod_classe);
