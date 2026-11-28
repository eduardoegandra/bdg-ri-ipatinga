-- consultas.sql - Consultas espaciais de exemplo e verificacoes de qualidade.
-- psql -d <banco> -f sql/consultas.sql

-- 1. Verificacao: contagem de feicoes e validade das geometrias
SELECT 'municipio' AS tabela, count(*) AS feicoes,
       count(*) FILTER (WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom)) AS invalidas,
       string_agg(DISTINCT GeometryType(geom), ',') AS tipos, min(ST_SRID(geom)) AS srid
FROM municipio
UNION ALL
SELECT 'equipamento', count(*), count(*) FILTER (WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom)),
       string_agg(DISTINCT GeometryType(geom), ','), min(ST_SRID(geom))
FROM equipamento
UNION ALL
SELECT 'trecho_viario', count(*), count(*) FILTER (WHERE NOT ST_IsValid(geom) OR ST_IsEmpty(geom)),
       string_agg(DISTINCT GeometryType(geom), ','), min(ST_SRID(geom))
FROM trecho_viario;

-- 2. Verificacao da relacao espacial: todo equipamento esta dentro (ou na divisa)
--    do municipio indicado pela FK cod_ibge (esperado: 0 linhas)
SELECT e.id_equipamento, e.nome, e.cod_ibge
FROM equipamento e JOIN municipio m USING (cod_ibge)
WHERE NOT ST_Intersects(e.geom, m.geom);

-- 3. Equipamentos de saude e de educacao por 1.000 habitantes, por regiao imediata
WITH pop AS (
    SELECT cod_rgi, sum(populacao_2022) AS populacao FROM municipio GROUP BY cod_rgi
), eq AS (
    SELECT m.cod_rgi,
           count(*) FILTER (WHERE t.categoria = 'SAUDE')    AS saude,
           count(*) FILTER (WHERE t.categoria = 'EDUCACAO') AS educacao
    FROM equipamento e
    JOIN municipio m USING (cod_ibge)
    JOIN tipo_equipamento t USING (cod_tipo)
    GROUP BY m.cod_rgi
)
SELECT r.nome AS regiao_imediata, p.populacao,
       coalesce(eq.saude, 0) AS saude, coalesce(eq.educacao, 0) AS educacao,
       round(1000.0 * coalesce(eq.saude, 0) / p.populacao, 3)    AS saude_por_mil_hab,
       round(1000.0 * coalesce(eq.educacao, 0) / p.populacao, 3) AS educacao_por_mil_hab
FROM regiao_imediata r
JOIN pop p USING (cod_rgi)
LEFT JOIN eq USING (cod_rgi)
ORDER BY r.nome;

-- 4. Densidade viaria (km de via principal por km2) de cada municipio
SELECT m.nome, round(sum(v.extensao_km), 1) AS km_vias,
       round(sum(v.extensao_km) / m.area_km2, 3) AS km_por_km2
FROM municipio m JOIN trecho_viario v USING (cod_ibge)
GROUP BY m.cod_ibge, m.nome, m.area_km2
ORDER BY km_por_km2 DESC
LIMIT 10;

-- 5. Hospitais a ate 2 km de uma rodovia federal (distancia em metros via geography)
SELECT DISTINCT e.nome AS hospital, m.nome AS municipio
FROM equipamento e
JOIN municipio m USING (cod_ibge)
JOIN trecho_viario v ON v.jurisdicao = 'FEDERAL'
                    AND ST_DWithin(e.geom::geography, v.geom::geography, 2000)
WHERE e.cod_tipo = 4
ORDER BY m.nome, e.nome;

-- 6. Municipios sem nenhum hospital mapeado e distancia ao hospital mais proximo (km)
SELECT m.nome,
       round((SELECT min(ST_Distance(ST_PointOnSurface(m.geom)::geography, h.geom::geography))
              FROM equipamento h WHERE h.cod_tipo = 4)::numeric / 1000, 1) AS km_hospital_mais_proximo
FROM municipio m
WHERE NOT EXISTS (SELECT 1 FROM equipamento h WHERE h.cod_tipo = 4 AND h.cod_ibge = m.cod_ibge)
ORDER BY km_hospital_mais_proximo DESC;

-- 7. Escolas em Joao Monlevade e a via principal mais proxima (busca KNN com indice GiST)
SELECT e.nome AS escola, v.ref, v.nome AS via,
       round(ST_Distance(e.geom::geography, v.geom::geography)) AS distancia_m
FROM equipamento e
CROSS JOIN LATERAL (
    SELECT * FROM trecho_viario v ORDER BY v.geom <-> e.geom LIMIT 1
) v
WHERE e.cod_ibge = 3136207 AND e.cod_tipo = 1
ORDER BY distancia_m;
