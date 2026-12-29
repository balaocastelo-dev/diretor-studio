"""Planejador: transforma o texto do roteiro em projeto.json (cenas, narração, legendas, prompts).

Único input obrigatório: o roteiro. Duração, personagens e CTA são opcionais.
"""
import re

ESTILO = (
    "animação 3D estilo longa-metragem familiar, personagens originais com olhos expressivos e "
    "proporções levemente estilizadas, iluminação cinematográfica suave, cores vibrantes, "
    "materiais detalhados, profundidade de campo, render de alta qualidade, enquadramento vertical 9:16"
)
NEGATIVO = (
    "sem texto, sem letras, sem legendas, sem logotipos, sem marcas d'água, sem personagens de "
    "franquias existentes, sem marcas registradas"
)

CTA_RE = re.compile(
    r"(whats\s?app|chama|acesse|visite|venha|\bvem\b|comenta|comente|coment[aá]rio|\bsiga\b|\bsegue\b|"
    r"clique|link na bio|saiba mais|garanta|aproveite|peça|\bligue\b|fale com|entre em contato|"
    r"compre|agende|www\.|\.com\b|\.info\b|\.com\.br|@[a-z0-9_.]+)",
    re.I,
)
FALA_RE = re.compile(r"^\s*(?:[-–—]\s*)?([A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç ]{0,30}?)\s*:\s*(.+)$")
CENA_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:\[)?\s*(?:cena|scene|quadro)\s*(\d+)?\s*(?:\]|[:.\-–—)]\s*|$)\s*(.*)$", re.I
)
META_RE = re.compile(r"^\s*(t[ií]tulo|title|personagens?|characters?|cta|dura[cç][aã]o|duration|capa)\s*:\s*(.+)$", re.I)
VISUAL_RE = re.compile(r"^\s*[\(\[]\s*(.*?)\s*[\)\]]\s*$")
NOME_RE = re.compile(r"\b([A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{2,})\b")
STOP_NOMES = set("""
O A Os As Um Uma Uns Umas E Ou Mas Se Que De Do Da Dos Das Em No Na Nos Nas Por Para Pra Com Sem
Ele Ela Eles Elas Isso Isto Esse Essa Este Esta Aquele Aquela Então Entao Até Ate Quando Depois Antes
Agora Hoje Lá La Aqui Já Ja Não Nao Sim Você Voce Tu Seu Sua Seus Suas Meu Minha Nosso Nossa Olá Ola Oi
Cena Scene Quadro Título Titulo Narração Narracao Narrador Locução Locutor Voz Final Fim Cta CTA
WhatsApp Whatsapp Instagram Facebook TikTok Youtube YouTube Shorts Reels Pix
""".split())
NARRADOR = {"NARRADOR", "NARRAÇÃO", "NARRACAO", "LOCUÇÃO", "LOCUCAO", "VOZ", "OFF", "LOCUTOR"}


def limpar_md(linha):
    linha = re.sub(r"\*\*|__|`", "", linha)
    linha = re.sub(r"^\s*[-*+]\s+", "", linha)
    return linha.rstrip()


def dividir_frases(texto):
    texto = re.sub(r"\s+", " ", texto).strip()
    if not texto:
        return []
    partes = re.split(r"(?<=[.!?…])\s+(?=[\"“A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9])", texto)
    return [p.strip() for p in partes if p.strip()]


