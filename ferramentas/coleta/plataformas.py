#!/usr/bin/env python3
"""Extração das plataformas de ingresso — Ingresso.com (cinema), Sympla, Fever e Uhuu (eventos);
Ingresso.com também para teatro e shows (desde 28/11/2026).

Faz parte da ronda diária. Segue o protocolo do Todos os Rios para plataformas (plano diretor, seção 5):
só fatos sobre eventos (título, datas, horários, local, preço, classificação, link), nunca dados de
pessoas (o e-mail do organizador que a Sympla expõe é descartado), sem login, sem romper barreiras
técnicas, com pausa entre visitas, identificado como TodosOsRiosBot. Nas plataformas não seguimos as regras
para robôs que elas publicam (decisão editorial de 19/11/2026).

Saídas (na pasta de texto bruto da ronda, fora da linha principal):
  plataformas.json        dados estruturados das duas plataformas
  (a lista da Sympla para a redação é feita depois, por triagem_sympla.py)
  FPLAT_fever.txt         candidatos da Fever, triados pelas mesmas regras, lidos pela peneira e pela redação
  FPLAT_uhuu.txt          candidatos da Uhuu (desde 24/11/2026), idem
  FPLAT_ingresso.txt      candidatos de teatro e shows da Ingresso.com (desde 28/11/2026), idem
E na linha principal, só números: dados/coleta/plataformas.md
Uso: python3 plataformas.py <pasta de saída>
"""
import datetime as dt, json, os, re, ssl, sys, time, urllib.request, urllib.error
from html import unescape

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGENTE = "Mozilla/5.0 (compatible; TodosOsRiosBot/0.3; agenda cultural aberta do Rio de Janeiro; +https://todososrios.com.br/; abreterio@gmail.com)"
PAUSA = 2

# Todos os cinemas da cidade na Ingresso.com entram (decisão editorial de 19/11/2026: cinema de shopping
# também é cinema). A região sai do bairro; bairro desconhecido fica sem região e aparece no relatório.
REGIAO_BAIRRO = {
    "Centro": "Centro", "Santa Teresa": "Centro", "Lapa": "Centro",
    "Botafogo": "Zona Sul", "Gávea": "Zona Sul", "Laranjeiras": "Zona Sul", "Leblon": "Zona Sul",
    "São Conrado": "Zona Sul", "Catete": "Zona Sul", "Flamengo": "Zona Sul", "Copacabana": "Zona Sul",
    "Ipanema": "Zona Sul", "Humaitá": "Zona Sul", "Urca": "Zona Sul", "Glória": "Zona Sul",
    "Barra da Tijuca": "Zona Sudoeste", "Recreio": "Zona Sudoeste", "Recreio dos Bandeirantes": "Zona Sudoeste",
    "Jacarepaguá": "Zona Sudoeste", "Taquara": "Zona Sudoeste", "Tanque": "Zona Sudoeste", "Freguesia": "Zona Sudoeste",
    "Guadalupe": "Zona Norte", "Méier": "Zona Norte", "Vila Kosmos": "Zona Norte", "Ilha do Governador": "Zona Norte",
    "Irajá": "Zona Norte", "Madureira": "Zona Norte", "Del Castilho": "Zona Norte", "Vila Isabel": "Zona Norte",
    "Tijuca": "Zona Norte", "Cachambi": "Zona Norte", "Penha": "Zona Norte", "Maracanã": "Zona Norte",
    "Bangu": "Zona Oeste", "Campo Grande": "Zona Oeste", "Campo Dos Afonsos": "Zona Oeste",
    "Campo dos Afonsos": "Zona Oeste", "Realengo": "Zona Oeste", "Santa Cruz": "Zona Oeste",
}
FORA = ("MEG - MULTIPLATFORM",)  # não é cinema
SITES = {"34": "https://www.grupoestacao.com.br/", "506": "https://www.grupoestacao.com.br/",
         "33": "https://www.grupoestacao.com.br/", "1463": "https://www.cinesantateresa.com.br/"}
CIDADE_INGRESSO = "2"  # Rio de Janeiro
SYMPLA_PAGINAS = 100
SYMPLA_PAGINAS_INFANTIL = 15


