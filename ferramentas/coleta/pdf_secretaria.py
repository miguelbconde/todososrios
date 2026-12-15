#!/usr/bin/env python3
"""Busca automática do PDF semanal da Secretaria Municipal de Cultura (sem IA).

A Secretaria publica toda semana um PDF com a programação da rede municipal (quinta a quarta),
linkado em https://cultura.prefeitura.rio/agendacultural/. Este robô:

1. lê a página da agenda e procura o link do PDF;
2. se a página não abrir, tenta os nomes de arquivo que a Secretaria costuma usar
   (ex.: PROGRAMACAO-SEMANAL-DE-10-a-16_12-1.pdf), na pasta de uploads do mês;
3. se achar um PDF novo, grava em entrada/ (a redação do Claude lê de lá às quintas).

Sempre escreve dados/coleta/pdf_secretaria.json com o que tentou e o que achou.
Uso: python3 ferramentas/coleta/pdf_secretaria.py
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENTRADA = os.path.join(RAIZ, "entrada")
STATUS = os.path.join(RAIZ, "dados", "coleta", "pdf_secretaria.json")
SITE = "https://cultura.prefeitura.rio"
PAGINAS = [SITE + "/agendacultural/", SITE + "/agenda-cultural/", SITE + "/"]
UPLOADS = SITE + "/wp-content/uploads/sites/38"
AGENTE = ("Mozilla/5.0 (compatible; TodosOsRiosBot/0.3; agenda cultural aberta do Rio de Janeiro; "
          "+https://todososrios.com.br/; abreterio@gmail.com)")
NEGADO = "requisi"  # a página de bloqueio diz "Requisição Negada"


def pedir(url, metodo="GET", limite=30):
    req = urllib.request.Request(url, method=metodo, headers={
        "User-Agent": AGENTE, "Accept": "text/html,application/pdf,*/*;q=0.8", "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=limite) as r:
            return r.status, r.headers.get("Content-Type", ""), (r.read() if metodo == "GET" else b"")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "") if e.headers else "", b""
    except Exception as e:  # rede, tempo esgotado
        return 0, str(e)[:120], b""


def hoje_rio():
    return (dt.datetime.utcnow() - dt.timedelta(hours=3)).date()


def quinta_alvo(d):
    """A edição vale de quinta a quarta. Na quarta já procuramos a da quinta seguinte."""
    wd = d.weekday()  # seg=0 ... qua=2, qui=3
    if wd == 2:
        return d + dt.timedelta(days=1)
    return d - dt.timedelta(days=(wd - 3) % 7)


def nomes_provaveis(qui):
    qua = qui + dt.timedelta(days=6)
    d1, d2, m1, m2 = f"{qui.day:02d}", f"{qua.day:02d}", f"{qui.month:02d}", f"{qua.month:02d}"
    d1s = [d1] + (["1°", "1"] if qui.day == 1 else [])
    datas = []
    for a in d1s:
        for sep in ("a", "A"):
            datas += [f"{a}-{sep}-{d2}_{m2}", f"{a}_{m1}-{sep}-{d2}_{m2}", f"{a}-{sep}-{d2}-{m2}",
                      f"{a}.{m1}-{sep}-{d2}.{m2}", f"{a}-{sep}-{d2}.{m2}"]
    prefixos = ["PROGRAMACAO-SEMANAL-DE-", "SECRETARIA-MUNICIPAL-DE-CULTURA-programacao-de-", "PROGRAMACAO-DE-",
                "SECRETARIA-MUNICIPAL-DE-CULTURA-programacao-", "PROGRAMACAO-", "PROGRAMACAO-CULTURAL-DE-"]
    sufixos = ["", "-1", "-2", "-3", "-FINAL", "-4"]
    vistos = []
    for suf in sufixos:
        for pre in prefixos:
            for dat in dict.fromkeys(datas):
                n = f"{pre}{dat}{suf}.pdf"
                if n not in vistos:
                    vistos.append(n)
    pastas = list(dict.fromkeys([(qui - dt.timedelta(days=2)).strftime("%Y/%m"), qui.strftime("%Y/%m")]))
    return [f"{UPLOADS}/{p}/{urllib.request.quote(n)}" for n in vistos for p in pastas]


def links_da_pagina(corpo):
    texto = html.unescape(corpo.decode("utf-8", "replace"))
    achados = re.findall(r"""https?://[^\s"'<>]+?\.pdf""", texto, flags=re.I)
    return [u for u in dict.fromkeys(achados) if "/uploads/" in u and re.search(r"program", u, re.I)]


def ja_temos(conteudo):
    h = hashlib.sha256(conteudo).hexdigest()
    for n in os.listdir(ENTRADA):
        if n.lower().endswith(".pdf"):
            with open(os.path.join(ENTRADA, n), "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() == h:
                    return n
    return None


def main():
    qui = quinta_alvo(hoje_rio())
    st = {"feito_em": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "edicao": f"{qui} a {qui + dt.timedelta(days=6)}",
          "pagina": [], "tentativas_de_nome": 0, "bloqueado": False, "achado": None, "gravado": None}
    candidatos = []
    for p in PAGINAS:
        cod, tipo, corpo = pedir(p)
        negado = NEGADO in corpo[:400].decode("utf-8", "replace").lower() and len(corpo) < 2000
        st["pagina"].append({"url": p, "codigo": cod, "negado": negado})
        if cod == 200 and not negado:
            candidatos = links_da_pagina(corpo)
            if candidatos:
                break
    # Na página, o PDF mais recente costuma vir primeiro; preferimos o que cita o dia da quinta-alvo.
    dia = f"{qui.day:02d}"
    candidatos.sort(key=lambda u: 0 if re.search(rf"(?<!\d){dia}(?!\d)", u.rsplit("/", 1)[-1]) else 1)

    if not candidatos:
        for i, url in enumerate(nomes_provaveis(qui)):
            cod, tipo, _ = pedir(url, "HEAD", 20)
            st["tentativas_de_nome"] = i + 1
            if cod == 200 and "pdf" in tipo.lower():
                candidatos = [url]
                break
            if cod == 200 and "html" in tipo.lower() and i < 3:  # o bloqueio responde 200 com página HTML
                st["bloqueado"] = True
                break
            time.sleep(0.15)

    for url in candidatos[:3]:
        cod, tipo, conteudo = pedir(url, "GET", 90)
        if cod != 200 or not conteudo.startswith(b"%PDF"):
            st["bloqueado"] = st["bloqueado"] or (cod == 200)
            continue
        st["achado"] = url
        repetido = ja_temos(conteudo)
        if repetido:
            st["gravado"] = f"já estava em entrada/ como {repetido}"
        else:
            nome = urllib.request.unquote(url.rsplit("/", 1)[-1])
            nome = re.sub(r"[^A-Za-z0-9._-]", "", nome.replace("°", "")) or f"programacao-{qui}.pdf"
            with open(os.path.join(ENTRADA, nome), "wb") as f:
                f.write(conteudo)
            st["gravado"] = nome
        break

    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    with open(STATUS, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(st, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