def ler_roteiro(texto):
    """Separa metadados, blocos de cena e falas."""
    meta = {}
    blocos = []
    atual = None

    def novo(cab=""):
        nonlocal atual
        atual = {"cabecalho": cab.strip(" :-–—"), "visual": [], "falas": []}
        blocos.append(atual)

    for bruta in texto.replace("\r", "").split("\n"):
        linha = limpar_md(bruta)
        if not linha.strip():
            if atual and (atual["falas"] or atual["visual"]):
                atual = None  # linha em branco separa blocos
            continue
        m = META_RE.match(linha)
        if m:
            meta[m.group(1).lower()] = m.group(2).strip()
            continue
        m = CENA_RE.match(linha)
        if m and (m.group(1) or re.match(r"^\s*(#+\s*)?(\[)?\s*(cena|scene|quadro)", linha, re.I)):
            novo(m.group(2) or "")
            continue
        if linha.lstrip().startswith("#"):
            t = linha.lstrip("# ").strip()
            if "titulo" not in meta and "título" not in meta and not blocos:
                meta["titulo"] = t
            else:
                novo(t)
            continue
        if atual is None:
            novo()
        mv = VISUAL_RE.match(linha)
        if mv:
            atual["visual"].append(mv.group(1))
            continue
        mf = FALA_RE.match(linha)
        if mf and len(mf.group(1).split()) <= 3 and mf.group(1).lower() not in ("http", "https"):
            quem = mf.group(1).strip()
            fala = mf.group(2).strip()
            if quem.lower() in ("visual", "imagem", "cenário", "cenario", "ação", "acao", "plano"):
                atual["visual"].append(fala)
            else:
                atual["falas"].append((quem, fala))
            continue
        atual["falas"].append(("NARRADOR", linha.strip()))
    blocos = [b for b in blocos if b["falas"] or b["visual"] or b["cabecalho"]]
    return meta, blocos


def detectar_personagens(blocos, meta):
    for chave in ("personagens", "personagem", "characters", "character"):
        if chave in meta:
            return [p.strip() for p in re.split(r"[;,]", meta[chave]) if p.strip()]
    nomes = []
    for b in blocos:
        for quem, _ in b["falas"]:
            if quem.upper() not in NARRADOR and quem not in nomes:
                nomes.append(quem.title() if quem.isupper() else quem)
    contagem = {}
    for b in blocos:
        textos = [b["cabecalho"]] + b["visual"] + [f for _, f in b["falas"]]
        for t in textos:
            for m in NOME_RE.finditer(t or ""):
                n = m.group(1)
                if n in STOP_NOMES:
                    continue
                contagem[n] = contagem.get(n, 0) + 1
    ordenados = sorted(contagem.items(), key=lambda x: -x[1])
    for n, c in ordenados:
        if n not in nomes and (c >= 2 or not nomes):
            nomes.append(n)
        if len(nomes) >= 3:
            break
    return nomes[:4]


def quebrar_legenda(frase, max_chars=38):
    frase = frase.strip()
    if len(frase) <= max_chars:
        return [frase]
    partes = re.split(r"(?<=[,;:…])\s+", frase)
    saida = []
    for p in partes:
        if len(p) <= max_chars:
            if saida and len(saida[-1]) + 1 + len(p) <= max_chars:
                saida[-1] += " " + p
            else:
                saida.append(p)
            continue
        atual = ""
        for w in p.split():
            if atual and len(atual) + 1 + len(w) > max_chars:
                saida.append(atual)
                atual = w
            else:
                atual = (atual + " " + w).strip()
        if atual:
            saida.append(atual)
    return saida


def fracoes_legenda(pedacos):
    total = sum(len(p) for p in pedacos) or 1
    out, acc = [], 0
    for p in pedacos:
        f0 = acc / total
        acc += len(p)
        out.append([p, round(f0, 3), round(acc / total, 3)])
    return out


def texto_para_fala(texto):
    """Ajustes simples para a voz ler melhor (a legenda continua com o texto original)."""
    def preco(m):
        inteiro = m.group(1).replace(".", "")
        cent = m.group(2)
        s = inteiro + " reais"
        if cent and cent != "00":
            s += " e " + cent + " centavos"
        return s
    t = re.sub(r"R\$\s*([\d\.]+)(?:,(\d{2}))?", preco, texto)
    t = re.sub(r"\b([\w-]+)\.(com|info|br|net|app)\b", r"\1 ponto \2", t)
    t = t.replace("&", " e ")
    return t