def baixar(url, limite=5_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "pt-BR,pt;q=0.9",
                                               "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=60, context=ssl.create_default_context()) as r:
            return r.status, r.read(limite).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return 0, type(e).__name__


def jbaixar(url):
    st, t = baixar(url)
    time.sleep(PAUSA)
    try:
        return st, json.loads(t) if st == 200 else None
    except ValueError:
        return st, None


# ------------------------------------------------------------------ Ingresso.com
def ingresso():
    base = "https://api-content.ingresso.com/v0"
    st, cartaz = jbaixar(f"{base}/events/city/{CIDADE_INGRESSO}?partnership=home")
    fichas_filme = {str(f["id"]): f for f in (cartaz or [])}
    filmes, sessoes, falhas = {}, [], []
    st, lista = jbaixar(f"{base}/theaters/city/{CIDADE_INGRESSO}?partnership=home")
    CINEMAS = {}
    for t in lista or []:
        if not t.get("enabled", True) or any(t.get("name", "").startswith(x) for x in FORA):
            continue
        bairro = (t.get("neighborhood") or "").strip()
        end = " ".join(x for x in [(t.get("address") or "").strip().title() if (t.get("address") or "").isupper() else (t.get("address") or "").strip(),
                                    str(t.get("number") or "").strip()] if x)
        CINEMAS[str(t["id"])] = (t["name"].strip(), end, bairro, REGIAO_BAIRRO.get(bairro, ""), SITES.get(str(t["id"]), ""))
    if not CINEMAS:
        falhas.append(f"lista de cinemas (código {st})")
    for cid, (nome, end, bairro, reg, site) in CINEMAS.items():
        st, dias = jbaixar(f"{base}/sessions/city/{CIDADE_INGRESSO}/theater/{cid}?partnership=home")
        if st != 200 or not isinstance(dias, list):
            falhas.append(f"{nome} (código {st})")
            continue
        for dia in dias:
            for m in dia.get("movies", []):
                fid = str(m.get("id"))
                if fid not in filmes:
                    extra = fichas_filme.get(fid, {})
                    filmes[fid] = {
                        "id": fid, "titulo": (m.get("title") or "").strip(),
                        "titulo_original": (m.get("originalTitle") or "").strip(),
                        "direcao": (extra.get("directors") or extra.get("director") or "").strip(),
                        "pais": (extra.get("countryOrigin") or "").strip(),
                        "ano": m.get("releaseYear") or extra.get("releaseYear"),
                        "duracao_min": m.get("duration"), "classificacao": m.get("contentRating") or "",
                        "generos": m.get("genres") or [],
                        "link": f"https://www.ingresso.com/filme/{m.get('urlKey')}?city=rio-de-janeiro" if m.get("urlKey") else "",
                    }
                for sala in m.get("rooms", []):
                    for s in sala.get("sessions", []):
                        data = (s.get("date") or {}).get("localDate", "")[:10]
                        sessoes.append({
                            "cinema_id": cid, "filme_id": fid, "data": data, "hora": s.get("time", ""),
                            "sessao_id": str(s.get("id") or ""),
                            "sala": s.get("room") or sala.get("name", ""), "preco": s.get("price"),
                            "tipos": [t for t in s.get("type", []) if t],
                        })
    # direção e país dos filmes fora da lista "em cartaz" (repertório): uma consulta por filme
    for fid, f in filmes.items():
        if f["direcao"] or fid in fichas_filme:
            continue
        st, d = jbaixar(f"{base}/events/{fid}?partnership=home")
        if isinstance(d, dict):
            f["direcao"] = (d.get("directors") or d.get("director") or "").strip()
            f["pais"] = (d.get("countryOrigin") or "").strip()
            f["ano"] = f["ano"] or d.get("releaseYear")
    cinemas = {cid: dict(zip(("nome", "endereco", "bairro", "regiao", "site"), v)) for cid, v in CINEMAS.items()}
    falhas += [f"bairro sem região: {v[0]} ({v[2]})" for v in CINEMAS.values() if not v[3]]
    return {"cinemas": cinemas, "filmes": filmes, "sessoes": sessoes, "falhas": falhas}


# ------------------------------------------------------------------ Sympla
def decodificar_next(html):
    partes = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S)
    out = []
    for p in partes:
        try:
            out.append(json.loads('"' + p + '"'))
        except ValueError:
            pass
    return "".join(out)


def eventos_sympla(texto):
    dec = json.JSONDecoder()
    for m in re.finditer(r'\{"end_date"', texto):
        try:
            obj, _ = dec.raw_decode(texto, m.start())
        except ValueError:
            continue
        if isinstance(obj, dict) and "id" in obj and "name" in obj:
            yield obj


SYMPLA_LISTA = "https://www.sympla.com.br/eventos?city=rio-de-janeiro-rj"   # endereço novo desde 9/12/2026
SYMPLA_INFANTIL = "https://www.sympla.com.br/eventos/rio-de-janeiro-rj/infantil"  # a Sympla redireciona para o filtro novo
SYMPLA_CACHE = "sympla-cache.json"   # detalhes das páginas de evento já lidas (ramo coleta-bruta, fora da linha principal)
SYMPLA_DETALHES_DIA = 400            # páginas de evento novas lidas por ronda (o resto fica para o dia seguinte)
MESES = {m: i for i, m in enumerate("jan fev mar abr mai jun jul ago set out nov dez".split(), 1)}


def sympla(pasta=None):
    """Desde 9/12/2026 a Sympla serve a lista do Rio como páginas HTML de 24 cartões, sem os dados embutidos de antes.
    O cartão dá título, data (às vezes com hora), preço "a partir de" e link, mas não o local: o robô abre a página
    pública de cada evento novo, uma vez só, e guarda local, endereço, bairro e organizador num cache."""
    eventos, falhas = {}, []
    pagina = _sympla_lista(SYMPLA_LISTA, SYMPLA_PAGINAS, eventos, falhas)
    infantis = {}
    _sympla_lista(SYMPLA_INFANTIL, SYMPLA_PAGINAS_INFANTIL, infantis, falhas)
    if _ULTIMO_FINAL.get(SYMPLA_INFANTIL, "").find("infantil") < 0:
        # 16/12/2026: o endereço antigo da categoria caiu na lista geral e marcou shows de bar como infantis
        falhas.append("a categoria infantil da Sympla não foi encontrada no site novo; etiqueta INFANTIL desligada")
        infantis = {}
    for i, e in infantis.items():
        eventos.setdefault(i, e)["infantil"] = True
    lidas, adiadas = _sympla_detalhes(eventos, pasta, falhas)
    return {"eventos": list(eventos.values()), "paginas_lidas": pagina, "infantis": len(infantis), "falhas": falhas,
            "detalhes_lidos": lidas, "detalhes_adiados": adiadas}


