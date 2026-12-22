"""Busca cotações agrícolas (arroz, soja, milho, trigo) e grava data/cotacoes.json.
Fonte: páginas públicas de cotações do Notícias Agrícolas (que reúnem Cepea/Esalq,
CME Group, B3 e praças do mercado físico)."""
import json, re, datetime, sys, time
import requests
from bs4 import BeautifulSoup

PAGES = {
    "arroz": "https://www.noticiasagricolas.com.br/cotacoes/arroz",
    "soja": "https://www.noticiasagricolas.com.br/cotacoes/soja",
    "milho": "https://www.noticiasagricolas.com.br/cotacoes/milho",
    "trigo": "https://www.noticiasagricolas.com.br/cotacoes/trigo",
}
UA = {"User-Agent": "Mozilla/5.0 (AgroClima; app pessoal; +https://github.com/josenildobarrosaluno-cmyk/agroclima)"}
DATE = re.compile(r"(\d{2}/\d{2}/\d{4})")

def clean(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for tbl in soup.find_all("table"):
        head = [clean(th.get_text(" ")) for th in tbl.find_all("th")]
        rows = []
        for tr in tbl.find_all("tr"):
            tds = tr.find_all("td")
            if tds:
                rows.append([clean(td.get_text(" ")) for td in tds])
        if not rows:
            continue
        h = tbl.find_previous(["h2", "h3"])
        title = clean(h.get_text(" ")) if h else ""
        box = tbl
        for _ in range(6):
            if box.parent is None:
                break
            box = box.parent
            if box.find(["h2", "h3"]):
                break
        txt = clean(box.get_text(" "))
        fonte = ""
        m = re.search(r"Fonte:\s*(.+?)(?:\s+(?:Data|Praça|Tipo|Contrato|Vencimento|Fechamento|Atualizado)\b|$)", txt)
        if m:
            fonte = m.group(1)[:80]
        data = ""
        m = re.search(r"(?:Atualizado em|Fechamento|Data)\s*:?\s*" + DATE.pattern, txt)
        if m:
            data = m.group(1)
        elif DATE.search(" ".join(rows[0])):
            data = DATE.search(" ".join(rows[0])).group(1)
        out.append({"titulo": title, "fonte": fonte, "data": data, "cab": head, "linhas": rows[:40]})
    return out

def main():
    res = {"atualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "produtos": {}, "erros": []}
    for k, url in PAGES.items():
        try:
            r = requests.get(url, headers=UA, timeout=30)
            r.raise_for_status()
            res["produtos"][k] = parse(r.text)
        except Exception as e:
            res["erros"].append(f"{k}: {e}")
        time.sleep(2)
    if not any(res["produtos"].values()):
        print("nada coletado", res["erros"]); sys.exit(1)
    with open("data/cotacoes.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print({k: len(v) for k, v in res["produtos"].items()}, res["erros"])

if __name__ == "__main__":
    main()
