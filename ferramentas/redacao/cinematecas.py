#!/usr/bin/env python3
"""Fichas das casas de cinema de repertório (Cinemateca do MAM e mostras do CCBB), montadas sem IA.

Lê o cinematecas.json da ronda (ferramentas/coleta/cinematecas.py) e grava
dados/edicoes/<edição>/cinematecas.json: uma ficha por filme (ou por sessão de curtas) e por lugar,
com as sessões que caem dentro da edição. A ficha só traz fatos (título, título original, direção,
país, ano, duração, classificação, mostra, datas, horários, sala, preço) e uma linha descritiva
montada desses fatos; o trecho da fonte fica guardado para a conferência.

Diferença para a grade dos multiplex (cinema.py, Ingresso.com): estas fichas NÃO levam
"automatica": são programação de curadoria, entram na lista do dia, nos calendários e podem ser
destaque. Levam "origem": "grade da casa" (as da Ingresso.com levam "grade de multiplex"), para
quem usa os dados abertos separar uma coisa da outra.
Uso: python3 cinematecas.py <edição AAAA-MM-DD> <caminho do cinematecas.json>
"""
import hashlib
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
from cinema import PAISES  # noqa: E402

LUGARES = {
    "mam": dict(local="Cinemateca do MAM (Auditório Cosme Alves Netto)",
                endereco="Avenida Infante Dom Henrique, 85 (Parque do Flamengo)", bairro="Centro", regiao="Centro",
                link_espaco="https://mam.rio/cinemateca/"),
    "ccbb": dict(local="Centro Cultural Banco do Brasil (CCBB)", endereco="Rua Primeiro de Março, 66",
                 bairro="Centro", regiao="Centro", link_espaco="https://ccbb.com.br/rio-de-janeiro/"),
}
FONTE = {"cinemateca": "Cinemateca do MAM (programação publicada em mam.rio)",
         "ccbb": "CCBB Rio (grade publicada na página da mostra)"}
ORIGEM = "grade da casa"


def titulo_da_sessao(s):
    fs = s["filmes"]
    if len(fs) == 1:
        return fs[0]["titulo"]
    if len(fs) <= 3:
        return " + ".join(f["titulo"] for f in fs)
    nome = s["serie"].split(" · ")[0] if s["serie"] else "Sessão de curtas"
    return f"{nome}: {len(fs)} filmes"


def ficha_do_filme(f, lang):
    """'Título original: X. Direção de D. França, 1976, 145 min.' em pt, en ou es."""
    k = {"pt": None, "en": 0, "es": 1}[lang]
    pais = f.get("pais") or ""
    if k is not None:
        pais = ", ".join(PAISES.get(x.strip(), (x.strip(), x.strip()))[k] for x in re.split(r"[,/]", pais) if x.strip())
    partes = []
    if f.get("titulo_original") and f["titulo_original"].lower() != f["titulo"].lower():
        partes.append({"pt": "Título original: ", "en": "Original title: ", "es": "Título original: "}[lang] + f["titulo_original"] + ".")
    if f.get("direcao"):
        partes.append({"pt": "Direção de ", "en": "Directed by ", "es": "Dirección de "}[lang] + f["direcao"] + ".")
    dados = [x for x in (pais, str(f["ano"]) if f.get("ano") else "", f"{f['duracao_min']} min" if f.get("duracao_min") else "") if x]
    if dados:
        partes.append(", ".join(dados) + ".")
    return " ".join(partes)


def descricao(s, lang, sala):
    fs = s["filmes"]
    if len(fs) == 1:
        texto = ficha_do_filme(fs[0], lang)
    else:
        rot = {"pt": "Sessão com {n} filmes: ", "en": "A programme of {n} films: ", "es": "Sesión con {n} películas: "}[lang]
        texto = rot.format(n=len(fs)) + "; ".join(
            f"{f['titulo']} ({', '.join(x for x in (f.get('direcao', ''), str(f.get('ano') or ''), (str(f['duracao_min']) + ' min') if f.get('duracao_min') else '') if x)})"
            for f in fs) + "."
    serie = s["serie"]
    if serie and re.fullmatch(r"(sess[aã]o especial|pr[ée]-estreia|sess[aã]o \d+)", serie.split(" · ")[0], re.I) and " · " not in serie:
        texto += " " + {"pt": serie, "en": {"pré-estreia": "Preview screening"}.get(serie.lower(), "Special screening"),
                        "es": {"pré-estreia": "Preestreno"}.get(serie.lower(), "Sesión especial")}[lang] + "."
    elif serie:
        texto += {"pt": " Mostra: ", "en": " Series: ", "es": " Ciclo: "}[lang] + serie + "."
    if sala and sala.lower() not in LUGARES["mam"]["local"].lower():
        texto += {"pt": " Sala: ", "en": " Screen: ", "es": " Sala: "}[lang] + sala + "."
    return texto.strip()