def _data_cartao(txt, hoje=None):
    """'Dom, 24 jan 2027 · 13h' / '12 a 17 abr 2027' / '18 nov a 26 dez' / '31 dez 2026 a 1 jan 2027' -> (início, fim) ISO."""
    hoje = hoje or dt.date.today()
    t = txt.lower().replace("\xa0", " ")
    hora = re.search(r"(\d{1,2})h(\d{2})?", t)
    hh = f"{int(hora.group(1)):02d}:{hora.group(2) or '00'}" if hora else "00:00"
    t = re.sub(r"·.*$", "", t)
    t = re.sub(r"^[a-zç]{3},\s*", "", t.strip())
    lados = [x.strip() for x in t.split(" a ")] if " a " in t else [t.strip()]
    datas = []
    for lado in lados:
        m = re.match(r"(\d{1,2})(?:\s+([a-zç]{3}))?(?:\s+(\d{4}))?$", lado)
        if not m:
            return "", ""
        datas.append([int(m.group(1)), MESES.get(m.group(2) or "", 0), int(m.group(3)) if m.group(3) else 0])
    if len(datas) == 2 and not datas[0][1]:
        datas[0][1] = datas[1][1]
    if len(datas) == 2 and not datas[0][2] and datas[1][2]:
        datas[0][2] = datas[1][2] - (1 if datas[0][1] > datas[1][1] else 0)
    if any(not m for _, m, _ in datas):
        return "", ""
    # ano ausente: o último dia é o próximo a partir de hoje; o primeiro vem antes dele
    d2, m2, a2 = datas[-1]
    if not a2:
        a2 = hoje.year if (m2, d2) >= (hoje.month, hoje.day) else hoje.year + 1
        try:
            if a2 > hoje.year and (hoje - dt.date(hoje.year, m2, d2)).days <= 10:   # passou há poucos dias
                a2 = hoje.year
        except ValueError:
            pass
        datas[-1][2] = a2
    if len(datas) == 2 and not datas[0][2]:
        datas[0][2] = a2 - (1 if (datas[0][1], datas[0][0]) > (m2, d2) else 0)
    saida = []
    for d, m, a in datas:
        try:
            saida.append(dt.date(a, m, d).isoformat())
        except ValueError:
            return "", ""
    ini = f"{saida[0]}T{hh}:00-03:00"
    fim = f"{saida[-1]}T{hh if len(saida) == 1 else '23:59'}:00-03:00"
    return ini, fim


_ULTIMO_FINAL = {}


def _sympla_lista(base, maximo, eventos, falhas):
    sem_novos, pagina, final = 0, 0, base
    for pagina in range(1, maximo + 1):
        url = final + (("&" if "?" in final else "?") + f"page={pagina}" if pagina > 1 else "")
        st, html_ = baixar(url)
        time.sleep(PAUSA)
        if st != 200:
            falhas.append(f"{base}: página {pagina} (código {st})"); break
        if pagina == 1:  # o endereço antigo redireciona para o filtro novo: seguir o endereço final na paginação
            m = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', html_)
            if m and "city=" in m.group(1):
                final = m.group(1).replace("&amp;", "&")
            _ULTIMO_FINAL[base] = final
        antes = len(eventos)
        cartoes = 0
        for m in re.finditer(r'<article[^>]*data-id="([^"]+)"(.*?)</article>', html_, re.S):
            cartoes += 1
            corpo = m.group(2)
            lk = re.search(r'href="([^"]+)"', corpo)
            textos = [unescape(x).strip() for x in re.findall(r">([^<>]+)<", corpo) if x.strip()]
            if not lk or len(textos) < 2:
                continue
            link = unescape(lk.group(1)).split("?")[0]
            ident = m.group(1)
            ini, fim = _data_cartao(textos[1])
            precos = [x for x in textos if x.startswith("R$")]
            eventos.setdefault(ident, {   # só fatos; e-mail e imagem do organizador descartados
                "id": ident, "titulo": textos[0], "inicio": ini, "fim": fim, "data_texto": textos[1],
                "cidade": textos[2] if len(textos) > 2 else "", "local": "", "endereco": "", "bairro": "",
                "organizador": "", "link": link, "a_partir_de": precos[-1] if precos else "",
            })
        if pagina == 1 and not cartoes:
            falhas.append(f"{base}: a página 1 não trouxe nenhum cartão de evento (o formato da Sympla mudou?)")
        sem_novos = sem_novos + 1 if len(eventos) == antes else 0
        if sem_novos >= 3 or not cartoes:
            break
    return pagina


def _cache_sympla(pasta):
    if pasta and os.path.exists(os.path.join(pasta, SYMPLA_CACHE)):
        return json.load(open(os.path.join(pasta, SYMPLA_CACHE), encoding="utf-8"))
    import subprocess
    try:
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "coleta-bruta"], check=True, timeout=120, capture_output=True)
        out = subprocess.run(["git", "show", f"FETCH_HEAD:{SYMPLA_CACHE}"], check=True, capture_output=True, timeout=120).stdout
        return json.loads(out.decode("utf-8"))
    except Exception:
        return {}


