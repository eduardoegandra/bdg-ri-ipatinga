# Dicionário de dados: saúde, educação e malha viária da Região Geográfica Intermediária de Ipatinga (MG)

Base `bdg_ri_ipatinga`, versão 1.0 de 27/11/2026.

## 1. Visão geral da base

| Item | Descrição |
|---|---|
| **Título** | Saúde, educação e malha viária da Região Geográfica Intermediária de Ipatinga (MG) (`bdg_ri_ipatinga`) |
| **Descrição e finalidade** | A base reúne os 44 municípios da Região Geográfica Intermediária de Ipatinga, os equipamentos de saúde e de educação mapeados no OpenStreetMap e as vias principais (troncais, primárias, secundárias e terciárias) que cortam a região. O objetivo é apoiar análises de **acessibilidade espacial** a serviços públicos: distância de cada município ao hospital mais próximo, oferta de equipamentos por habitante e densidade viária. |
| **Fontes** | **Municípios:** IBGE, API de Malhas v3 (`servicodados.ibge.gov.br/api/v3/malhas`), e API de Localidades v1 (`servicodados.ibge.gov.br/api/v1/localidades`), que fornece nomes e regiões imediatas.<br>**População:** IBGE, SIDRA, tabela 4709, Censo Demográfico 2022, variável 93 "População residente" (`apisidra.ibge.gov.br`).<br>**Equipamentos e vias:** OpenStreetMap, obtido pela Overpass API (`overpass-api.de`). As consultas exatas estão em `dados/brutos/coleta.json`. |
| **Data de coleta** | 27/11/2026 às 20h41 (horário de Brasília), para todas as fontes. O horário de cada requisição está em `dados/brutos/coleta.json`. |
| **Versão das fontes** | Malha municipal: a mais recente publicada pela API do IBGE na data da coleta (o parâmetro `periodo` foi omitido). População: Censo 2022. OSM: estado do banco do OSM no momento da consulta. |
| **Licença** | **IBGE:** dados públicos, com reuso livre mediante citação da fonte.<br>**OpenStreetMap:** *Open Database License* (ODbL 1.0), com a atribuição "© contribuidores do OpenStreetMap".<br>Por conter uma base derivada do OSM, os dados deste repositório são distribuídos sob **ODbL 1.0**. Os scripts estão sob licença MIT. Ver `LICENSE`. |
| **Cobertura espacial** | Região Geográfica Intermediária de Ipatinga (código IBGE 3105), em Minas Gerais. São 44 municípios em 3 regiões imediatas: Ipatinga (22), Caratinga (16) e João Monlevade (6). A área total é de cerca de 13,2 mil km² e o retângulo envolvente vai de 43,43° O a 41,56° O e de 20,20° S a 18,90° S. |
| **Cobertura temporal** | População de 2022. Equipamentos e vias são um retrato do OSM em 27/11/2026. Não há série histórica. |
| **SRID e justificativa** | **EPSG:4674 (SIRGAS 2000, coordenadas geográficas).** É o datum oficial do Brasil e o mesmo da malha do IBGE, o que evita reprojetar os limites municipais. Os dados do OSM (WGS 84, EPSG:4326) foram convertidos para 4674. A diferença entre os dois referenciais é inferior a 1 m, desprezível na escala da base. Para medidas em metros, as consultas usam o cast `::geography` ou `ST_Transform(geom, 31983)` (SIRGAS 2000 / UTM 23S, fuso que cobre quase toda a região). |
| **Escala e precisão** | **Malha municipal:** produto do IBGE em escala de referência 1:250.000, obtido com `qualidade=maxima`. A área calculada sobre o elipsoide GRS80 difere menos de 0,01% da área publicada pelo IBGE (exemplo: João Monlevade tem 99,165 km² calculados e 99,158 km² oficiais).<br>**OSM:** a precisão posicional varia com o mapeador e a imagem de referência. É tipicamente de 5 a 20 m nas áreas urbanas e pior nas vias rurais.<br>As coordenadas foram arredondadas para 7 casas decimais, cerca de 1 cm. |
| **Tratamentos aplicados** | Ver a seção 1.1. |
| **Total de feições** | 6.179 feições espaciais: 44 municípios, 487 equipamentos e 5.648 trechos viários. Há também 3 tabelas de domínio, com 15 registros no total. |

