#!/usr/bin/env python3
"""Grade de sessões das casas de cinema de repertório (desde 16/12/2026, pedido do MigShow).

A ronda geral (coletar.py) guarda só um pedaço do texto de cada página, e as grades de cinema
ficavam de fora: na Cinemateca do MAM a lista de sessões vem depois das descrições das mostras
e caía além do corte; no CCBB, as mostras de cinema viravam uma ficha única "em cartaz".
Este leitor (sem IA) lê essas páginas inteiras e tira delas uma linha por sessão:

  Cinemateca do MAM (fonte F097)
    mam.rio/cinemateca/agenda/este-mes/           programação do mês: Auditório Cosme Alves Netto e,
                                                  na mesma página, a Cinemateca do MAM no CCBB
    mam.rio/cinemateca/cinemateca-no-ccbbrj/      a grade da Cinemateca no CCBB, em página própria
    perto da virada do mês, tenta também a página do mês seguinte, se já existir
    (a programação online, no Vimeo, e as sessões externas do "+ Cinemateca" ficam de fora)
  CCBB Rio (fonte F019)
    ccbb.com.br/rio-de-janeiro/programacao/       a listagem: só as atrações marcadas como Cinema
    a página de cada mostra                       a grade (dia, hora, filme, direção, ano, duração,
                                                  classificação); se a página não trouxer a grade em
                                                  texto, tenta o PDF de programação que ela ligar; se
                                                  nada der, a mostra fica como está (ficha "em cartaz")
                                                  e o motivo vai para o relatório

Cada sessão passa por uma conferência: o dia da semana escrito pela casa tem de bater com a data.
Sessão que não bate fica de fora e vai para o relatório.

Grava:
  <pasta da ronda>/cinematecas.json   as sessões, com o trecho exato da fonte (fica no ramo temporário)
  dados/coleta/cinematecas.md         relatório público: quantas sessões, de onde, e o que não deu para ler
Imprime "ALARME: ..." quando a Cinemateca, que sempre tem sessões, não devolve nenhuma.

Boas maneiras: as mesmas da ronda (identifica-se como TodosOsRiosBot, obedece ao robots.txt,
pausa entre visitas, nada de login). São poucas visitas por dia: 2 ou 3 no MAM e 1 + uma por
mostra de cinema no CCBB.
Uso: python3 cinematecas.py <pasta da ronda>
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from urllib.parse import urljoin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coletar import baixar, permitido, texto_limpo, PAUSA, RAIZ  # noqa: E402

BRT = dt.timezone(dt.timedelta(hours=-3))
HOJE = dt.date.fromisoformat(os.environ["HOJE"]) if os.environ.get("HOJE") else dt.datetime.now(BRT).date()

MAM_MES = "https://mam.rio/cinemateca/agenda/este-mes/"
MAM_CCBB = "https://mam.rio/cinemateca/cinemateca-no-ccbbrj/"
CCBB_LISTA = "https://ccbb.com.br/rio-de-janeiro/programacao/"

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
MES_ABREV = {m[:3]: i + 1 for i, m in enumerate(MESES)}          # jan, fev, mar ... dez
DIAS_SEMANA = {"seg": 0, "ter": 1, "qua": 2, "qui": 3, "sex": 4, "sáb": 5, "sab": 5, "dom": 6}

# Os lugares, como a redação já os escreve nas fichas
LUGARES = {
    "mam": dict(local="Cinemateca do MAM (Auditório Cosme Alves Netto)", sala="Auditório Cosme Alves Netto",
                endereco="Avenida Infante Dom Henrique, 85 (Parque do Flamengo)", bairro="Centro", regiao="Centro",
                link_espaco="https://mam.rio/cinemateca/", fonte_id="F097"),
    "ccbb": dict(local="Centro Cultural Banco do Brasil (CCBB)", sala="", endereco="Rua Primeiro de Março, 66",
                 bairro="Centro", regiao="Centro", link_espaco="https://ccbb.com.br/rio-de-janeiro/", fonte_id="F019"),
}


def sem_acento(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def limpar(h):
    """Texto de um pedaço de HTML, numa linha só."""
    t = re.sub(r"<[^>]+>", " ", h or "")
    return re.sub(r"[ \t\xa0​]+", " ", html.unescape(t)).strip()


# ------------------------------------------------------------------ datas
def data_da_sessao(dia, mes, dia_semana=None, anos=(), referencia=None):
    """Data completa de uma sessão escrita sem o ano. Escolhe o ano entre os sugeridos pela página (e o
    corrente e o seguinte), preferindo o que faz o dia da semana bater e fica mais perto da referência.
    Devolve None se o dia da semana escrito pela casa não bate com nenhum ano plausível."""
    ref = referencia or HOJE
    candidatos = sorted(set(list(anos) + [ref.year - 1, ref.year, ref.year + 1]))
    opcoes = []
    for a in candidatos:
        try:
            d = dt.date(a, mes, dia)
        except ValueError:
            continue
        if dia_semana is not None and d.weekday() != dia_semana:
            continue
        opcoes.append((a not in anos, abs((d - ref).days), d))
    return min(opcoes)[2] if opcoes else None


def hora_iso(h, m):
    h, m = int(h), int(m or 0)
    return f"{h:02d}:{m:02d}" if 0 <= h <= 23 and 0 <= m <= 59 else None


# ------------------------------------------------------------------ filmes
CLASSIF = re.compile(r"(?:classifica[cç][aã]o(?:\s+indicativa)?\s*:?\s*)(livre|\d{1,2}\s*anos)", re.I)
DURACAO = re.compile(r"\b(\d{1,3})\s*(?:[’'′]|min\b)")


def ler_filme_mam(trecho, titulo_forte=""):
    """Um filme no formato da Cinemateca: 'Título (Original), de Direção. País, Ano. Com ... 77’. ...'."""
    t = trecho.strip(" .+")
    m = re.match(r"(?P<t>.+?)\s*(?:\((?P<o>[^()]+)\))?\s*,\s+de\s+(?P<d>.+?)\.\s+(?P<resto>.*)$", t, re.S)
    if not m:
        return None
    titulo = (titulo_forte or m.group("t")).strip(" ,")
    f = {"titulo": titulo, "titulo_original": (m.group("o") or "").strip(), "direcao": m.group("d").strip()}
    pa = re.match(r"(?P<p>[^.,\d][^.,]*?)\s*,\s*(?P<a>(?:18|19|20)\d\d)\b", m.group("resto"))
    if pa:
        f["pais"], f["ano"] = pa.group("p").strip(), int(pa.group("a"))
    du = DURACAO.search(m.group("resto"))
    if du:
        f["duracao_min"] = int(du.group(1))
    return f


EXTRAS = re.compile(r"(sess[aã]o (?:com presen[cç]a[^.]*|comentada[^.]*)|\+\s*(?:debate|conversa)[^.+]*|debate com [^.+]*|"
                    r"conversa com [^.+]*|vers[aã]o restaurada)", re.I)


def extras_da_sessao(texto):
    """Informações práticas curtas (presença de convidados, debate, cópia restaurada), sem a sinopse da casa."""
    saida = []
    for m in EXTRAS.finditer(texto):
        x = re.sub(r"^\+\s*", "", m.group(1)).strip(" .")
        x = x[0].upper() + x[1:]
        if x not in saida:
            saida.append(x)
    return saida[:3]


# ------------------------------------------------------------------ Cinemateca do MAM
CABECA_SESSAO = re.compile(r"^\s*(SEG|TER|QUA|QUI|SEX|S[ÁA]B|DOM)\s+(\d{1,2})\s+([A-ZÇ]{3})[A-ZÇ]*\s*[.·•–-]\s*(\d{1,2})\s*h\s*(\d{2})?\s*$", re.I)
CABECA_MES = re.compile(r"^\s*(" + "|".join(MESES) + r")\s+(20\d\d)\s*$", re.I)


def secao_do_titulo(t, atual):
    u = sem_acento(t).upper()
    if "ONLINE" in u or "POR AI" in u or "PROGRAMACAO EXTERNA" in u or "+ CINEMATECA" in u:
        return None                                          # Vimeo e sessões em outros espaços: fora
    if "NO CCBB" in u:
        return "ccbb"
    if "AUDITORIO" in u or u.strip() == "CINEMATECA DO MAM":
        return "mam"
    return atual


def sessoes_mam(h, endereco, secao_inicial):
    """Sessões de uma página da Cinemateca. secao_inicial: 'mam' (programação do mês) ou 'ccbb' (página do CCBB)."""
    saida, recusadas, outras = [], [], []
    secao, anos, mes_pagina = secao_inicial, [], None
    precos = {}             # seção -> texto de ingresso dito na página ("Ingressos gratuitos, ...")
    salas = {}
    for m in re.finditer(r"<(h[1-4])\b[^>]*>(.*?)</\1>|<p\b[^>]*>(.*?)</p>", h, re.S | re.I):
        if m.group(1):
            t = limpar(m.group(2))
            mm = CABECA_MES.match(t)
            if mm:
                mes_pagina = MESES.index(mm.group(1).lower()) + 1
                anos.append(int(mm.group(2)))
                continue
            secao = secao_do_titulo(t, secao)
            continue
        corpo = m.group(3)
        partes = re.split(r"<br\s*/?>", corpo, maxsplit=1, flags=re.I)
        cabeca = limpar(partes[0])
        if secao is None:
            continue
        cm = CABECA_SESSAO.match(cabeca)
        if not cm:
            t = limpar(corpo)
            if re.match(r"(ingressos?|entrada)\b", t, re.I) and len(t) < 300:
                precos[secao] = t
            sm = re.search(r"\b(sala de cinema \d+|cinema [ivx\d]+)\b", t, re.I)
            if sm and len(t) < 120:
                salas[secao] = sm.group(1)[0].upper() + sm.group(1)[1:]
            continue
        if len(partes) < 2:
            continue
        ds, dia, mes_txt, hh, mi = cm.groups()
        mes = MES_ABREV.get(sem_acento(mes_txt)[:3])
        hora = hora_iso(hh, mi)
        data = data_da_sessao(int(dia), mes, DIAS_SEMANA[sem_acento(ds)[:3]], anos) if mes else None
        texto = limpar(partes[1])
        trecho = f"{cabeca} — {texto}"
        if not data or not hora:
            recusadas.append(f"{cabeca}: o dia da semana não bate com a data, ou a hora é inválida")
            continue
        # série/mostra: o texto antes do primeiro ponto, se vier antes do primeiro título em negrito
        corpo_html = partes[1]
        fortes = [limpar(x) for x in re.findall(r"<strong>(.*?)</strong>", corpo_html, re.S | re.I)]
        fortes = [x for x in fortes if x and not re.match(r"^(conversa|debate)\b", x, re.I)]
        serie = ""
        ms = re.match(r"([^.]{2,90}?)\.\s+(.*)$", texto, re.S)
        if ms and (not fortes or not ms.group(1).strip().startswith(fortes[0][:12])):
            serie, resto = ms.group(1).strip(), ms.group(2)
        else:
            resto = texto
        filmes = []
        pedacos = [p for p in re.split(r"\s\+\s", resto) if p.strip()]
        for i, p in enumerate(pedacos):
            p = p.strip()
            # o título vem em negrito; o que vier antes dele no primeiro filme é parte da série
            # ("Cineclube Pedagogias da Imagem. <b>Lendo o mundo</b>", "Sessão 1. <b>O jardim mágico</b>")
            forte = next((x for x in fortes if len(x) > 1 and x in p), "")
            if forte and p.index(forte) > 0:
                antes = p[:p.index(forte)].strip(" .")
                if i == 0 and antes:
                    serie = f"{serie} · {antes}" if serie else antes
                p = p[p.index(forte):]
            f = ler_filme_mam(p, forte)
            if f:
                filmes.append(f)
        if not filmes:   # mesa, debate, aula: não é sessão de filme
            outras.append(f"{cabeca}: {texto[:70]}…")
            continue
        cl = CLASSIF.search(texto)
        preco = precos.get(secao, "")
        if re.search(r"entrada (franca|gratuita)|sess[aã]o gratuita|ingressos? gratuitos?", texto, re.I):
            preco = "Entrada gratuita"
        saida.append({"casa": "cinemateca", "lugar": secao, "data": data.isoformat(), "hora": hora, "serie": serie,
                      "filmes": filmes, "classificacao": (cl.group(1).capitalize() if cl else ""),
                      "extras": extras_da_sessao(texto), "preco_texto": preco, "sala": salas.get(secao, ""),
                      "link": endereco, "mostra_link": "", "trecho": trecho[:900]})
    # preço e sala ditos depois das primeiras sessões também valem para a seção inteira
    for s in saida:
        s["preco_texto"] = s["preco_texto"] or precos.get(s["lugar"], "")
        s["sala"] = s["sala"] or salas.get(s["lugar"], "")
    return saida, recusadas, outras


def paginas_do_mam():
    """Programação do mês, página da Cinemateca no CCBB e, perto da virada, a do mês seguinte (se existir)."""
    lista = [(MAM_MES, "mam"), (MAM_CCBB, "ccbb")]
    if HOJE.day >= 20:
        prox = (HOJE.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
        nome = f"{MESES[prox.month - 1]}-{prox.year}".replace("ç", "c")
        lista += [("https://mam.rio/cinemateca/agenda/proximo-mes/", "mam"),
                  (f"https://mam.rio/cinemateca/agenda/{nome}/", "mam")]
    return lista


def cinemateca(relatorio):
    sessoes, vistas = [], set()
    for url, secao in paginas_do_mam():
        time.sleep(PAUSA)
        if not permitido(url):
            relatorio.append(f"- {url}: o site proíbe a leitura automática desta página (robots.txt); não lida.")
            continue
        st, final, _, h = baixar(url, 3_000_000)
        if st != 200:
            if url in (MAM_MES, MAM_CCBB):
                relatorio.append(f"- {url}: não abriu (código {st}).")
            continue        # página do mês seguinte ainda não publicada: normal
        ss, recusadas, outras = sessoes_mam(h, final, secao)
        novas = 0
        for s in ss:
            chave = (s["lugar"], s["data"], s["hora"])
            if chave not in vistas:       # a grade do CCBB aparece nas duas páginas da Cinemateca
                vistas.add(chave)
                sessoes.append(s)
                novas += 1
        relatorio.append(f"- {final}: {len(ss)} sessões lidas ({novas} novas)" + (f"; {len(recusadas)} recusadas" if recusadas else "")
                         + (f"; {len(outras)} atividades que não são filme (mesas, aulas) ficaram de fora" if outras else "") + ".")
        relatorio += [f"  - recusada: {r}" for r in recusadas]
    return sessoes


# ------------------------------------------------------------------ CCBB
DIA_CCBB = re.compile(r"^\s*(?:(segunda|ter[cç]a|quarta|quinta|sexta|s[aá]bado|domingo)(?:-feira)?\s*,?\s*)?(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?"
                      r"\s*(?:[-–(,]?\s*(segunda|ter[cç]a|quarta|quinta|sexta|s[aá]bado|domingo)(?:-feira)?\)?)?\s*$", re.I)
DIA_CCBB_EXTENSO = re.compile(r"^\s*(?:(segunda|ter[cç]a|quarta|quinta|sexta|s[aá]bado|domingo)(?:-feira)?\s*,?\s*)?(\d{1,2})\s+de\s+("
                              + "|".join(MESES) + r")\s*$", re.I)
SESSAO_CCBB = re.compile(r"^\s*(\d{1,2})\s*h\s*(\d{2})?\s*(?:[,–\-:|]\s*|\s+)(.+)$", re.I)
NOME_DIA = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4, "sabado": 5, "domingo": 6}


def ler_filme_ccbb(texto):
    """'Kramer vs. Kramer , de Robert Benton | 1979 | 105 min | 14 anos | Sessão comentada com ...'
    Devolve (filme, classificação, extras) ou None se a linha não é de filme (curso, debate)."""
    partes = [p.strip() for p in texto.split("|")]
    cab = partes[0]
    m = re.match(r"(?P<t>.+?)\s*(?:\((?P<o>[^()]+)\))?\s*,\s+de\s+(?P<d>.+?)\s*$", cab)
    if not m:
        m = re.match(r"(?P<t>.+?)\s*(?:\((?P<o>[^()]+)\))?\s*[,.–-]\s+(?:dir\.|dire[cç][aã]o:?)\s+(?P<d>.+?)\s*$", cab, re.I)
    resto = " | ".join(partes[1:])
    ano = re.search(r"\b((?:18|19|20)\d\d)\b", resto)
    dur = re.search(r"\b(\d{1,3})\s*(?:min|’|'|′)", resto)
    if not m or not (ano or dur):
        return None
    f = {"titulo": m.group("t").strip(" ,"), "titulo_original": (m.group("o") or "").strip(), "direcao": m.group("d").strip()}
    if ano:
        f["ano"] = int(ano.group(1))
    if dur:
        f["duracao_min"] = int(dur.group(1))
    pais = next((p for p in partes[1:] if re.fullmatch(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ][^\d|]{2,40}", p) and not re.search(r"anos|livre|sess|legend|dublad", p, re.I)), "")
    if pais:
        f["pais"] = pais
    cl = re.search(r"\b(livre|\d{1,2}\s*anos)\b", resto, re.I)
    extras = [p for p in partes[1:] if re.search(r"sess[aã]o|debate|conversa|presen[cç]a|legenda|libras|audiodescri", p, re.I)]
    return f, (cl.group(1).capitalize() if cl else ""), extras[:3]


def grade_ccbb(texto, link, anos, sala, preco):
    """Sessões no texto de uma página de mostra do CCBB (ou do PDF dela)."""
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    if any(re.fullmatch(r"programa[cç][aã]o", l, re.I) for l in linhas):   # a grade vem depois do título PROGRAMAÇÃO
        linhas = linhas[next(i for i, l in enumerate(linhas) if re.fullmatch(r"programa[cç][aã]o", l, re.I)) + 1:]
    saida, recusadas, outras, data = [], [], 0, None
    for l in linhas:
        md, mx = DIA_CCBB.match(l), DIA_CCBB_EXTENSO.match(l)
        if md:
            nome = md.group(1) or md.group(5)
            ano_txt = md.group(4)
            sug = [int(ano_txt) + (2000 if len(ano_txt) == 2 else 0)] if ano_txt else anos
            data = data_da_sessao(int(md.group(2)), int(md.group(3)), NOME_DIA[sem_acento(nome)] if nome else None, sug)
            if data is None:
                recusadas.append(f"{l}: o dia da semana não bate com a data")
            continue
        if mx:
            nome = mx.group(1)
            data = data_da_sessao(int(mx.group(2)), MESES.index(mx.group(3).lower()) + 1,
                                  NOME_DIA[sem_acento(nome)] if nome else None, anos)
            if data is None:
                recusadas.append(f"{l}: o dia da semana não bate com a data")
            continue
        ms = SESSAO_CCBB.match(l)
        if not ms or data is None:
            continue
        hora = hora_iso(ms.group(1), ms.group(2))
        lido = ler_filme_ccbb(ms.group(3))
        if not hora:
            continue
        if not lido:
            outras += 1          # curso, debate, oficina: não é sessão de filme
            continue
        f, cl, extras = lido
        gratis = re.search(r"gratuit|franca", preco or "", re.I)
        saida.append({"casa": "ccbb", "lugar": "ccbb", "data": data.isoformat(), "hora": hora, "serie": "",
                      "filmes": [f], "classificacao": cl, "extras": extras,
                      "preco_texto": "Entrada gratuita" if gratis else (preco or ""), "sala": sala,
                      "link": link, "mostra_link": link, "trecho": f"{data.strftime('%d/%m')} — {l}"[:900]})
    return saida, recusadas, outras


def pdf_em_texto(url):
    """Texto de um PDF de programação (só se o pdftotext estiver instalado; sem ele, desiste)."""
    if not shutil.which("pdftotext") or not permitido(url):
        return None
    st, _, tipo, _ = baixar(url, 1)       # só confere que existe
    if st != 200:
        return None
    import urllib.request
    from coletar import AGENTE
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=40) as r:
            dados = r.read(15_000_000)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "prog.pdf")
            open(p, "wb").write(dados)
            subprocess.run(["pdftotext", "-layout", p, p + ".txt"], check=True, timeout=60)
            return open(p + ".txt", encoding="utf-8", errors="replace").read()
    except Exception:
        return None


def mostras_de_cinema(h):
    """(título, link) das atrações da listagem do CCBB marcadas como Cinema: em cada cartão, a etiqueta de
    categoria é um elemento cujo texto é só "Cinema" (uma exposição com "Cinema" no título não conta)."""
    achadas, inicio = [], 0
    for m in re.finditer(r'href=["\'](https?://(?:www\.)?ccbb\.com\.br/rio-de-janeiro/programacao/([^"\'/?#]+)/?)["\']', h, re.I):
        cartao = h[inicio:m.start()]
        inicio = m.end()
        etiqueta = list(re.finditer(r">\s*Cinema\s*<", cartao))
        if not etiqueta:
            continue
        depois = cartao[etiqueta[-1].end():]
        t = re.search(r"<h[1-6][^>]*>(.*?)</h[1-6]>", depois, re.S | re.I)
        titulo = limpar(t.group(1)) if t else m.group(2).replace("-", " ")
        link = m.group(1) if m.group(1).endswith("/") else m.group(1) + "/"
        if link not in [x[1] for x in achadas]:
            achadas.append((titulo, link))
    return achadas


def ccbb(relatorio, avisos_fonte):
    if not permitido(CCBB_LISTA):
        relatorio.append("- CCBB: o site proíbe a leitura automática da programação (robots.txt).")
        return [], []
    st, final, _, h = baixar(CCBB_LISTA, 3_000_000)
    if st != 200:
        relatorio.append(f"- CCBB: a programação não abriu (código {st}).")
        return [], []
    mostras = mostras_de_cinema(h)
    relatorio.append(f"- {final}: {len(mostras)} atrações de cinema na listagem.")
    sessoes, cobertas = [], []
    for titulo, link in mostras:
        time.sleep(PAUSA)
        if not permitido(link):
            avisos_fonte.append(f"{titulo}: página proibida para leitura automática (robots.txt)")
            continue
        st, final, _, hp = baixar(link, 3_000_000)
        if st != 200:
            avisos_fonte.append(f"{titulo}: a página não abriu (código {st})")
            continue
        t = texto_limpo(hp)
        per = re.search(r"\b\d{1,2}/\d{1,2}/(\d{2,4})\s+a\s+\d{1,2}/\d{1,2}/(\d{2,4})\b", t)
        anos = sorted({int(a) + (2000 if len(a) == 2 else 0) for a in per.groups()}) if per else []
        sala = next((l.strip() for l in t.split("\n") if re.fullmatch(r"(cinema|sala de cinema|sala)\s+[ivx\d]+", l.strip(), re.I)), "")
        preco = next((l.strip() for l in t.split("\n") if re.match(r"(entrada|ingressos?)\b.{0,140}$", l.strip(), re.I)
                      and re.search(r"gratuit|franca|R\$", l, re.I)), "")
        ss, recusadas, outras = grade_ccbb(t, final, anos, sala, preco)
        origem = "texto da página"
        if not ss:      # a grade pode estar num PDF ligado pela página
            pdfs = [urljoin(final, html.unescape(x)) for x in re.findall(r'href=["\']([^"\']+\.pdf)["\']', hp, re.I)]
            pdfs = [p for p in pdfs if re.search(r"program|grade|sess|cronograma", p, re.I)]
            for p in pdfs[:2]:
                time.sleep(PAUSA)
                tp = pdf_em_texto(p)
                if tp:
                    ss, recusadas, outras = grade_ccbb(tp, final, anos, sala, preco)
                    if ss:
                        origem = "PDF de programação"
                        break
            if not ss:
                motivo = ("a grade está num PDF que não consegui ler" if pdfs else
                          "a página não traz a grade de sessões em texto (pode estar em imagem ou só no site de ingressos)")
                avisos_fonte.append(f"{titulo}: {motivo}; segue como ficha \"em cartaz\"")
                relatorio.append(f"  - {titulo}: nenhuma sessão lida — {motivo}.")
                continue
        for s in ss:
            s["serie"] = titulo
        sessoes += ss
        cobertas.append({"titulo": titulo, "link": final})
        relatorio.append(f"  - {titulo}: {len(ss)} sessões ({origem})" + (f"; {outras} atividades que não são filme (cursos, debates) ficaram de fora" if outras else "")
                         + (f"; {len(recusadas)} recusadas" if recusadas else "") + ".")
        relatorio += [f"    - recusada: {r}" for r in recusadas]
    return sessoes, cobertas


# ------------------------------------------------------------------ principal
def main(pasta):
    os.makedirs(pasta, exist_ok=True)
    rel_mam, rel_ccbb, avisos = [], [], []
    try:
        mam = cinemateca(rel_mam)
    except Exception as erro:
        mam = []
        rel_mam.append(f"- erro inesperado: {type(erro).__name__}: {erro}")
    try:
        cc, cobertas = ccbb(rel_ccbb, avisos)
    except Exception as erro:
        cc, cobertas = [], []
        rel_ccbb.append(f"- erro inesperado: {type(erro).__name__}: {erro}")
    # a Cinemateca do MAM no CCBB aparece no site do MAM e no do CCBB: vale a do MAM (traz título original e país)
    ja = {(s["data"], s["hora"]) for s in mam if s["lugar"] == "ccbb"}
    repetidas = [s for s in cc if (s["data"], s["hora"]) in ja]
    for s in mam:
        if s["lugar"] == "ccbb":
            par = next((c for c in cc if (c["data"], c["hora"]) == (s["data"], s["hora"])), None)
            if par:
                s["mostra_link"] = par["mostra_link"]
                s["sala"] = s["sala"] or par["sala"]
    cc = [s for s in cc if (s["data"], s["hora"]) not in ja]
    if repetidas:
        rel_ccbb.append(f"- {len(repetidas)} sessões do CCBB já vinham da página da Cinemateca do MAM e não foram repetidas.")
    sessoes = sorted(mam + cc, key=lambda s: (s["data"], s["hora"], s["lugar"]))
    agora = dt.datetime.now(BRT)
    json.dump({"feito_em": agora.isoformat(timespec="minutes"), "sessoes": sessoes, "mostras_cobertas": cobertas,
               "avisos_ccbb": avisos}, open(os.path.join(pasta, "cinematecas.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    n_mam = len([s for s in mam if s["lugar"] == "mam"])
    linhas = ["# Grade da Cinemateca do MAM e das mostras de cinema do CCBB", "",
              f"Lida em {agora.strftime('%d/%m/%Y %H:%M')} (horário de Brasília) por `ferramentas/coleta/cinematecas.py`, sem IA.",
              "Cada sessão vira ficha automática (uma por filme, com todas as sessões dele), marcada como \"grade da casa\".", "",
              f"- Cinemateca do MAM, Auditório Cosme Alves Netto: **{n_mam}** sessões",
              f"- Cinemateca do MAM no CCBB: **{len(mam) - n_mam}** sessões",
              f"- Outras mostras de cinema do CCBB: **{len(cc)}** sessões", "",
              "## Cinemateca do MAM (fonte F097)", ""] + rel_mam + ["", "## CCBB Rio (fonte F019)", ""] + rel_ccbb
    if avisos:
        linhas += ["", "## Mostras do CCBB sem grade legível (ficam como ficha \"em cartaz\")", ""] + [f"- {a}" for a in avisos]
    os.makedirs(os.path.join(RAIZ, "dados", "coleta"), exist_ok=True)
    open(os.path.join(RAIZ, "dados", "coleta", "cinematecas.md"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")
    print(f"Cinemateca do MAM: {len(mam)} sessões · CCBB (outras mostras): {len(cc)} sessões")
    if n_mam == 0:
        print("ALARME: a grade da Cinemateca do MAM veio vazia (ver dados/coleta/cinematecas.md)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "coleta-bruta")
