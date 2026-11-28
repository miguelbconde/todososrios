#!/usr/bin/env python3
"""Troca o link da Secretaria Municipal de Cultura pela página do próprio evento (decisão editorial de 28/11/2026).

A página da agenda da Secretaria (cultura.prefeitura.rio/agendacultural) só leva ao PDF semanal: não serve ao leitor.
Regra: o link da ficha é, nesta ordem, (1) a página do próprio evento (site do espaço ou da produção, Sympla, Fever,
Uhuu ou outra venda oficial), (2) a página do espaço com aquela programação ou exposição, (3) só em último caso a
página da Secretaria.

Este programa olha as fichas em cartaz cujo link ainda é o da Secretaria e procura, na extração mais recente das
plataformas (ramo coleta-bruta, plataformas.json), a página do mesmo evento. Só aceita casamento seguro: título
equivalente, mesmo lugar e (para eventos) uma data em comum. Também aproveita um link de evento que já esteja
guardado no trecho da fonte. Grava uma entrega pronta com as trocas e lista o que sobrou para a redação procurar.

Uso:
    python3 -I ferramentas/redacao/links.py /home/claude/bruta /home/claude/trabalho/entrega-links.json
    python3 ferramentas/entregar.py /home/claude/trabalho/entrega-links.json
"""
import datetime as dt
import difflib
import json
import os
import re
import sys
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SMC = "cultura.prefeitura.rio"
URL = re.compile(r"https?://[^\s|<>\"')]+")
EVENTO_URL = ("sympla.com.br", "feverup.com", "uhuu.com", "bilheteriadigital.com", "eventim.com.br", "ingresso.com")
VAZIAS = {"com", "para", "dos", "das", "del", "the", "uma", "por", "espetaculo", "show", "municipal", "cultural",
          "centro", "teatro", "arena", "areninha", "espaco", "carioca", "rio", "janeiro", "museu", "casa", "biblioteca"}
GENERICOS = ("visitacao", "visita diaria", "vista diaria", "visite o", "visita educativa", "agendamento",
             "solicitacao de horario", "ingresso de entrada")


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


def toks(s):
    return {w for w in norm(s).split() if len(w) > 2 and w not in VAZIAS}


def e_smc(link):
    return SMC in (link or "")


def em_cartaz(f, hoje):
    if f["tipo"] == "evento":
        return any(s["data"] >= hoje for s in f.get("sessoes", []))
    return ((f.get("cartaz") or {}).get("fim") or "9999") >= hoje


def titulo_casa(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if difflib.SequenceMatcher(None, na, nb).ratio() >= 0.85:
        return True
    ta, tb = toks(a), toks(b)
    # o título da ficha inteiro contido no da plataforma (ou o contrário), com pelo menos duas palavras de peso
    return len(ta) >= 2 and (ta <= tb or (len(tb) >= 2 and tb <= ta))


def lugar_casa(f, e):
    tl = toks(f["local"])
    te = toks((e.get("local") or "") + " " + (e.get("organizador") or "") + " " + (e.get("endereco") or ""))
    return bool(tl) and len(tl & te) / len(tl) >= 0.5


def data_casa(f, e):
    if f["tipo"] != "evento":
        return True
    ini = (e.get("inicio") or "")[:10]
    fim = (e.get("fim") or e.get("inicio") or "")[:10]
    return any(ini <= s["data"] <= fim or s["data"] == ini for s in f.get("sessoes", []))


def candidatos(plat):
    out = []
    for nome in ("sympla", "fever", "uhuu"):
        bloco = plat.get(nome) or {}
        for chave in ("eventos", "infantis"):
            lista = bloco.get(chave) if isinstance(bloco, dict) else None
            for e in lista if isinstance(lista, list) else []:
                if e.get("link") and e.get("titulo") and not any(g in norm(e["titulo"]) for g in GENERICOS):
                    out.append(dict(e, _plataforma=nome))
    return out


def link_no_trecho(f):
    for u in URL.findall((f.get("trecho_fonte") or "") + " " + (f.get("nota_redacao") or "")):
        if not e_smc(u) and any(d in u for d in EVENTO_URL):
            return u.rstrip(".,;")
    return ""


def main(bruta, saida):
    hoje = dt.date.today().isoformat()
    fichas = json.load(open(os.path.join(RAIZ, "dados", "fichas.json"), encoding="utf-8"))["fichas"]
    arq = os.path.join(bruta, "plataformas.json")
    cands = candidatos(json.load(open(arq, encoding="utf-8"))) if os.path.exists(arq) else []
    alvo = [f for f in fichas if e_smc(f["link"]) and em_cartaz(f, hoje)]
    trocas, sobra = [], []
    quando = dt.date.today().strftime("%d/%m")
    for f in alvo:
        novo, de_onde = link_no_trecho(f), "o trecho da fonte"
        if not novo:
            achados = [e for e in cands if titulo_casa(f["titulo"], e["titulo"]) and lugar_casa(f, e) and data_casa(f, e)]
            links = {e["link"] for e in achados}
            if len(links) == 1:
                novo, de_onde = links.pop(), f"a {achados[0]['_plataforma'].capitalize()} ({achados[0]['titulo']})"
        if novo:
            nota = (f.get("nota_redacao") or "").strip()
            nota = (nota + " " if nota else "") + (f"Link trocado em {quando}: a página da Secretaria deu lugar à "
                                                   f"página do evento, achada em {de_onde}.")
            trocas.append({"id": f["id"], "link": novo, "nota_redacao": nota})
        else:
            sobra.append(f)
    json.dump({"fichas": trocas, "nota": f"Links: {len(trocas)} fichas da rede municipal saem da página da Secretaria "
                                         f"para a página do evento"},
              open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(alvo)} fichas em cartaz com o link da Secretaria; {len(trocas)} trocas seguras gravadas em {saida}.")
    if sobra:
        print("Sem página achada na ronda (procure a do evento; se não houver, a do espaço; a da Secretaria só em último caso):")
        for f in sobra:
            print(f"  {f['id']} | {f['titulo']} | {f['local']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