### 1.1 Tratamentos aplicados

Os tratamentos são reproduzíveis com `scripts/01_coleta.py` seguido de `scripts/02_tratamento.py`. As contagens de cada etapa estão em `scripts/log_tratamento.txt`.

1. **Recorte.** Foram selecionados os municípios da Região Intermediária 3105 pela API de Localidades. Os dados do OSM foram baixados pelo retângulo envolvente da região, com folga de 0,01°, e depois recortados pela união dos limites municipais.
2. **Junção de atributos.** O nome, a região imediata e a UF vêm da API de Localidades, e a população vem do SIDRA, ambos ligados pelo código IBGE de 7 dígitos. Os 44 municípios receberam população, sem nenhum nulo.
3. **Reprojeção.** As coordenadas do OSM foram convertidas de EPSG:4326 para EPSG:4674 com `pyproj`. A malha do IBGE já está em 4674.
4. **Validação de geometrias.** As coordenadas foram arredondadas (`set_precision`, grade de 1e-7°). Toda geometria inválida foi corrigida com `make_valid`. Polígonos e linhas foram convertidos para `MULTI*`, e partes degeneradas ou vazias foram descartadas. No banco, a restrição `CHECK (ST_IsValid(geom) AND NOT ST_IsEmpty(geom))` garante a validade das três tabelas espaciais.
5. **Equipamentos.**
   - Foram mantidos os elementos com `amenity` ∈ {school, kindergarten, college, university, hospital, clinic, doctors, dentist, pharmacy} ou `healthcare` ∈ {hospital, clinic, centre}.
   - Para áreas (`way`/`relation`), a geometria é o centro calculado pelo Overpass (`out center`).
   - O município de cada ponto foi atribuído por *point-in-polygon* (`within`, ou `intersects` para pontos sobre a divisa).
   - **230 de 717** elementos caíram fora da região e foram descartados. Não houve elementos sem coordenada nem duplicados.
6. **Vias.**
   - Foram mantidos os `way` com `highway` ∈ {motorway, trunk, primary, secondary, tertiary}.
   - **3.200 de 8.609** vias estavam totalmente fora da região e foram descartadas.
   - As 5.409 vias restantes foram **recortadas pelos limites municipais** (`intersection`), gerando um registro por par via × município. Pedaços menores que 1 m, resultantes do recorte na divisa, foram descartados.
   - A extensão foi calculada geodesicamente sobre o elipsoide GRS80.
7. **Padronização.**
   - Nomes de tabelas e colunas em `snake_case`, minúsculos e sem acentos.
   - Textos em UTF-8, com espaços repetidos removidos; texto vazio vira `NULL`.
   - `ref` em maiúsculas, com hífen no lugar de espaço.
   - `surface` do OSM agrupado em `PAVIMENTADA`/`NAO_PAVIMENTADA` (seção 4).
   - `jurisdicao` derivada da sigla da rodovia (seção 4).
   - `logradouro` montado como `addr:street, addr:housenumber`.

## 2. Descrição das tabelas

### Tabela `regiao_imediata` (tabela de domínio)

Regiões Geográficas Imediatas (IBGE, 2017) que compõem a Região Intermediária de Ipatinga. **Sem geometria** · **Registros:** 3.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `cod_rgi` | integer | 6 dígitos · 310000 a 319999 | Não | PK | Código IBGE da região geográfica imediata. | 310026 |
| `nome` | varchar | 100 · único | Não | | Nome da região imediata. | João Monlevade |

### Tabela `tipo_equipamento` (tabela de domínio)

Classificação interna dos equipamentos e regra de etiqueta OSM correspondente. **Sem geometria** · **Registros:** 7.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `cod_tipo` | smallint | 1 a 7 | Não | PK | Código do tipo de equipamento, interno desta base (seção 4). | 4 |
| `categoria` | varchar | 8 · `SAUDE`, `EDUCACAO` | Não | | Grande área do equipamento. | SAUDE |
| `descricao` | varchar | 80 · único | Não | | Descrição do tipo. | Hospital |
| `regra_osm` | varchar | 120 | Não | | Etiqueta(s) OSM classificadas neste tipo. | amenity=hospital \| healthcare=hospital |

