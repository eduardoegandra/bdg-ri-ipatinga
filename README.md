# bdg-ri-ipatinga: saúde, educação e malha viária da Região Intermediária de Ipatinga (MG)

Base de dados geográficos para PostGIS. Ela reúne os **44 municípios** da Região Geográfica Intermediária de Ipatinga, que inclui João Monlevade, Ipatinga, Coronel Fabriciano, Timóteo e Caratinga, os **equipamentos de saúde e educação** mapeados no OpenStreetMap e as **vias principais** da região. O objetivo é apoiar análises de acessibilidade espacial a serviços públicos.

## Integrantes do grupo

- **Disciplina:** CSI803 – Banco de Dados Geográficos (DECSI/UFOP)
- **Alunos:** Eduardo E. Gandra, Livia M. Gandra, Tiago Henrique e Luis Gustavo

| Tabela | Geometria | SRID | Registros |
|---|---|---|---|
| `municipio` | MultiPolygon | 4674 | 44 |
| `equipamento` | Point | 4674 | 487 |
| `trecho_viario` | MultiLineString | 4674 | 5.648 |
| `regiao_imediata` | (domínio) | — | 3 |
| `tipo_equipamento` | (domínio) | — | 7 |
| `classe_via` | (domínio) | — | 5 |

São **6.179 feições espaciais** em 3 tabelas espaciais com 3 tipos geométricos. A descrição completa de cada coluna está em **[DICIONARIO.md](DICIONARIO.md)**, e o diagrama ER em [docs/der.png](docs/der.png).

![DER](docs/der.png)

## Fontes e licença

| Dado | Órgão / fonte | Acesso | Licença |
|---|---|---|---|
| Limites municipais | IBGE, API de Malhas v3 (malha mais recente) | `servicodados.ibge.gov.br/api/v3/malhas` | Dados públicos, com citação do IBGE |
| Nomes e regiões imediatas | IBGE, API de Localidades v1 | `servicodados.ibge.gov.br/api/v1/localidades` | Dados públicos, com citação do IBGE |
| População residente | IBGE, SIDRA, tabela 4709 (Censo 2022) | `apisidra.ibge.gov.br` | Dados públicos, com citação do IBGE |
| Equipamentos e vias | OpenStreetMap, pela Overpass API | `overpass-api.de` | ODbL 1.0, "© contribuidores do OpenStreetMap" |

**Data de coleta:** 27/11/2026. As URLs, horários e consultas Overpass exatas estão em [`dados/brutos/coleta.json`](dados/brutos/coleta.json).

**Licença do repositório:** os dados (`dados/`, `sql/dados.sql`) são uma base derivada do OSM e são distribuídos sob **ODbL 1.0**. O código (`scripts/`, `sql/schema.sql`, `sql/consultas.sql`) está sob **MIT**. Ver [LICENSE](LICENSE).

## Estrutura

```
bdg-ri-ipatinga/
├── README.md            # este arquivo
├── DICIONARIO.md        # dicionário de dados
├── LICENSE              # ODbL (dados) + MIT (código)
├── requirements.txt     # dependências Python dos scripts
├── sql/
│   ├── schema.sql       # extensão, tabelas, restrições e índices GiST
│   ├── dados.sql        # carga (INSERTs gerados pelo script de tratamento)
│   └── consultas.sql    # verificações de qualidade e consultas espaciais de exemplo
├── dados/
│   ├── brutos/          # respostas originais das APIs + coleta.json
│   └── tratados/        # CSVs prontos (geometria em EWKT, SRID=4674)
├── scripts/
│   ├── 01_coleta.py     # baixa os dados brutos
│   ├── 02_tratamento.py # limpa, reprojeta, valida, gera CSV e dados.sql
│   └── log_tratamento.txt
└── docs/
    ├── der.png          # diagrama entidade-relacionamento
    └── der.mmd          # fonte Mermaid do diagrama
```

## Requisitos

- **PostgreSQL 17.5** e **PostGIS 3.5.2**, as versões em que a importação foi testada. Qualquer PostgreSQL ≥ 12 com PostGIS ≥ 3.0 deve funcionar.
- O cliente `psql`.
- Opcional, para refazer a coleta e o tratamento: Python ≥ 3.10 com `requests`, `shapely` ≥ 2 e `pyproj` ≥ 3 (`pip install -r requirements.txt`). Foi testado com Python 3.12, shapely 2.2.0 e pyproj 3.8.0.

