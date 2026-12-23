"""Preços semanais de arroz, soja, milho e trigo no Rio Grande do Sul (estado e
municípios), dos dados abertos da Conab. Grava data/cotacoes.json só quando há
dados novos."""
import json, re, datetime, sys, csv, os, time
import requests

BASE = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/"
FILES = {"RS": "PrecosSemanalUF.txt", "mun": "PrecosSemanalMunicipio.txt"}
UA = {"User-Agent": "AgroClima/1.0 (app pessoal; github.com/josenildobarrosaluno-cmyk/agroclima)"}
PRODS = {"ARROZ", "SOJA", "MILHO", "TRIGO"}
SEMANAS = 16
OUT = "data/cotacoes.json"

def num(v):
    v = (v or "").strip()
    if not v:
        return None
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None

def fim_semana(txt):
    m = re.findall(r"(\d{2})-(\d{2})-(\d{4})", txt or "")
    if not m:
        return None
    d, mo, a = m[-1]
    return f"{a}-{mo}-{d}"

def nivel(t):
    t = t.upper()
    if "RECEBIDO" in t:
        return "produtor"
    if "ATACADO" in t:
        return "atacado"
    return None

def pegar(nome):
    ult = None
    for tent in range(4):
        try:
            r = requests.get(BASE + nome, headers=UA, timeout=(30, 300), stream=True)
            r.raise_for_status()
            return r
        except Exception as e:
            ult = e
            print("tentativa", tent + 1, "falhou:", e)
            time.sleep(20 * (tent + 1))
    raise ult

def baixar(nome, chave):
    r = pegar(nome)
    r.encoding = "latin-1"
    it = r.iter_lines(decode_unicode=True)
    cols = [c.strip().strip('"').lower() for c in next(it).split(";")]
    series = {}
    for ln in it:
        if not ln or "RS" not in ln:
            continue
        d = dict(zip(cols, [v.strip() for v in next(csv.reader([ln], delimiter=";"))]))
        prod = d.get("produto", "").upper()
        if prod not in PRODS or d.get("uf", "").upper() != "RS":
            continue
        nv = nivel(d.get("dsc_nivel_comercializacao", ""))
        val = num(d.get("valor_produto_kg"))
        dt = fim_semana(d.get("data_inicial_final_semana"))
        if not nv or val is None or not dt:
            continue
        classe = d.get("classificao_produto", "")
        if "ORG" in classe.upper():
            continue
        local = "RS" if chave == "RS" else d.get("nom_municipio", "").replace("-RS", "").title()
        k = (prod.lower(), nv, local, classe)
        series.setdefault(k, {})[dt] = round(val, 4)
    out = []
    for (prod, nv, local, classe), pts in series.items():
        datas = sorted(pts)[-SEMANAS:]
        out.append({"prod": prod, "nivel": nv, "local": local, "classe": classe.title(), "pts": [[x, pts[x]] for x in datas]})
    print(nome, len(out), "séries")
    return out

def main():
    series, erros = [], []
    for chave, nome in FILES.items():
        try:
            series += baixar(nome, chave)
        except Exception as e:
            erros.append(f"{nome}: {e}")
            print("erro", nome, e)
    if not series:
        # Servidor da Conab fora do ar ou com certificado com defeito: mantém os dados
        # anteriores e tenta de novo na próxima rodada, sem marcar a execução como falha.
        print("::warning::Conab indisponível nesta rodada; dados anteriores mantidos.", erros[:1])
        return
    series.sort(key=lambda s: (s["prod"], s["nivel"], s["local"] != "RS", s["local"]))
    antigo = None
    if os.path.exists(OUT):
        try:
            antigo = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            pass
    if antigo and antigo.get("series") == series:
        print("sem novidades"); return
    res = {"atualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "fonte": "Conab, pesquisa semanal de preços agropecuários (dados abertos)",
           "unidade": "R$/kg", "series": series, "erros": erros}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print("gravado")

if __name__ == "__main__":
    main()
