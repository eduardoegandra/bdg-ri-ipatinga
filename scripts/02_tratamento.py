"""
02_tratamento.py - Limpeza, padronizacao, reprojecao e validacao.

Le dados/brutos/ e grava:
  dados/tratados/*.csv          (geometria em EWKT, SRID=4674, UTF-8)
  sql/dados.sql                 (INSERTs equivalentes, em uma transacao)
  scripts/log_tratamento.txt    (contagens e decisoes de cada etapa)

Uso:  python scripts/02_tratamento.py
Requer: shapely>=2, pyproj>=3
"""
import csv
import io
import json
import pathlib
from collections import Counter

from pyproj import Geod, Transformer
from shapely import make_valid, set_precision
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, shape
from shapely.ops import transform
from shapely.strtree import STRtree

RAIZ = pathlib.Path(__file__).resolve().parents[1]
BRUTOS = RAIZ / "dados" / "brutos"
TRATADOS = RAIZ / "dados" / "tratados"
TRATADOS.mkdir(parents=True, exist_ok=True)
SRID = 4674
GEOD = Geod(ellps="GRS80")  # elipsoide do SIRGAS 2000
# OSM esta em WGS 84 (EPSG:4326). Reprojeta para SIRGAS 2000 (EPSG:4674).
WGS84_PARA_SIRGAS = Transformer.from_crs(4326, SRID, always_xy=True)
PRECISAO = 1e-7  # grade de arredondamento das coordenadas (~1 cm)

LOG = []


def log(msg):
    print(msg)
    LOG.append(msg)


def ler(nome):
    return json.loads((BRUTOS / nome).read_text(encoding="utf-8"))


def limpa_texto(v):
    """Remove espacos extras; vazio vira None."""
    if v is None:
        return None
    v = " ".join(str(v).split())
    return v or None


def valida(g, tipo_multi):
    """Arredonda, corrige (make_valid) e forca o tipo MULTI* esperado."""
    g = set_precision(g, PRECISAO)
    if not g.is_valid:
        g = make_valid(g)
    partes = []
    for p in getattr(g, "geoms", [g]):
        if tipo_multi is MultiPolygon and p.geom_type == "Polygon":
            partes.append(p)
        elif tipo_multi is MultiPolygon and p.geom_type == "MultiPolygon":
            partes.extend(p.geoms)
        elif tipo_multi is MultiLineString and p.geom_type == "LineString":
            partes.append(p)
        elif tipo_multi is MultiLineString and p.geom_type == "MultiLineString":
            partes.extend(p.geoms)
        elif hasattr(p, "geoms"):  # GeometryCollection aninhada
            sub = valida(p, tipo_multi)
            if sub is not None:
                partes.extend(sub.geoms)
    partes = [p for p in partes if not p.is_empty and (p.length > 0 if tipo_multi is MultiLineString else p.area > 0)]
    if not partes:
        return None
    out = tipo_multi(partes)
    assert out.is_valid and not out.is_empty, out
    return out


def ewkt(g):
    return f"SRID={SRID};{g.wkt}"


# ---------------------------------------------------------------- municipios
log("== municipio ==")
loc = ler("ibge_localidades_municipios.json")
pop = {r["D1C"]: int(r["V"]) for r in ler("ibge_sidra_4709_populacao_2022.json")[1:] if r["V"].isdigit()}
malha = {f["properties"]["codarea"]: f["geometry"] for f in ler("ibge_malha_municipios.geojson")["features"]}

regioes = {}
municipios = []
for m in sorted(loc, key=lambda x: x["id"]):
    ri = m["regiao-imediata"]
    regioes[ri["id"]] = ri["nome"]
    g = valida(shape(malha[str(m["id"])]), MultiPolygon)  # malha IBGE ja esta em SIRGAS 2000
    area_km2 = abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6
    municipios.append({
        "cod_ibge": m["id"],
        "nome": limpa_texto(m["nome"]),
        "uf": m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"],
        "cod_rgi": ri["id"],
        "area_km2": round(area_km2, 3),
        "populacao_2022": pop.get(str(m["id"])),
        "geom": g,
    })
log(f"municipios: {len(municipios)} | regioes imediatas: {len(regioes)} | sem populacao: "
    f"{sum(m['populacao_2022'] is None for m in municipios)}")

geoms_mun = [m["geom"] for m in municipios]
arvore = STRtree(geoms_mun)
regiao = MultiPolygon([p for g in geoms_mun for p in g.geoms]).buffer(0)


def municipio_do_ponto(p):
    for i in arvore.query(p, predicate="within"):
        return municipios[i]["cod_ibge"]
    for i in arvore.query(p, predicate="intersects"):  # ponto exatamente na divisa
        return municipios[i]["cod_ibge"]
    return None


