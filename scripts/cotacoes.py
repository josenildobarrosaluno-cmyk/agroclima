"""Busca preços agrícolas do Rio Grande do Sul (arroz, soja, milho, trigo) nos dados
abertos da Conab (pesquisa semanal de preços por município e por UF) e grava
data/cotacoes.json. Só escreve o arquivo se conseguir dados novos."""
import json, re, datetime, sys, io, csv
import requests

BASE = "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/"
FILES = {"municipio": "PrecosSemanalMunicipio.txt", "uf": "PrecosSemanalUF.txt"}
UA = {"User-Agent": "AgroClima/1.0 (app pessoal; github.com/josenildobarrosaluno-cmyk/agroclima)"}
PROD = re.compile(r"ARROZ|SOJA|MILHO|TRIGO", re.I)
DIAS = 150

def baixar(nome):
    r = requests.get(BASE + nome, headers=UA, timeout=180, stream=True)
    r.raise_for_status()
    r.encoding = r.encoding or "latin-1"
    linhas = r.iter_lines(decode_unicode=True)
    cab = next(linhas)
    sep = ";" if cab.count(";") >= cab.count(",") else ","
    cols = [c.strip().strip('"').lower() for c in cab.split(sep)]
    print(nome, "colunas:", cols)
    out, n, amostra = [], 0, []
    limite = datetime.date.today() - datetime.timedelta(days=DIAS)
    for ln in linhas:
        n += 1
        if not ln or not PROD.search(ln):
            continue
        vals = next(csv.reader([ln], delimiter=sep))
        d = dict(zip(cols, [v.strip() for v in vals]))
        uf = (d.get("uf") or d.get("sigla_uf") or "").upper()
        if uf != "RS":
            continue
        dt = None
        for k in ("dt_inicial_semana", "dt_final_semana", "data", "dt_referencia", "dt_comum"):
            v = d.get(k)
            if v:
                for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S"):
                    try:
                        dt = datetime.datetime.strptime(v[:19], fmt).date(); break
                    except ValueError:
                        pass
            if dt:
                break
        if dt and dt < limite:
            continue
        if len(amostra) < 5:
            amostra.append(d)
        out.append(d)
    print(nome, "linhas lidas:", n, "RS recentes:", len(out))
    for a in amostra:
        print("  exemplo:", a)
    return cols, out

def main():
    res = {"atualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "fonte": "Conab, pesquisa semanal de preços agropecuários (dados abertos)", "conab": {}, "erros": []}
    for k, nome in FILES.items():
        try:
            cols, rows = baixar(nome)
            res["conab"][k] = {"colunas": cols, "linhas": rows}
        except Exception as e:
            res["erros"].append(f"{k}: {e}")
            print("erro", k, e)
    if not any(v["linhas"] for v in res["conab"].values()):
        print("nada coletado", res["erros"]); sys.exit(1)
    with open("data/cotacoes.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
