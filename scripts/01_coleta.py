"""
01_coleta.py - Coleta dos dados brutos da base bdg-ri-ipatinga.

Fontes:
  * IBGE - API de Localidades (v1): municipios da Regiao Geografica
    Intermediaria de Ipatinga (cod. 3105) e suas regioes imediatas.
  * IBGE - API de Malhas (v3): limites municipais (GeoJSON, SIRGAS 2000).
  * IBGE - SIDRA, tabela 4709 (Censo 2022): populacao residente.
  * OpenStreetMap via Overpass API: equipamentos de saude/educacao e
    vias principais (highway = motorway..tertiary) dentro do retangulo
    envolvente da regiao.

Saida: dados/brutos/ (arquivos exatamente como recebidos) e
dados/brutos/coleta.json (data/hora e URLs de cada requisicao).

Uso:  python scripts/01_coleta.py
"""
import json
import pathlib
import time
from datetime import datetime, timezone

import requests

RAIZ = pathlib.Path(__file__).resolve().parents[1]
BRUTOS = RAIZ / "dados" / "brutos"
BRUTOS.mkdir(parents=True, exist_ok=True)

COD_RGINT = 3105  # Regiao Geografica Intermediaria de Ipatinga (MG)
UA = {"User-Agent": "bdg-coleta-academica/1.0 (exercicio CSI803)"}
OVERPASS = "https://overpass-api.de/api/interpreter"

log = []


def baixar(url, destino, params=None, data=None, tentativas=4):
    for i in range(tentativas):
        try:
            if data is None:
                r = requests.get(url, params=params, headers=UA, timeout=300)
            else:
                r = requests.post(url, data=data, headers=UA, timeout=600)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            if i == tentativas - 1:
                raise
            print(f"  falhou ({e}); tentando de novo...")
            time.sleep(15 * (i + 1))
    (BRUTOS / destino).write_bytes(r.content)
    log.append({
        "arquivo": destino,
        "url": r.url,
        "metodo": "POST" if data else "GET",
        "coletado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bytes": len(r.content),
    })
    print(f"  {destino}: {len(r.content):,} bytes")
    return r


print("1/5 IBGE localidades")
r = baixar(
    f"https://servicodados.ibge.gov.br/api/v1/localidades/regioes-intermediarias/{COD_RGINT}/municipios",
    "ibge_localidades_municipios.json",
)
codigos = [m["id"] for m in r.json()]

print("2/5 IBGE malha municipal")
baixar(
    f"https://servicodados.ibge.gov.br/api/v3/malhas/regioes-intermediarias/{COD_RGINT}",
    "ibge_malha_municipios.geojson",
    params={"formato": "application/vnd.geo+json", "intrarregiao": "municipio", "qualidade": "maxima"},
)

print("3/5 IBGE SIDRA - populacao Censo 2022 (tabela 4709)")
baixar(
    "https://apisidra.ibge.gov.br/values/t/4709/n6/" + ",".join(map(str, codigos)) + "/v/93/p/2022",
    "ibge_sidra_4709_populacao_2022.json",
)

# Retangulo envolvente da regiao (com pequena folga) para o Overpass
malha = json.loads((BRUTOS / "ibge_malha_municipios.geojson").read_text(encoding="utf-8"))
xs, ys = [], []


def coords(c):
    if isinstance(c[0], (int, float)):
        xs.append(c[0]); ys.append(c[1])
    else:
        for k in c:
            coords(k)


for f in malha["features"]:
    coords(f["geometry"]["coordinates"])
s, w, n, e = min(ys) - 0.01, min(xs) - 0.01, max(ys) + 0.01, max(xs) + 0.01
bbox = f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"
print("   bbox (s,w,n,e):", bbox)

print("4/5 OSM equipamentos de saude e educacao")
q_equip = f"""
[out:json][timeout:300][bbox:{bbox}];
(
  nwr["amenity"~"^(school|kindergarten|college|university|hospital|clinic|doctors|dentist|pharmacy)$"];
  nwr["healthcare"~"^(centre|hospital|clinic)$"];
);
out center tags;
"""
baixar(OVERPASS, "osm_equipamentos.json", data={"data": q_equip})
time.sleep(10)

print("5/5 OSM vias principais")
q_vias = f"""
[out:json][timeout:300][bbox:{bbox}];
way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"];
out geom tags;
"""
baixar(OVERPASS, "osm_vias.json", data={"data": q_vias})

meta = {
    "regiao_intermediaria": COD_RGINT,
    "bbox_overpass": bbox,
    "consultas_overpass": {"equipamentos": q_equip.strip(), "vias": q_vias.strip()},
    "requisicoes": log,
}
(BRUTOS / "coleta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("ok")
