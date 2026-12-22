#!/usr/bin/env python3
"""Local, endereço, data e preço dos eventos da Sympla vendidos pelo Bileto (desde 17/12/2026).

Teatros e casas como Teatro Vanucci, Brigitte Blair, Clara Nunes, Acaso Cultural e Rio Scenarium vendem pelo
Bileto (bileto.sympla.com.br). A lista da Sympla mostra esses eventos sem o local, e a página do Bileto só se
monta no navegador: a leitura simples recebe uma página vazia. Por isso a redação deixava de lado dezenas de
shows e peças por semana (cotejo com o Rio Show de 17/12/2026: Golden Boys, Night Grooves, Bruno de Lorenzo,
Três em Travessia).

Este passo roda depois de plataformas.py e antes da triagem: abre num navegador sem tela (Chromium, gratuito),
uma vez só, a página de cada evento novo do Bileto, lê o que o público vê (local e endereço, dia, hora, faixa
de preço) e completa plataformas.json. O que já foi lido fica num cache no ramo coleta-bruta.
Se o navegador não estiver instalado ou algo falhar, nada se perde: a ronda segue como antes.

Uso: python3 bileto.py <pasta da ronda>
"""
import datetime as dt, json, os, re, subprocess, sys, time

CACHE = "bileto-cache.json"
POR_RONDA = 150          # páginas novas abertas por ronda (cerca de 3 segundos cada)
MESES = {n: i for i, n in enumerate(["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                                     "setembro", "outubro", "novembro", "dezembro"], 1)}


def _ano(d, m, hoje):
    a = hoje.year
    try:
        if dt.date(a, m, d) < hoje - dt.timedelta(days=10):
            a += 1
    except ValueError:
        pass
    return a


def ler_texto(txt, hoje=None):
    """Tira os fatos do texto visível da página do Bileto. Exemplo do que a página mostra:
        Bruno de Lorenzo – Recital de piano solo
        17 de Dezembro
        Quinta às 20h00
        Acaso Cultural - Rua Vicente de Sousa, 16, Rio de Janeiro - Rio de Janeiro
        Ingressos entre R$ 55,00 e R$ 200,00
    """
    hoje = hoje or dt.date.today()
    linhas = [l.strip() for l in (txt or "").split("\n") if l.strip()]
    d = {}
    for i, l in enumerate(linhas):
        m = re.fullmatch(r"(\d{1,2}) de ([A-Za-zçÇ]+)", l)
        if m and "inicio" not in d and m.group(2).lower() in MESES:
            dia, mes = int(m.group(1)), MESES[m.group(2).lower()]
            hora = "00:00"
            for prox in linhas[i + 1:i + 3]:
                h = re.search(r"(?<!\d)(\d{1,2})h(\d{2})?\b", prox)
                if h:
                    hora = f"{int(h.group(1)):02d}:{h.group(2) or '00'}"
                    break
            try:
                data = dt.date(_ano(dia, mes, hoje), mes, dia).isoformat()
                d["inicio"] = f"{data}T{hora}:00-03:00"
            except ValueError:
                pass
            continue
        m = re.fullmatch(r"(.+?) - (.+), ([^,]+?) - ([^,]+)", l)
        if m and "local" not in d and not l.startswith("R$"):
            d["local"], d["endereco"], d["cidade"] = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
            continue
        m = re.search(r"Ingressos entre (R\$ [\d.,]+) e (R\$ [\d.,]+)", l)
        if m and "preco" not in d:
            d["preco"] = f"de {m.group(1)} a {m.group(2)}"
            continue
        m = re.search(r"(?:Ingressos a partir de|A partir de) (R\$ [\d.,]+)", l, re.I)
        if m and "preco" not in d:
            d["preco"] = f"a partir de {m.group(1)}"
    return d


def _cache(pasta):
    if os.path.exists(os.path.join(pasta, CACHE)):
        return json.load(open(os.path.join(pasta, CACHE), encoding="utf-8"))
    try:
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "coleta-bruta"], check=True, timeout=120, capture_output=True)
        out = subprocess.run(["git", "show", f"FETCH_HEAD:{CACHE}"], check=True, capture_output=True, timeout=120).stdout
        return json.loads(out.decode("utf-8"))
    except Exception:
        return {}


def main(pasta):
    arq = os.path.join(pasta, "plataformas.json")
    dados = json.load(open(arq, encoding="utf-8"))
    eventos = dados["sympla"]["eventos"]
    alvo = [e for e in eventos if "bileto.sympla.com.br" in e.get("link", "")]
    cache = _cache(pasta)
    novos = [e for e in alvo if e["link"] not in cache]
    lidas, falhas = 0, []
    if novos:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            falhas.append("navegador sem tela não instalado; Bileto sem local nesta ronda")
            novos = []
    if novos:
        with sync_playwright() as p:
            nav = p.chromium.launch()
            pag = nav.new_page(user_agent="Mozilla/5.0 (compatible; TodosOsRiosBot/1.0; +https://todososrios.com.br)")
            inicio, seguidas = time.time(), 0
            for e in novos[:POR_RONDA]:
                if seguidas >= 5 or time.time() - inicio > 15 * 60:   # site barrando ou lento: para e tenta amanhã
                    falhas.append("leitura interrompida (5 falhas seguidas ou 15 minutos); o resto fica para a próxima ronda")
                    break
                resp = None
                try:
                    # Desde 17/12/2026 a espera por um título <h1> nunca deu certo no GitHub (0 páginas lidas).
                    # Agora: espera a página carregar por completo e lê o texto que houver, de <main> ou do corpo.
                    resp = pag.goto(e["link"], timeout=45000, wait_until="networkidle")
                    pag.wait_for_timeout(1500)
                    txt = pag.inner_text("main") if pag.query_selector("main") else pag.inner_text("body")
                    det = ler_texto(txt)
                    if not det.get("local") and not det.get("inicio"):
                        raise ValueError("página sem local nem data no texto")
                    cache[e["link"]] = det
                    lidas += 1
                    seguidas = 0
                except Exception as x:
                    # diagnóstico: o que o navegador recebeu (código da resposta, título e começo do texto)
                    try:
                        diag = (f"HTTP {resp.status if resp else '?'} | título: {pag.title()[:60]} | "
                                f"texto: {' '.join(pag.inner_text('body').split())[:160]}")
                    except Exception:
                        diag = "sem diagnóstico"
                    falhas.append(f"{e['link']}: {type(x).__name__}: {str(x)[:80]} || {diag}")
                    seguidas += 1
            nav.close()
    usados, fora = 0, set()
    for e in alvo:
        det = cache.get(e["link"]) or {}
        if det.get("local"):
            usados += 1
            e["local"], e["endereco"] = det["local"], det.get("endereco", "")
        if det.get("inicio") and (not e.get("inicio") or e["inicio"][11:16] == "00:00"):
            e["inicio"] = det["inicio"]
            if not e.get("fim"):
                e["fim"] = det["inicio"]
        if det.get("preco"):
            e["preco_bileto"] = det["preco"]
        if det.get("cidade") and not det["cidade"].lower().startswith("rio de janeiro"):
            fora.add(e["link"])
    dados["sympla"]["eventos"] = [e for e in eventos if e.get("link") not in fora]
    dados["sympla"]["bileto"] = {"eventos": len(alvo), "com_local": usados, "lidas_hoje": lidas,
                                 "adiadas": max(0, len(novos) - POR_RONDA), "falhas": falhas[:20]}
    json.dump(dados, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(cache, open(os.path.join(pasta, CACHE), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Bileto: {len(alvo)} eventos, {usados} com local, {lidas} páginas lidas hoje, {len(fora)} fora do município, {len(falhas)} falhas")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "coleta-bruta")