### Tabela `classe_via` (tabela de domínio)

Classes de via, equivalentes ao valor da etiqueta `highway` do OSM. **Sem geometria** · **Registros:** 5.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `cod_classe` | smallint | 1 a 5 | Não | PK | Código da classe, interno desta base (seção 4). | 1 |
| `tag_osm` | varchar | 20 · único | Não | | Valor correspondente de `highway` no OSM. | trunk |
| `descricao` | varchar | 80 | Não | | Descrição da classe. | Via troncal (rodovia arterial de grande capacidade) |

### Tabela `municipio`

Limites dos municípios da Região Intermediária de Ipatinga. **Geometria:** `MultiPolygon` · **SRID:** 4674 · **Registros:** 44.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `cod_ibge` | integer | 7 dígitos · 3100000 a 3199999 | Não | PK | Código do município no IBGE. | 3136207 |
| `nome` | varchar | 100 · único com `uf` | Não | | Nome oficial do município (com acentos, UTF-8). | João Monlevade |
| `uf` | char | 2 · `MG` | Não | | Sigla da unidade da federação. | MG |
| `cod_rgi` | integer | ver `regiao_imediata` | Não | FK | Região imediata do município. Referencia `regiao_imediata.cod_rgi`. | 310026 |
| `area_km2` | numeric | (12,3) · > 0 | Não | | Área em km², calculada geodesicamente (GRS80) sobre a geometria. Varia de 59,514 a 1.258,488. | 99.165 |
| `populacao_2022` | integer | ≥ 0 | Sim | | População residente no Censo 2022 (SIDRA 4709). Varia de 2.875 a 227.731. Nenhum nulo na carga atual. | 80187 |
| `geom` | geometry | MultiPolygon, 4674 | Não | | Limite municipal. Válido e não vazio. | (geometria) |

### Tabela `equipamento`