# ------------------------------------------------------- tipos de equipamento
TIPOS_EQUIP = [
    # cod, categoria, descricao, regra OSM
    (1, "EDUCACAO", "Escola (ensino fundamental e/ou medio)", "amenity=school"),
    (2, "EDUCACAO", "Educacao infantil (creche / pre-escola)", "amenity=kindergarten"),
    (3, "EDUCACAO", "Ensino superior ou tecnico", "amenity=university | amenity=college"),
    (4, "SAUDE", "Hospital", "amenity=hospital | healthcare=hospital"),
    (5, "SAUDE", "Clinica, posto ou unidade basica de saude", "amenity=clinic | healthcare=clinic | healthcare=centre"),
    (6, "SAUDE", "Consultorio medico ou odontologico", "amenity=doctors | amenity=dentist"),
    (7, "SAUDE", "Farmacia", "amenity=pharmacy"),
]
MAPA_AMENITY = {"school": 1, "kindergarten": 2, "university": 3, "college": 3, "hospital": 4,
                "clinic": 5, "doctors": 6, "dentist": 6, "pharmacy": 7}
MAPA_HEALTHCARE = {"hospital": 4, "clinic": 5, "centre": 5}

log("== equipamento ==")
brutos = ler("osm_equipamentos.json")["elements"]
log(f"elementos OSM recebidos (retangulo envolvente): {len(brutos)}")
equipamentos, motivos = [], Counter()
vistos = set()
for el in brutos:
    t = el.get("tags", {})
    cod = MAPA_AMENITY.get(t.get("amenity")) or MAPA_HEALTHCARE.get(t.get("healthcare"))
    if cod is None:
        motivos["tipo fora do escopo"] += 1
        continue
    if el["type"] == "node":
        lon, lat = el["lon"], el["lat"]
    elif "center" in el:
        lon, lat = el["center"]["lon"], el["center"]["lat"]
    else:
        motivos["sem coordenada"] += 1
        continue
    if (el["type"], el["id"]) in vistos:
        motivos["duplicado"] += 1
        continue
    vistos.add((el["type"], el["id"]))
    p = set_precision(Point(*WGS84_PARA_SIRGAS.transform(lon, lat)), PRECISAO)
    cod_ibge = municipio_do_ponto(p)
    if cod_ibge is None:
        motivos["fora da regiao"] += 1
        continue
    rua, num = limpa_texto(t.get("addr:street")), limpa_texto(t.get("addr:housenumber"))
    equipamentos.append({
        "osm_tipo": el["type"],
        "osm_id": el["id"],
        "nome": limpa_texto(t.get("name")),
        "cod_tipo": cod,
        "cod_ibge": cod_ibge,
        "operador": limpa_texto(t.get("operator")),
        "logradouro": (f"{rua}, {num}" if rua and num else rua),
        "geom": p,
    })
equipamentos.sort(key=lambda e: (e["cod_ibge"], e["cod_tipo"], e["osm_tipo"], e["osm_id"]))
for i, e in enumerate(equipamentos, 1):
    e["id_equipamento"] = i
log(f"descartados: {dict(motivos)}")
log(f"equipamentos mantidos: {len(equipamentos)} | por tipo: {dict(sorted(Counter(e['cod_tipo'] for e in equipamentos).items()))}")
log(f"sem nome: {sum(e['nome'] is None for e in equipamentos)} | sem logradouro: "
    f"{sum(e['logradouro'] is None for e in equipamentos)} | sem operador: {sum(e['operador'] is None for e in equipamentos)}")

# ------------------------------------------------------------- classes de via
CLASSES_VIA = [
    (1, "trunk", "Via troncal (rodovia arterial de grande capacidade)"),
    (2, "primary", "Via primaria (rodovia ou avenida principal)"),
    (3, "secondary", "Via secundaria (ligacao regional)"),
    (4, "tertiary", "Via terciaria (ligacao local entre localidades e bairros)"),
    (5, "motorway", "Autoestrada (via expressa com controle de acesso)"),
]
MAPA_CLASSE = {h: c for c, h, _ in CLASSES_VIA}
PAVIMENTADA = {"asphalt", "paved", "concrete", "paving_stones", "sett", "concrete:plates", "cobblestone", "chipseal"}
NAO_PAVIMENTADA = {"unpaved", "compacted", "dirt", "earth", "gravel", "ground", "sand", "fine_gravel", "grass", "mud"}


def superficie(v):
    if v in PAVIMENTADA:
        return "PAVIMENTADA"
    if v in NAO_PAVIMENTADA:
        return "NAO_PAVIMENTADA"
    return None


def jurisdicao(ref):
    if not ref:
        return None
    # Em refs multiplas ("MGC-120;BR-120") vale a primeira sigla, que e a do
    # orgao que administra o trecho. MGC = rodovia federal delegada ao estado.
    r = ref.upper().replace(" ", "-").split(";")[0]
    if r.startswith("BR-"):
        return "FEDERAL"
    if r.startswith(("MG-", "MGC-", "LMG-", "AMG-", "CMG-")):
        return "ESTADUAL"
    return None  # siglas municipais (ex.: CGA-375, RM-11) ou sem padrao