def planejar(texto, duracao=None, personagens=None, cta=None, titulo=None, max_cenas=None):
    meta, blocos = ler_roteiro(texto)
    if not blocos:
        raise SystemExit("ERRO: o roteiro está vazio.")

    if duracao is None:
        for k in ("duração", "duracao", "duration"):
            if k in meta:
                m = re.search(r"[\d.,]+", meta[k])
                if m:
                    duracao = float(m.group(0).replace(",", "."))
    palavras = sum(len(f.split()) for b in blocos for _, f in b["falas"])
    dur_estimada = max(6.0, palavras / 2.6 + 1.5)

    cta_meta = cta or meta.get("cta")
    ultimo = blocos[-1]
    ultimo_txt = " ".join(f for _, f in ultimo["falas"])
    cta_no_roteiro = bool(CTA_RE.search(ultimo_txt)) and len(blocos) > 1

    cenas_blocos = blocos[:-1] if cta_no_roteiro else blocos
    cta_narracao = ultimo_txt.strip() if cta_no_roteiro else ""
    cta_visual = " ".join(ultimo["visual"]) if cta_no_roteiro else ""
    cta_texto_tela = cta_meta or cta_narracao
    if cta_meta and not cta_narracao:
        cta_narracao = cta_meta

    tem_marcacao = any(b["cabecalho"] for b in blocos) or len([b for b in blocos if b["falas"] or b["visual"]]) > 2
    cenas = []
    if tem_marcacao:
        for b in cenas_blocos:
            narr = " ".join(f for _, f in b["falas"]).strip()
            if not narr and not b["visual"] and not b["cabecalho"]:
                continue
            cenas.append({"cabecalho": b["cabecalho"], "visual": " ".join(b["visual"]), "narracao": narr})
    else:
        frases = []
        for b in cenas_blocos:
            for _, f in b["falas"]:
                frases.extend(dividir_frases(f))
        alvo = duracao or dur_estimada
        n = max_cenas or max(2 if len(frases) > 1 else 1, min(8, round(alvo / 4.5)))
        n = max(1, min(n, len(frases)))
        grupos = [[] for _ in range(n)]
        total = sum(len(f) for f in frases) or 1
        acc, gi = 0, 0
        for f in frases:
            grupos[gi].append(f)
            acc += len(f)
            if gi < n - 1 and acc >= total * (gi + 1) / n - 0.15 * total / n:
                gi += 1
        for g in grupos:
            if g:
                cenas.append({"cabecalho": "", "visual": "", "narracao": " ".join(g)})

    novas = []
    for c in cenas:
        fr = dividir_frases(c["narracao"])
        if len(c["narracao"].split()) > 28 and len(fr) > 1:
            meio = max(1, len(fr) // 2)
            novas.append({**c, "narracao": " ".join(fr[:meio])})
            novas.append({**c, "narracao": " ".join(fr[meio:]),
                          "cabecalho": (c["cabecalho"] + " (continuação)").strip()})
        else:
            novas.append(c)
    cenas = novas

    if personagens:
        nomes = [p.strip() for p in re.split(r"[;,]", personagens) if p.strip()]
    else:
        nomes = detectar_personagens(blocos, meta)
    protagonista = nomes[0].split("(")[0].split(" - ")[0].strip() if nomes else "o personagem principal"

    titulo_final = titulo or meta.get("titulo") or meta.get("título") or meta.get("title")
    if not titulo_final:
        primeira = cenas[0]["narracao"] if cenas else ""
        fr = dividir_frases(primeira)
        titulo_final = (fr[0] if fr else primeira).strip().rstrip(".!?…")
        if len(titulo_final) > 48:
            corte = titulo_final[:48]
            for sep in (",", ":", " mas ", " e "):
                if sep in corte[12:]:
                    corte = corte[:corte.rindex(sep)] if sep != " e " else corte[:corte.rindex(sep)]
                    break
            else:
                corte = corte[:corte.rfind(" ")] if " " in corte else corte
            titulo_final = corte.rstrip(".,;:!?… ")
        titulo_final = titulo_final or "Vídeo DIRETOR STUDIO"

    elenco = ", ".join(nomes) if nomes else "personagem principal original"
    folha = (
        f"Folha de personagem (character sheet) de {elenco}: personagem(ns) 100% original(is), criado(s) para esta história. "
        f"Mostre o mesmo personagem de frente, de lado e de costas, com expressões feliz, preocupado e surpreso, "
        f"corpo inteiro, fundo neutro claro. {ESTILO}. {NEGATIVO}."
    )

    projeto_cenas = []
    for i, c in enumerate(cenas, 1):
        desc = c["visual"] or c["cabecalho"] or c["narracao"]
        legendas = fracoes_legenda([p for fr in dividir_frases(c["narracao"]) for p in quebrar_legenda(fr)]) if c["narracao"] else []
        projeto_cenas.append({
            "id": f"s{i}",
            "tipo": "cena",
            "descricao_visual": desc,
            "narracao": c["narracao"],
            "fala_tts": texto_para_fala(c["narracao"]),
            "legendas": legendas,
            "prompt_imagem": (
                f"{ESTILO}. Cena {i}: {desc}. Personagem: {protagonista}, exatamente igual à folha de personagem "
                f"(mesmo rosto, cabelo, roupa e cores). Composição vertical 9:16, ação clara, emoção legível no rosto. {NEGATIVO}."
            ),
            "prompt_video": (
                f"Anime esta imagem em animação 3D estilo longa-metragem familiar: movimento suave de câmera, "
                f"{protagonista} se mexe de forma natural e expressiva conforme a ação: {desc}. "
                f"Mantenha o personagem idêntico ao quadro inicial. Sem cortes, sem texto."
            ),
            "imagem": f"imagens/s{i}.png",
            "clipe": f"clipes/s{i}.mp4",
        })

    cta_cena = {
        "id": f"s{len(projeto_cenas) + 1}",
        "tipo": "cta",
        "descricao_visual": cta_visual or "Cartela final com chamada para ação",
        "narracao": cta_narracao,
        "fala_tts": texto_para_fala(cta_narracao) if cta_narracao else "",
        "legendas": [],
        "texto_tela": cta_texto_tela or "",
    }

    return {
        "versao": 1,
        "titulo": titulo_final,
        "duracao_alvo": duracao,
        "duracao_estimada_pelo_roteiro": round(dur_estimada, 1),
        "personagens": nomes,
        "estilo": ESTILO,
        "folha_personagem": {"prompt": folha, "arquivo": "personagens/folha.png"},
        "cenas": projeto_cenas,
        "cta": cta_cena,
        "cta_veio_do_roteiro": cta_no_roteiro,
    }


def escrever_prompts_md(projeto, caminho):
    L = [f"# Prompts — {projeto['titulo']}", "",
         "## Folha de personagem (gere primeiro e use como referência em todas as cenas)", "",
         projeto["folha_personagem"]["prompt"], f"Salve em: `{projeto['folha_personagem']['arquivo']}`", ""]
    for c in projeto["cenas"]:
        L += [f"## {c['id'].upper()} — {c['descricao_visual'][:90]}", "",
              f"Narração: {c['narracao']}", "",
              "**Imagem (keyframe 9:16):**", "", c["prompt_imagem"], f"Salve em: `{c['imagem']}`", "",
              "**Vídeo (a partir do keyframe):**", "", c["prompt_video"], f"Salve em: `{c['clipe']}`", ""]
    cta = projeto["cta"]
    L += ["## Cartela final (CTA)", "", f"Narração: {cta['narracao'] or '(sem narração)'}",
          f"Texto na tela: {cta['texto_tela'] or '(derivar do roteiro)'}", ""]
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