Equipamentos de saúde e de educação mapeados no OpenStreetMap. **Geometria:** `Point` · **SRID:** 4674 · **Registros:** 487 (302 de educação e 185 de saúde; a contagem por tipo está na seção 4).

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id_equipamento` | integer | 1 a 487 | Não | PK | Identificador interno, sequencial por município, tipo e id OSM. | 366 |
| `osm_tipo` | varchar | 8 · `node`, `way`, `relation` | Não | | Tipo do elemento OSM de origem: 220 `node`, 261 `way` e 6 `relation`. | way |
| `osm_id` | bigint | > 0 · único com `osm_tipo` | Não | | Identificador do elemento no OSM. O par (`osm_tipo`, `osm_id`) forma a URL `openstreetmap.org/<osm_tipo>/<osm_id>`. | 319754114 |
| `nome` | varchar | 200 | Sim | | Nome do equipamento (`name` no OSM). Nulo em 114 registros (23%). | ABEB João Monlevade |
| `cod_tipo` | smallint | ver `tipo_equipamento` | Não | FK | Tipo do equipamento. Referencia `tipo_equipamento.cod_tipo`. | 4 |
| `cod_ibge` | integer | 7 dígitos | Não | FK | Município onde o ponto se localiza, obtido por *point-in-polygon*. Referencia `municipio.cod_ibge`. | 3136207 |
| `operador` | varchar | 200 | Sim | | Entidade responsável (`operator` no OSM). Nulo em 426 registros (87%). | ABEB |
| `logradouro` | varchar | 200 | Sim | | Endereço no formato "rua, número" (`addr:street`, `addr:housenumber`). Nulo em 333 registros (68%). | Rua Doutor Geraldo Soares de Sá, 747 |
| `geom` | geometry | Point, 4674 | Não | | Localização: o nó OSM ou o centro da área mapeada. | POINT(-43.1447791 -19.8289501) |

### Tabela `trecho_viario`

Vias principais do OSM recortadas pelos limites municipais. Cada registro é a parte de uma via OSM (`way`) dentro de um município. **Geometria:** `MultiLineString` · **SRID:** 4674 · **Registros:** 5.648.

| Coluna | Tipo | Tam. / Domínio | Nulo? | PK / FK | Descrição | Exemplo |
|---|---|---|---|---|---|---|
| `id_trecho` | integer | 1 a 5648 | Não | PK | Identificador interno, sequencial por município, classe e id OSM. | 3467 |
| `osm_id` | bigint | > 0 · único com `cod_ibge` | Não | | Identificador do `way` no OSM. Uma via que cruza a divisa aparece uma vez por município: há 5.407 vias distintas, e 231 delas estão em mais de um município. | 294881091 |
| `cod_classe` | smallint | ver `classe_via` | Não | FK | Classe da via. Referencia `classe_via.cod_classe`. | 1 |
| `ref` | varchar | 60 | Sim | | Sigla da rodovia (`ref` no OSM). Pode conter várias siglas separadas por `;`. Nulo em 3.752 registros (66%), em geral vias urbanas. | BR-381 |
| `nome` | varchar | 200 | Sim | | Nome da via (`name` no OSM). Nulo em 3.014 registros (53%). | Avenida Getúlio Vargas |
| `jurisdicao` | varchar | 8 · ver seção 4 | Sim | | Esfera responsável, derivada da primeira sigla de `ref`. Nulo quando não há `ref` ou quando a sigla é municipal (4.183 registros). | FEDERAL |
| `superficie` | varchar | 15 · ver seção 4 | Sim | | Revestimento, agrupado a partir de `surface` no OSM. Nulo em 1.283 registros (23%). | PAVIMENTADA |
| `cod_ibge` | integer | 7 dígitos | Não | FK | Município que contém este trecho. Referencia `municipio.cod_ibge`. | 3136207 |
| `extensao_km` | numeric | (10,3) · > 0 | Não | | Extensão geodésica do trecho em km (GRS80). Varia de 0,001 a 18,860 e soma 4.453,2 km. | 0.695 |
| `geom` | geometry | MultiLineString, 4674 | Não | | Traçado do trecho dentro do município. | (geometria) |

## 3. Relacionamentos

| Origem | Destino | Tipo | Descrição |
|---|---|---|---|
| `municipio.cod_rgi` | `regiao_imediata.cod_rgi` | FK N:1 | Cada município pertence a uma região imediata. |
| `equipamento.cod_tipo` | `tipo_equipamento.cod_tipo` | FK N:1 | Cada equipamento tem um tipo. |
| `equipamento.cod_ibge` | `municipio.cod_ibge` | FK N:1 | Cada equipamento pertence a um município. |
| `trecho_viario.cod_classe` | `classe_via.cod_classe` | FK N:1 | Cada trecho tem uma classe de via. |
| `trecho_viario.cod_ibge` | `municipio.cod_ibge` | FK N:1 | Cada trecho está contido em um município. |
| `equipamento.geom` | `municipio.geom` | Espacial | `ST_Intersects(e.geom, m.geom)` é verdadeiro para o município da FK. Foi usado para gerar `cod_ibge`, e a consulta 2 de `sql/consultas.sql` confere isso (retorna 0 linhas). |
| `trecho_viario.geom` | `municipio.geom` | Espacial | O trecho é resultado de `ST_Intersection(via, municipio.geom)`, portanto está coberto pelo município da FK. |
| `equipamento.geom` | `trecho_viario.geom` | Espacial (N:N) | Proximidade: `ST_DWithin(e.geom::geography, v.geom::geography, d)` ou busca do vizinho mais próximo com `ORDER BY v.geom <-> e.geom` (consultas 5 e 7). |

O diagrama entidade-relacionamento está em `docs/der.png` (fonte Mermaid em `docs/der.mmd`).

## 4. Domínios e códigos

| Coluna | Valor | Significado | Registros |
|---|---|---|---|
| `equipamento.cod_tipo` | 1 | Escola, ensino fundamental e/ou médio (`amenity=school`) · EDUCACAO | 277 |
| | 2 | Educação infantil, creche ou pré-escola (`amenity=kindergarten`) · EDUCACAO | 3 |
| | 3 | Ensino superior ou técnico (`amenity=university`/`college`) · EDUCACAO | 22 |
| | 4 | Hospital (`amenity=hospital`, `healthcare=hospital`) · SAUDE | 44 |
| | 5 | Clínica, posto ou unidade básica de saúde (`amenity=clinic`, `healthcare=clinic`/`centre`) · SAUDE | 65 |
| | 6 | Consultório médico ou odontológico (`amenity=doctors`/`dentist`) · SAUDE | 16 |
| | 7 | Farmácia (`amenity=pharmacy`) · SAUDE | 60 |
| `equipamento.osm_tipo` | `node` | Ponto mapeado diretamente | 220 |
| | `way` | Área (edificação ou terreno). O ponto é o seu centro. | 261 |
| | `relation` | Multipolígono. O ponto é o seu centro. | 6 |
| `trecho_viario.cod_classe` | 1 | `highway=trunk`, via troncal | 703 |
| | 2 | `highway=primary`, via primária | 433 |
| | 3 | `highway=secondary`, via secundária | 1.403 |
| | 4 | `highway=tertiary`, via terciária | 3.109 |
| | 5 | `highway=motorway`, autoestrada (sem ocorrência na região, mantida no domínio) | 0 |
| `trecho_viario.jurisdicao` | `FEDERAL` | A primeira sigla de `ref` começa com `BR-` | 744 |
| | `ESTADUAL` | A primeira sigla começa com `MG-`, `MGC-` (BR delegada ao estado), `LMG-`, `AMG-` ou `CMG-` | 721 |
| | `NULL` | Sem `ref`, ou com sigla municipal (ex.: `CGA-375` em Caratinga, `RM-11`) | 4.183 |
| `trecho_viario.superficie` | `PAVIMENTADA` | `surface` ∈ {asphalt, paved, concrete, concrete:plates, paving_stones, sett, cobblestone, chipseal} | 2.721 |
| | `NAO_PAVIMENTADA` | `surface` ∈ {unpaved, compacted, dirt, earth, gravel, fine_gravel, ground, sand, grass, mud} | 1.644 |
| | `NULL` | `surface` ausente ou com outro valor | 1.283 |
| `municipio.uf` | `MG` | Minas Gerais (única UF do recorte) | 44 |
| `tipo_equipamento.categoria` | `SAUDE` / `EDUCACAO` | Grande área do equipamento | — |

Os códigos `cod_tipo` e `cod_classe` são **internos a esta base**. Eles não equivalem aos códigos do CNES, do INEP nem do DNIT.

## 5. Qualidade e limitações

- **Completude do OSM.** O OSM é colaborativo, e a cobertura de equipamentos é desigual. Ipatinga, Coronel Fabriciano, Timóteo e Caratinga estão bem mapeados, mas vários municípios pequenos não têm hospital nem escola mapeados. Ausência na base **não** significa ausência real. Para contagens oficiais, cruze com o CNES (saúde) e o Censo Escolar/INEP (educação).
- **Classificação pelo mapeador.** O tipo vem da etiqueta escolhida por quem mapeou. Há, por exemplo, UBS, UPA e laboratórios marcados como `amenity=hospital` (10 dos 44 "hospitais" têm "UBS", "Básica", "UPA" ou "Laboratório" no nome). A consulta 5 mostra casos assim.
- **Atributos nulos.** `nome` está vazio em 23% dos equipamentos e 53% dos trechos. `logradouro` está vazio em 68% e `operador` em 87% dos equipamentos. `superficie` está ausente em 23% dos trechos.
- **Pontos de áreas.** Equipamentos mapeados como área (`way`/`relation`, 55%) são representados pelo centro do retângulo envolvente calculado pelo Overpass. Em terrenos muito irregulares, esse ponto pode ficar fora da edificação.
- **Divisas.** A malha do IBGE (1:250.000) e o OSM têm origens e precisões diferentes. Equipamentos e trechos a poucas dezenas de metros da divisa podem ser atribuídos ao município vizinho. Pedaços de via com menos de 1 m gerados pelo recorte foram descartados.
- **Vias.** A camada só contém as classes troncal a terciária. Ruas residenciais e estradas vicinais (`residential`, `unclassified`, `track`) não estão incluídas, de modo que a densidade viária mede só a rede principal. Uma mesma rodovia está fragmentada em muitos `way` do OSM. Para obter a rodovia inteira, agregue por `ref`.
- **Temporalidade.** A população é de 2022. Equipamentos e vias são um retrato do OSM em 27/11/2026 e podem mudar a qualquer momento.
- **População multiplicada em junções.** Ao somar `populacao_2022` junto com equipamentos ou trechos, agregue os municípios antes da junção para não multiplicar a população. A consulta 3 mostra o padrão correto.