def preco(s):
    t = s.get("preco_texto") or ""
    if re.search(r"gratuit|franca", t, re.I):
        extra = " (retirada do ingresso no dia da sessão)" if re.search(r"dia da sess", t, re.I) else ""
        return "Entrada gratuita" + extra, True, 0, 0
    vals = [float(v.replace(".", "").replace(",", ".")) for v in re.findall(r"R\$\s*(\d+(?:[.,]\d{2})?)", t)]
    if vals:
        lo, hi = min(vals), max(vals)
        r = lambda v: ("R$ %.2f" % v).replace(".", ",").replace(",00", "")
        return (r(lo) if lo == hi else f"{r(lo)} a {r(hi)}"), False, lo, hi
    return "a confirmar", False, None, None


def ficha_id(lugar, titulo):
    return "grade-" + hashlib.sha1(f"{lugar}|{titulo.lower()}".encode()).hexdigest()[:10]


def montar(dados, ed):
    grupos = {}
    for s in dados["sessoes"]:
        if not (ed["inicio"] <= s["data"] <= ed["fim"]):
            continue
        grupos.setdefault((s["lugar"], titulo_da_sessao(s)), []).append(s)
    fichas = []
    for (lugar, titulo), ss in sorted(grupos.items()):
        ss = sorted(ss, key=lambda s: (s["data"], s["hora"]))
        s0 = ss[0]
        L = LUGARES[lugar]
        sala = s0.get("sala") or ("Auditório Cosme Alves Netto" if lugar == "mam" else "")
        texto, gratis, pmin, pmax = preco(s0)
        sessoes, vistos = [], set()
        for s in ss:
            if (s["data"], s["hora"]) not in vistos:
                vistos.add((s["data"], s["hora"]))
                sessoes.append({"data": s["data"], "hora": s["hora"]})
        extras = []
        for s in ss:
            for x in s.get("extras", []):
                d = f"{s['data'][8:10]}/{s['data'][5:7]}"
                extras.append(f"{x} ({d})" if len(ss) > 1 else x)
        sinopse = descricao(s0, "pt", sala) + ("" if not extras else " " + "; ".join(dict.fromkeys(extras)) + ".")
        fonte = FONTE[s0["casa"]] + (" · Cinemateca do MAM no CCBB" if lugar == "ccbb" and s0["casa"] == "cinemateca" else "")
        fichas.append(dict(
            titulo=titulo, areas=["Cinema"], tipo="evento", local=L["local"], endereco=L["endereco"],
            bairro=L["bairro"], regiao=L["regiao"], sessoes=sessoes, cartaz=None,
            preco_texto=texto, preco_min=pmin, preco_max=pmax, gratis=gratis,
            classificacao=s0.get("classificacao", ""), acessibilidade="", na_rua=False,
            sinopse=sinopse, sinopse_en=descricao(s0, "en", sala), sinopse_es=descricao(s0, "es", sala),
            fonte=fonte, link=s0["link"], link_espaco=L["link_espaco"],
            mostra_link=s0.get("mostra_link", ""),
            trecho_fonte=" || ".join(dict.fromkeys(s["trecho"] for s in ss))[:1500],
            nota_redacao="Ficha montada automaticamente da grade publicada pela própria casa, sem redação de IA "
                         "(ferramentas/coleta/cinematecas.py). Conferência: o dia da semana escrito pela casa bate com a data.",
            origem=ORIGEM, id=ficha_id(lugar, titulo)))
    return fichas


def main(edicao, caminho):
    pasta = os.path.join(RAIZ, "dados", "edicoes", edicao)
    ed = json.load(open(os.path.join(pasta, "eventos.json"), encoding="utf-8"))["edicao"]
    dados = json.load(open(caminho, encoding="utf-8"))
    fichas = montar(dados, ed)
    json.dump({"feito_em": dados.get("feito_em"), "mostras_cobertas": dados.get("mostras_cobertas", []), "fichas": fichas},
              open(os.path.join(pasta, "cinematecas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(fichas), "fichas da grade da Cinemateca do MAM e do CCBB,", sum(len(x["sessoes"]) for x in fichas), "sessões")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