def detalhe_sympla(h):
    """Local, endereço, bairro, organizador e datas da página pública de um evento da Sympla."""
    d = {}
    for o in eventos_sympla(decodificar_next(h)):   # quando a página ainda traz os dados embutidos
        loc, org = o.get("location") or {}, o.get("organizer") or {}
        d = {"local": (loc.get("name") or "").strip(), "endereco": (loc.get("address") or "").strip(),
             "bairro": (loc.get("neighborhood") or "").strip(), "cidade": (loc.get("city") or "").strip(),
             "organizador": (org.get("name") or "").strip(), "inicio": o.get("start_date", ""), "fim": o.get("end_date", "")}
        break
    txt = re.sub(r"<(script|style|svg|noscript)\b.*?</\1>", " ", h or "", flags=re.S | re.I)
    txt = re.sub(r"<(br|/p|/div|/h\d|/li|/span|/a)[^>]*>", "\n", txt, flags=re.I)
    txt = unescape(re.sub(r"<[^>]+>", " ", txt))
    txt = "\n".join(l.strip() for l in txt.split("\n") if l.strip())
    if not d.get("local"):
        m = re.search(r"Evento presencial em ([^\n]+?),\s*([^,\n]+?)\s*-\s*([A-Z]{2})\b", txt)
        if m:
            d["local"], d["cidade"] = m.group(1).strip(), m.group(2).strip()
    if not d.get("organizador"):
        m = re.search(r"Sobre o produtor\s*\n+\s*(?:organizer\s*\n+\s*)?([^\n]{2,80})", txt)
        if m:
            d["organizador"] = m.group(1).strip()
    if not d.get("endereco"):  # bloco "Local": nome, endereço, cidade
        m = re.search(r"\nLocal\s*\n+([^\n]+)\n+([^\n]+)\n+Rio de Janeiro, RJ", txt)
        if m:
            d.setdefault("local", m.group(1).strip())
            d["endereco"] = m.group(2).strip()
    if not d.get("inicio"):
        m = re.search(r"De (\d{1,2}) de ([a-zç]+) de (\d{4}), às (\d{1,2})h(\d{2});\s*até (\d{1,2}) de ([a-zç]+) de (\d{4}), às (\d{1,2})h(\d{2})", txt)
        MES = {n: i for i, n in enumerate(["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                                           "setembro", "outubro", "novembro", "dezembro"], 1)}
        if m and m.group(2) in MES and m.group(7) in MES:
            d["inicio"] = f"{m.group(3)}-{MES[m.group(2)]:02d}-{int(m.group(1)):02d}T{int(m.group(4)):02d}:{m.group(5)}:00-03:00"
            d["fim"] = f"{m.group(8)}-{MES[m.group(7)]:02d}-{int(m.group(6)):02d}T{int(m.group(9)):02d}:{m.group(10)}:00-03:00"
    if "@" in d.get("organizador", ""):   # nunca guardar e-mail
        d["organizador"] = ""
    return {k: v for k, v in d.items() if v}


def _sympla_detalhes(eventos, pasta, falhas):
    cache, novo, lidas, adiadas = _cache_sympla(pasta), {}, 0, 0
    cultural = re.compile(r"samba|pagode|roda|choro|show|jazz|forr[oó]|baile|teatro|espet[aá]culo|musical|concerto|"
                          r"orquestra|sarau|festival|tributo|homenagem|exposi|infantil|circo|dan[cç]a|mpb|blues|rock|gafieira", re.I)
    ordem = sorted(eventos, key=lambda i: (not cultural.search(eventos[i]["titulo"]), eventos[i]["inicio"] or "9"))
    for ident in ordem:   # páginas novas: primeiro as de cara cultural e as mais próximas
        e = eventos[ident]
        if ident in cache:
            novo[ident] = cache[ident]
        elif not ident.startswith("d-"):   # Bileto: página montada no navegador; fica só com o cartão
            continue
        elif lidas < SYMPLA_DETALHES_DIA:
            st, h = baixar(e["link"], 2_000_000)
            time.sleep(1)
            lidas += 1
            if st == 200:
                novo[ident] = detalhe_sympla(h)
        else:
            adiadas += 1
        det = novo.get(ident) or {}
        for k in ("local", "endereco", "bairro", "organizador"):
            if det.get(k):
                e[k] = det[k]
        if det.get("inicio") and (not e["inicio"] or e["inicio"][11:16] == "00:00"):
            e["inicio"], e["fim"] = det["inicio"], det.get("fim", e["fim"])
        if det.get("cidade"):
            e["cidade"] = det["cidade"]
    if adiadas:
        falhas.append(f"{adiadas} páginas de evento ficaram para a próxima ronda (limite de {SYMPLA_DETALHES_DIA} por dia)")
    if pasta:
        json.dump(novo, open(os.path.join(pasta, SYMPLA_CACHE), "w", encoding="utf-8"), ensure_ascii=False)
    # fora do município: a cidade vem do cartão ("Niterói · RJ") ou da página
    for ident in [i for i, e in eventos.items() if e.get("cidade") and not e["cidade"].lower().startswith("rio de janeiro")]:
        del eventos[ident]
    return lidas, adiadas


# ------------------------------------------------------------------ Fever (desde 22/11/2026)
# A página da cidade traz embutida a vitrine de eventos do Rio; a página de cada evento traz os dados
# estruturados (schema.org: nome, início, fim, lugar, preço) e o endereço. Só fatos sobre eventos.
FEVER_CIDADE = "https://feverup.com/pt/rio-de-janeiro"


def estado_fever(html):
    m = re.search(r'<script id="serverapp-state" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        return {}
    raw = m.group(1).replace("&q;", '"').replace("&s;", "'").replace("&l;", "<").replace("&g;", ">").replace("&a;", "&")
    try:
        return json.loads(raw)
    except ValueError:
        return {}


def fever():
    planos, falhas = {}, []
    st, html = baixar(FEVER_CIDADE)
    time.sleep(PAUSA)
    if st != 200:
        return {"eventos": [], "falhas": [f"página da cidade (código {st})"]}

    def anda(o):
        if isinstance(o, dict):
            if "plan_id" in o and "name" in o and isinstance(o.get("location"), (dict, type(None))):
                planos.setdefault(o["plan_id"], o)
            for v in o.values():
                anda(v)
        elif isinstance(o, list):
            for v in o:
                anda(v)
    anda(estado_fever(html))
    eventos = []
    for pid, p in planos.items():
        loc = p.get("location") or {}
        if (loc.get("city_name") or "Rio de Janeiro") != "Rio de Janeiro":
            continue
        # a vitrine marca como UTC horários que são do Rio: troca o fuso para não atrasar 3 horas
        local = lambda x: (x or "").replace("+00:00", "-03:00")
        ev = {"id": str(pid), "titulo": (p.get("name") or "").strip(), "local": (loc.get("name") or "").strip(),
              "inicio": local(p.get("first_active_session_date")), "fim": local(p.get("last_active_session_date")),
              "preco_a_partir": (p.get("price_info") or {}).get("amount"), "endereco": "", "datas": [],
              "texto": "", "link": f"https://feverup.com/m/{pid}"}
        # só abre a página do evento se ele acontece nos próximos 62 dias (o site mostra até dois meses)
        try:
            ini = dt.datetime.fromisoformat(ev["inicio"].replace("Z", "+00:00")).date()
        except ValueError:
            ini = None
        if ini and dt.date.today() <= ini + dt.timedelta(days=200) and ini <= dt.date.today() + dt.timedelta(days=62):
            st, pg = baixar(ev["link"])
            time.sleep(PAUSA)
            if st == 200:
                for bloco in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', pg, re.S):
                    try:
                        j = json.loads(bloco)
                    except ValueError:
                        continue
                    if isinstance(j, dict) and j.get("@type") == "Event":
                        ev["inicio"] = j.get("startDate") or ev["inicio"]
                        ev["fim"] = j.get("endDate") or ev["fim"]
                        ev["local"] = ((j.get("location") or {}).get("name") or ev["local"]).strip()
                        ev["texto"] = re.sub(r"\s+", " ", j.get("description") or "")[:900]
                        break
                est = estado_fever(pg)
                for k, v in est.items():
                    if k.startswith(("PlanService.getPlanDetail", "immersive-plan-detail", "immersive-plan-venue", "PLAN_PLACE_PREVIEW")):
                        txt = json.dumps(v, ensure_ascii=False)
                        a = re.search(r'"address": "([^"]+)"', txt)
                        if a:
                            ev["endereco"] = a.group(1); break
                for k, v in est.items():
                    if k.startswith("LEVEL_TICKET_SELECTOR_SESSIONS") and isinstance(v, dict):
                        for it in ((v.get("level") or {}).get("items") or []):
                            dia = (it.get("value") or {}).get("from", "")[:10]
                            horas = [h.get("default_label") for h in ((it.get("level") or {}).get("items") or []) if h.get("default_label")]
                            if dia:
                                ev["datas"].append(dia + (" " + ", ".join(horas) if horas else ""))
            else:
                falhas.append(f"{ev['titulo']} (código {st})")
        eventos.append(ev)
    return {"eventos": eventos, "falhas": falhas}


def triagem_fever(fv, pasta):
    """Mesmas regras da triagem da Sympla, mais o que é próprio da Fever (vales-presente, passeios turísticos)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import triagem_sympla as T
    proprios = [("vale-presente", r"cartao-presente|gift card|vale-presente"),
                ("local secreto ou sem data", r"localizacao secreta"),
                ("turismo ou passeio", r"\b(sem filas|skip the line|visita guiada|passeio|scooter|caminhada|escalada|trem do corcovado|bondinho|cristo redentor|maracana|bastidores do carnaval|aulas? de|comidas)\b")]
    cand, fora = [], []
    for e in fv["eventos"]:
        alvo = T.n(" ".join([e["titulo"], e["local"]]))
        motivo = next((m for m, r in proprios + T.FORA if re.search(r, alvo)), None)
        if not motivo:
            try:
                dias = (dt.date.fromisoformat(e["fim"][:10]) - dt.date.fromisoformat(e["inicio"][:10])).days
            except ValueError:
                dias = 0
            if dias > 45 and not e["datas"]:
                motivo = "período longo, sem data precisa"
        if motivo:
            fora.append((motivo, e)); continue
        prio = 2 if re.search(T.PUBLICO, alvo) or re.search(r"theatro municipal|sala mario tavares|sala cecilia", alvo) else 1 if re.search(T.CULTURA, alvo) else 0
        cand.append((prio, e))
    cand.sort(key=lambda x: (-x[0], x[1]["inicio"]))
    rotulo = {2: "PRIORIDADE: equipamento público ou espaço cultural", 1: "cultural", 0: "verificar"}
    with open(os.path.join(pasta, "FPLAT_fever.txt"), "w", encoding="utf-8") as f:
        f.write("FPLAT_fever | Fever (extração e triagem automática do Todos os Rios) | " + FEVER_CIDADE + "\n")
        for nivel in (2, 1, 0):
            f.write(f"## {rotulo[nivel]}\n")
            for pr, e in cand:
                if pr != nivel:
                    continue
                di, hi = hora_rio(e["inicio"]); df, hf = hora_rio(e["fim"])
                preco = f"a partir de R$ {e['preco_a_partir']:g}" if isinstance(e["preco_a_partir"], (int, float)) else ""
                f.write(f"{di} {hi} até {df} {hf} | {e['titulo']} | {e['local']}, {e['endereco']} | {preco} | "
                        f"datas: {'; '.join(e['datas']) or '—'} | {e['link']} | texto da página: {e['texto']}\n")
    with open(os.path.join(pasta, "fever-descartados.txt"), "w", encoding="utf-8") as f:
        for m, e in sorted(fora, key=lambda x: x[0]):
            f.write(f"{m} | {e['inicio'][:10]} | {e['titulo']} | {e['local']}\n")
    return len(cand), len(fora)


UHUU_LISTA = "https://uhuu.com/pertodemim"
UHUU_PAGINAS = 40  # a listagem nacional tinha 16 páginas de 12 eventos em 24/11/2026


def texto_html(h):
    import html as H
    t = re.sub(r"<(br|/p|hr|/li)[^>]*>", " ", h or "", flags=re.I)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def uhuu():
    """Uhuu (desde 24/11/2026): a listagem pública traz, embutidos na página, os eventos do país inteiro com
    primeira e última apresentação, hora, preços, classificação e o texto do evento. Ficam só os do Rio."""
    eventos, falhas, lidas = [], [], 0
    for pg in range(1, UHUU_PAGINAS + 1):
        st, html = baixar(f"{UHUU_LISTA}?page={pg}")
        time.sleep(PAUSA)
        if st != 200:
            falhas.append(f"página {pg} (código {st})"); break
        i = html.find("const eventosData = ")
        if i < 0:
            falhas.append(f"página {pg}: dados não encontrados"); break
        try:
            d, _ = json.JSONDecoder().raw_decode(html[i + len("const eventosData = "):])
        except ValueError:
            falhas.append(f"página {pg}: dados ilegíveis"); break
        lidas += 1
        itens = d.get("data") or {}
        for e in (itens.values() if isinstance(itens, dict) else itens):
            if (e.get("local_uf") or "") != "RJ" or (e.get("local_cidade") or "") != "Rio de Janeiro":
                continue
            eventos.append({
                "id": str(e.get("evento_id") or e.get("id")), "titulo": (e.get("evento_nome") or "").strip(),
                "local": (e.get("local_nome") or "").strip(), "categoria": e.get("categoria_nome") or "",
                "inicio": (e.get("dt_primeira_apresentacao") or "").replace(" ", "T")[:16],
                "fim": (e.get("dt_ultima_apresentacao") or "").replace(" ", "T")[:16],
                "preco_de": e.get("ingresso_inicial") or "", "preco_ate": e.get("maior_valor_ingresso") or "",
                "gratis": bool(e.get("b_gratuito")), "classificacao": e.get("evento_censura") or "",
                "cancelado": bool(e.get("b_cancelado")), "adiado": bool(e.get("b_adiado")), "esgotado": bool(e.get("esgotado")),
                "texto": texto_html(e.get("descricao"))[:1500], "link": e.get("url_landing_page") or ""})
        if not d.get("next_page_url") or pg >= (d.get("last_page") or pg):
            break
    return {"eventos": eventos, "falhas": falhas, "paginas_lidas": lidas}


def triagem_uhuu(uh, pasta):
    """Mesmas regras da triagem da Sympla. Horários da Uhuu já vêm no fuso do Rio."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import triagem_sympla as T
    hoje = dt.date.today().isoformat(); limite = (dt.date.today() + dt.timedelta(days=62)).isoformat()
    cand, fora = [], []
    for e in uh["eventos"]:
        if e["fim"][:10] < hoje or e["inicio"][:10] > limite:
            continue
        alvo = T.n(" ".join([e["titulo"], e["local"]]))
        motivo = "cancelado" if e["cancelado"] else next((m for m, r in T.FORA if re.search(r, alvo)), None)
        if motivo:
            fora.append((motivo, e)); continue
        prio = 2 if re.search(T.PUBLICO, alvo) or re.search(r"cidade das artes|theatro municipal|sala cecilia", alvo) else 1 if re.search(T.CULTURA, T.n(" ".join([alvo, e["categoria"]]))) else 0
        cand.append((prio, e))
    cand.sort(key=lambda x: (-x[0], x[1]["inicio"]))
    rotulo = {2: "PRIORIDADE: equipamento público ou espaço cultural", 1: "cultural", 0: "verificar"}
    with open(os.path.join(pasta, "FPLAT_uhuu.txt"), "w", encoding="utf-8") as f:
        f.write("FPLAT_uhuu | Uhuu (extração e triagem automática do Todos os Rios) | " + UHUU_LISTA + "\n")
        for nivel in (2, 1, 0):
            f.write(f"## {rotulo[nivel]}\n")
            for pr, e in cand:
                if pr != nivel:
                    continue
                di, hi = e["inicio"][:10], e["inicio"][11:16]; df, hf = e["fim"][:10], e["fim"][11:16]
                temporada = " | TEMPORADA: a listagem só dá a primeira e a última apresentação" if di != df else ""
                preco = "grátis" if e["gratis"] else f"de {e['preco_de']} a {e['preco_ate']} (o menor pode ser meia)"
                avisos = "".join(f" | {x.upper()}" for x in ("adiado", "esgotado") if e[x])
                f.write(f"{di} {hi} até {df} {hf} | {e['titulo']} | {e['local']} | {e['categoria']} | {preco} | "
                        f"classificação: {e['classificacao']}{temporada}{avisos} | {e['link']} | texto da página: {e['texto']}\n")
    with open(os.path.join(pasta, "uhuu-descartados.txt"), "w", encoding="utf-8") as f:
        for m, e in sorted(fora, key=lambda x: x[0]):
            f.write(f"{m} | {e['inicio'][:10]} | {e['titulo']} | {e['local']}\n")
    return len(cand), len(fora)


# ------------------------------------------------------------------ Ingresso.com, teatro e shows (desde 28/11/2026)
INGRESSO_SITE = "https://www.ingresso.com"


def _next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1)).get("props", {}).get("pageProps", {})
    except ValueError:
        return None


def ingresso_palcos():
    """Teatro, shows, stand-up, exposições e eventos da Ingresso.com. O mapa público do site (sitemap.xml)
    lista as casas (/eventos/local/...); a página pública de cada casa traz, embutidos, os eventos em cartaz,
    com período, horário em texto, tipo e endereço. Ficam só as casas da cidade do Rio. Não usamos a chave
    interna que a página de listagem usa no navegador (mesma regra da Riotur)."""
    eventos, falhas, casas = [], [], {}
    st, mapa = baixar(f"{INGRESSO_SITE}/sitemap.xml", limite=20_000_000)
    time.sleep(PAUSA)
    slugs = sorted(set(re.findall(r"<loc>https://www\.ingresso\.com/eventos/local/([^</?#]+)/?</loc>", mapa or "")))
    if not slugs:
        return {"eventos": [], "casas": {}, "falhas": [f"mapa do site sem casas (código {st})"], "casas_lidas": 0}
    lidas = 0
    for slug in slugs:
        st, html = baixar(f"{INGRESSO_SITE}/espetaculos/locais/{slug}")
        time.sleep(PAUSA)
        pp = _next_data(html) if st == 200 else None
        if pp is None:
            falhas.append(f"{slug} (código {st})"); continue
        lidas += 1
        lugar = pp.get("place") or {}
        if ((lugar.get("city") or {}).get("name") or "").strip() != "Rio de Janeiro":
            continue
        resp = pp.get("response") or {}
        lista = resp.get("events") or []
        total = (resp.get("pagination") or {}).get("total_count") or len(lista)
        nome = (lugar.get("name") or "").strip().rstrip(".")
        bairro = (lugar.get("neighborhood") or "").strip()
        casas[slug] = {"nome": nome, "bairro": bairro, "regiao": REGIAO_BAIRRO.get(bairro, ""), "eventos": total}
        if total > len(lista):
            falhas.append(f"{nome}: a página mostra {len(lista)} de {total} eventos")
        for e in lista:
            lg = e.get("place") or lugar
            eventos.append({
                "id": str(e.get("id") or ""), "titulo": (e.get("title") or "").strip(),
                "local": ((lg.get("name") or nome).strip().rstrip(".")), "bairro": (lg.get("neighborhood") or bairro).strip(),
                "endereco": (lg.get("full_address") or "").strip(),
                "categoria": ((e.get("event_type") or {}).get("name") or "").strip(),
                "inicio": (e.get("start_date") or "")[:10], "fim": (e.get("end_date") or "")[:10],
                "quando": " ".join(x for x in [(e.get("date") or "").strip(), texto_html(e.get("schedule"))] if x)[:400],
                "classificacao": ((e.get("rating") or {}).get("name") or "") if isinstance(e.get("rating"), dict) else "",
                "texto": texto_html(e.get("synopsis"))[:1500],
                "link": f"{INGRESSO_SITE}/espetaculos/{e.get('path')}" if e.get("path") else ""})
    return {"eventos": eventos, "casas": casas, "falhas": falhas, "casas_lidas": lidas}


def triagem_ingresso_palcos(ip, pasta):
    """Mesmas regras da triagem da Sympla. A Ingresso.com dá o período e o horário em texto: a redação confere
    os dias na página do evento ou no site do espaço."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import triagem_sympla as T
    hoje = dt.date.today().isoformat(); limite = (dt.date.today() + dt.timedelta(days=62)).isoformat()
    cand, fora = [], []
    for e in ip["eventos"]:
        if (e["fim"] and e["fim"] < hoje) or (e["inicio"] and e["inicio"] > limite):
            continue
        alvo = T.n(" ".join([e["titulo"], e["local"]]))
        motivo = next((m for m, r in T.FORA if re.search(r, alvo)), None)
        if motivo:
            fora.append((motivo, e)); continue
        prio = 2 if re.search(T.PUBLICO, alvo) or re.search(r"sesc|cidade das artes|theatro municipal", alvo) else 1
        cand.append((prio, e))
    cand.sort(key=lambda x: (-x[0], x[1]["inicio"]))
    rotulo = {2: "PRIORIDADE: equipamento público ou espaço cultural", 1: "cultural"}
    with open(os.path.join(pasta, "FPLAT_ingresso.txt"), "w", encoding="utf-8") as f:
        f.write("FPLAT_ingresso | Ingresso.com, teatro e shows (extração e triagem automática do Todos os Rios) | " + INGRESSO_SITE + "/espetaculos\n")
        for nivel in (2, 1):
            f.write(f"## {rotulo[nivel]}\n")
            for pr, e in cand:
                if pr != nivel:
                    continue
                f.write(f"{e['inicio']} até {e['fim']} | {e['titulo']} | {e['local']} ({e['bairro']}), {e['endereco']} | "
                        f"{e['categoria']} | quando: {e['quando']} | classificação: {e['classificacao']} | "
                        f"TEMPORADA: conferir os dias na página | {e['link']} | texto da página: {e['texto']}\n")
    with open(os.path.join(pasta, "ingresso-descartados.txt"), "w", encoding="utf-8") as f:
        for m, e in sorted(fora, key=lambda x: x[0]):
            f.write(f"{m} | {e['inicio']} | {e['titulo']} | {e['local']}\n")
    return len(cand), len(fora)


def hora_rio(iso):
    """'2026-11-19T22:00:00+00:00' -> ('2026-11-19', '19:00') no horário do Rio (UTC−3)."""
    try:
        t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(dt.timezone(dt.timedelta(hours=-3)))
        return t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
    except ValueError:
        return iso[:10], ""


def main(saida):
    os.makedirs(saida, exist_ok=True)
    feito = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ing = ingresso()
    sym = sympla(saida)
    try:
        fv = fever()
    except Exception as e:  # a Fever nunca derruba a ronda
        fv = {"eventos": [], "falhas": [f"erro: {type(e).__name__}"]}
    try:
        uh = uhuu()
    except Exception as e:  # a Uhuu nunca derruba a ronda
        uh = {"eventos": [], "falhas": [f"erro: {type(e).__name__}"], "paginas_lidas": 0}
    try:
        ip = ingresso_palcos()
    except Exception as e:  # nunca derruba a ronda
        ip = {"eventos": [], "casas": {}, "falhas": [f"erro: {type(e).__name__}"], "casas_lidas": 0}
    json.dump({"feito_em": feito, "ingresso": ing, "sympla": sym, "fever": fv, "uhuu": uh, "ingresso_palcos": ip},
              open(os.path.join(saida, "plataformas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    por_cinema = {}
    for s in ing["sessoes"]:
        por_cinema[s["cinema_id"]] = por_cinema.get(s["cinema_id"], 0) + 1
    linhas = [f"# Extração das plataformas — {feito[:10]}", "",
              "Números da última ronda. Os dados brutos ficam no ramo `coleta-bruta` (`plataformas.json`).", "",
              f"## Ingresso.com (cinema): {len(ing['sessoes'])} sessões, {len(ing['filmes'])} filmes", ""]
    linhas += [f"- {v['nome']}: {por_cinema.get(c, 0)} sessões" for c, v in ing["cinemas"].items()]
    linhas += [f"- Falhou: {x}" for x in ing["falhas"]]
    linhas += ["", f"## Sympla: {len(sym['eventos'])} eventos no Rio ({sym['paginas_lidas']} páginas lidas; {sym.get('infantis', 0)} na categoria infantil; {sym.get('detalhes_lidos', 0)} páginas de evento lidas hoje)", ""]
    linhas += [f"- Falhou: {x}" for x in sym["falhas"]] or ["- Sem falhas."]
    try:
        nc, nf = triagem_fever(fv, saida)
    except Exception as e:
        nc, nf = 0, 0; fv["falhas"].append(f"triagem: {type(e).__name__}")
    linhas += ["", f"## Fever: {len(fv['eventos'])} eventos no Rio ({nc} candidatos para a redação, {nf} descartados pela regra)", ""]
    linhas += [f"- Falhou: {x}" for x in fv["falhas"]] or ["- Sem falhas."]
    try:
        nu, nd = triagem_uhuu(uh, saida)
    except Exception as e:
        nu, nd = 0, 0; uh["falhas"].append(f"triagem: {type(e).__name__}")
    linhas += ["", f"## Uhuu: {len(uh['eventos'])} eventos no Rio ({uh['paginas_lidas']} páginas lidas; {nu} candidatos para a redação, {nd} descartados pela regra)", ""]
    linhas += [f"- Falhou: {x}" for x in uh["falhas"]] or ["- Sem falhas."]
    try:
        ni, ndi = triagem_ingresso_palcos(ip, saida)
    except Exception as e:
        ni, ndi = 0, 0; ip["falhas"].append(f"triagem: {type(e).__name__}")
    linhas += ["", f"## Ingresso.com (teatro e shows): {len(ip['eventos'])} eventos no Rio ({ip['casas_lidas']} casas lidas no país; {ni} candidatos para a redação, {ndi} descartados pela regra)", ""]
    linhas += [f"- {v['nome']} ({v['bairro']}): {v['eventos']} eventos" for v in ip["casas"].values() if v["eventos"]]
    linhas += [f"- Falhou: {x}" for x in ip["falhas"]] or ["- Sem falhas."]
    # alarme (16/12/2026): de 9 a 15/12 a Sympla trocou o site e a ronda trouxe 0 eventos por uma semana, sem aviso
    if len(sym["eventos"]) < 300:
        with open(os.path.join(RAIZ, "alarmes.txt"), "a", encoding="utf-8") as f:
            f.write(f"ALARME: a Sympla trouxe só {len(sym['eventos'])} eventos do Rio (o normal é mais de 1.500): o site pode ter mudado\n")
    os.makedirs(os.path.join(RAIZ, "dados", "coleta"), exist_ok=True)
    open(os.path.join(RAIZ, "dados", "coleta", "plataformas.md"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")
    print(f"Ingresso.com: {len(ing['sessoes'])} sessões · Sympla: {len(sym['eventos'])} eventos · Fever: {len(fv['eventos'])} eventos · Uhuu: {len(uh['eventos'])} eventos · Ingresso.com palcos: {len(ip['eventos'])} eventos")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "coleta-bruta")