## Como importar

Execute a partir da raiz do repositório.

**1. Crie um banco vazio:**

```bash
createdb -U postgres -E UTF8 -T template0 bdg_ri_ipatinga
```

**2. Crie a estrutura.** O script cria a extensão `postgis`, as 6 tabelas, as chaves, as restrições e os índices:

```bash
psql -U postgres -d bdg_ri_ipatinga -v ON_ERROR_STOP=1 -f sql/schema.sql
```

**3. Carregue os dados.** A carga roda em uma única transação e leva alguns segundos:

```bash
psql -U postgres -d bdg_ri_ipatinga -v ON_ERROR_STOP=1 -f sql/dados.sql
```

**4. Confira a carga.** A primeira consulta deve mostrar 44, 487 e 5.648 feições, com 0 inválidas. A segunda deve retornar 0 linhas.

```bash
psql -U postgres -d bdg_ri_ipatinga -f sql/consultas.sql
```

> **Windows:** se `psql` não estiver no PATH, use o caminho completo, por exemplo `"C:\Program Files\PostgreSQL\17\bin\psql.exe"`.

### Alternativa: carregar a partir dos CSVs

Depois do passo 2, em vez do passo 3, rode no `psql` a partir da raiz do repositório. A ordem importa por causa das chaves estrangeiras:

```sql
\copy regiao_imediata  FROM 'dados/tratados/regiao_imediata.csv'  CSV HEADER
\copy tipo_equipamento FROM 'dados/tratados/tipo_equipamento.csv' CSV HEADER
\copy classe_via       FROM 'dados/tratados/classe_via.csv'       CSV HEADER
\copy municipio        FROM 'dados/tratados/municipio.csv'        CSV HEADER
\copy equipamento      FROM 'dados/tratados/equipamento.csv'      CSV HEADER
\copy trecho_viario    FROM 'dados/tratados/trecho_viario.csv'    CSV HEADER
```

A geometria nos CSVs está em EWKT (`SRID=4674;POINT(...)`), que o PostGIS converte diretamente para `geometry`.

### Teste em banco limpo com Docker

Foi assim que a importação foi testada:

```bash
docker run -d --name bdg-teste -e POSTGRES_PASSWORD=teste -v "$PWD/sql:/sql:ro" postgis/postgis:17-3.5
docker exec bdg-teste createdb -U postgres -T template0 -E UTF8 banco_limpo
docker exec bdg-teste psql -U postgres -d banco_limpo -v ON_ERROR_STOP=1 -f /sql/schema.sql
docker exec bdg-teste psql -U postgres -d banco_limpo -v ON_ERROR_STOP=1 -f /sql/dados.sql
docker exec bdg-teste psql -U postgres -d banco_limpo -f /sql/consultas.sql
```

## Como reproduzir a base

```bash
pip install -r requirements.txt
python scripts/01_coleta.py      # sobrescreve dados/brutos/ com o estado atual das fontes
python scripts/02_tratamento.py  # gera dados/tratados/*.csv, sql/dados.sql e scripts/log_tratamento.txt
```

Como o OSM muda continuamente, uma nova coleta produz contagens um pouco diferentes. Para reproduzir exatamente esta versão, rode apenas `02_tratamento.py` sobre os arquivos brutos versionados.

## Exemplos de consultas

O arquivo [`sql/consultas.sql`](sql/consultas.sql) traz:

- equipamentos por mil habitantes em cada região imediata;
- densidade viária por município;
- hospitais a até 2 km de rodovia federal (`ST_DWithin` sobre `geography`);
- municípios sem hospital mapeado e a distância até o hospital mais próximo;
- a via principal mais próxima de cada escola de João Monlevade (KNN com `<->`).

## Como citar

> GANDRA, Eduardo E.; GANDRA, Livia M.; HENRIQUE, Tiago; GUSTAVO, Luis. **Saúde, educação e malha viária da Região Geográfica Intermediária de Ipatinga (MG)**: base de dados geográficos, versão 1.0. CSI803 – Banco de Dados Geográficos, DECSI/UFOP, 2026. Disponível em: <https://github.com/eduardoegandra/bdg-ri-ipatinga>. Dados de IBGE (malha municipal, Censo 2022) e © contribuidores do OpenStreetMap (ODbL 1.0), coletados em 27/11/2026.