log("== trecho_viario ==")
vias = ler("osm_vias.json")["elements"]
log(f"vias OSM recebidas (retangulo envolvente): {len(vias)}")
trechos, sem_inter = [], 0
for w in vias:
    t = w["tags"]
    pts = [WGS84_PARA_SIRGAS.transform(n["lon"], n["lat"]) for n in w["geometry"]]
    linha = LineString(pts)
    if not linha.intersects(regiao):
        sem_inter += 1
        continue
    ref = limpa_texto(t.get("ref"))
    if ref:
        ref = ref.replace(" ", "-").upper()
    for i in arvore.query(linha, predicate="intersects"):
        mun = municipios[i]
        parte = linha.intersection(mun["geom"])
        g = valida(parte, MultiLineString)
        if g is None:
            continue
        comp_km = sum(GEOD.geometry_length(p) for p in g.geoms) / 1000
        if comp_km < 0.001:  # descarta lascas de menos de 1 m geradas pelo recorte na divisa
            continue
        trechos.append({
            "osm_id": w["id"],
            "cod_classe": MAPA_CLASSE[t["highway"]],
            "ref": ref,
            "nome": limpa_texto(t.get("name")),
            "jurisdicao": jurisdicao(ref),
            "superficie": superficie(t.get("surface")),
            "cod_ibge": mun["cod_ibge"],
            "extensao_km": round(comp_km, 3),
            "geom": g,
        })
trechos.sort(key=lambda x: (x["cod_ibge"], x["cod_classe"], x["osm_id"]))
for i, x in enumerate(trechos, 1):
    x["id_trecho"] = i
log(f"vias fora da regiao: {sem_inter} | trechos (via x municipio): {len(trechos)}")
log(f"por classe: {dict(sorted(Counter(x['cod_classe'] for x in trechos).items()))}")
log(f"superficie: {dict(Counter(x['superficie'] for x in trechos))} | jurisdicao: {dict(Counter(x['jurisdicao'] for x in trechos))}")
log(f"extensao total: {sum(x['extensao_km'] for x in trechos):,.1f} km")

# ----------------------------------------------------------------- gravacao
TABELAS = [
    ("regiao_imediata", ["cod_rgi", "nome"],
     [{"cod_rgi": k, "nome": v} for k, v in sorted(regioes.items())]),
    ("tipo_equipamento", ["cod_tipo", "categoria", "descricao", "regra_osm"],
     [dict(zip(["cod_tipo", "categoria", "descricao", "regra_osm"], r)) for r in TIPOS_EQUIP]),
    ("classe_via", ["cod_classe", "tag_osm", "descricao"],
     [dict(zip(["cod_classe", "tag_osm", "descricao"], r)) for r in CLASSES_VIA]),
    ("municipio", ["cod_ibge", "nome", "uf", "cod_rgi", "area_km2", "populacao_2022", "geom"], municipios),
    ("equipamento", ["id_equipamento", "osm_tipo", "osm_id", "nome", "cod_tipo", "cod_ibge",
                     "operador", "logradouro", "geom"], equipamentos),
    ("trecho_viario", ["id_trecho", "osm_id", "cod_classe", "ref", "nome", "jurisdicao", "superficie",
                       "cod_ibge", "extensao_km", "geom"], trechos),
]


def valor_csv(v):
    if v is None:
        return ""
    if hasattr(v, "geom_type"):
        return ewkt(v)
    return v


def valor_sql(v):
    if v is None:
        return "NULL"
    if hasattr(v, "geom_type"):
        return f"'{ewkt(v)}'"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


sql = io.StringIO()
sql.write("-- dados.sql - gerado por scripts/02_tratamento.py. Nao edite a mao.\n")
sql.write("-- Execute depois de sql/schema.sql:  psql -d <banco> -f sql/dados.sql\n")
sql.write("SET client_encoding = 'UTF8';\nBEGIN;\n\n")
for nome, cols, linhas in TABELAS:
    with open(TRATADOS / f"{nome}.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for r in linhas:
            wr.writerow([valor_csv(r[c]) for c in cols])
    sql.write(f"-- {nome}: {len(linhas)} registros\n")
    for r in linhas:
        sql.write(f"INSERT INTO {nome} ({', '.join(cols)}) VALUES ({', '.join(valor_sql(r[c]) for c in cols)});\n")
    sql.write("\n")
sql.write("COMMIT;\n\nANALYZE;\n")
(RAIZ / "sql").mkdir(exist_ok=True)
(RAIZ / "sql" / "dados.sql").write_text(sql.getvalue(), encoding="utf-8", newline="\n")

total_espacial = len(municipios) + len(equipamentos) + len(trechos)
log(f"== total de feicoes espaciais: {total_espacial} ==")
(RAIZ / "scripts" / "log_tratamento.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
