#!/usr/bin/env python3
"""DIRETOR STUDIO — ponto de entrada.

Uso:
  python scripts/diretor.py roteiro.txt [--duracao 30] [opções]
  python scripts/diretor.py --texto "Era uma vez..." --duracao 15
  cat roteiro.md | python scripts/diretor.py - 

O único input obrigatório é o roteiro. Duração, personagens e CTA são opcionais;
quando faltam, são tirados do próprio roteiro.
"""
import argparse
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ds_comum import checar_ferramentas, ler_json, log, salvar_json  # noqa: E402
from ds_planejar import escrever_prompts_md, planejar  # noqa: E402


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return (t or "video")[:40]


def ler_entrada(args):
    if args.texto:
        return args.texto, "roteiro"
    r = args.roteiro
    if r is None:
        if not sys.stdin.isatty():
            return sys.stdin.read(), "roteiro"
        raise SystemExit("ERRO: informe o roteiro (arquivo .txt/.md, --texto \"...\" ou pela entrada padrão).")
    if r == "-":
        return sys.stdin.read(), "roteiro"
    if os.path.isfile(r):
        with open(r, encoding="utf-8-sig") as f:
            return f.read(), os.path.splitext(os.path.basename(r))[0]
    if "\n" in r or len(r.split()) > 3:
        return r, "roteiro"  # roteiro colado direto na linha de comando
    raise SystemExit(f"ERRO: arquivo de roteiro não encontrado: {r}")


def main():
    ap = argparse.ArgumentParser(description="DIRETOR STUDIO: roteiro -> vídeo vertical em animação 3D estilo longa-metragem familiar")
    ap.add_argument("roteiro", nargs="?", help="arquivo .txt/.md com o roteiro, '-' para entrada padrão, ou o texto colado")
    ap.add_argument("--texto", help="roteiro colado como texto")
    ap.add_argument("--duracao", type=float, help="duração final em segundos (opcional)")
    ap.add_argument("--personagens", help="personagens, separados por vírgula (opcional)")
    ap.add_argument("--cta", help="texto da chamada final (opcional)")
    ap.add_argument("--titulo", help="título do vídeo/capa (opcional)")
    ap.add_argument("--saida", help="pasta de trabalho/saída (padrão: ./diretor-studio-saida/<nome>)")
    ap.add_argument("--etapa", choices=["tudo", "planejar", "gerar", "montar"], default="tudo",
                    help="planejar = só cenas e prompts; gerar = planejar + imagens/clipes; montar = só montagem; tudo = completo")
    ap.add_argument("--provedor", choices=["auto", "fal", "replicate", "nenhum"], default="auto",
                    help="API de imagem/vídeo (chave em FAL_KEY ou REPLICATE_API_TOKEN); nenhum = só arquivos existentes/Ken Burns")
    ap.add_argument("--sem-storyboard", action="store_true", help="falha se faltar imagem, em vez de desenhar storyboard provisório")
    ap.add_argument("--voz", default="pt-BR-AntonioNeural", help="voz edge-tts (ex.: pt-BR-FranciscaNeural)")
    ap.add_argument("--taxa", default="+8%", help="velocidade da voz edge-tts")
    ap.add_argument("--musica", help="arquivo de música próprio (senão sintetiza uma trilha livre)")
    ap.add_argument("--sem-musica", action="store_true")
    ap.add_argument("--volume-musica", type=float, default=0.19)
    ap.add_argument("--logo", help="logo PNG para a cartela final e a capa (opcional)")
    ap.add_argument("--site", help="site mostrado na cartela final (opcional)")
    ap.add_argument("--contato", help="telefone/WhatsApp mostrado na cartela final (opcional)")
    ap.add_argument("--contato-rotulo", help="rótulo acima do contato (padrão: FALE COM A GENTE)")
    ap.add_argument("--endereco", help="endereço mostrado na cartela final (opcional)")
    ap.add_argument("--linha-cta", action="append", default=[], help="linha extra na cartela final (pode repetir)")
    ap.add_argument("--cor-fundo", help="cor de fundo da cartela, ex. #102869")
    ap.add_argument("--fonte", help="fonte TTF para legendas/cartela")
    ap.add_argument("--capa-cena", type=int, help="número da cena usada como fundo da capa")
    ap.add_argument("--capa-titulo", help="texto da capa (padrão: título)")
    ap.add_argument("--lufs", type=float, default=-14.0)
    args = ap.parse_args()

    checar_ferramentas()
    texto, nome = ler_entrada(args)
    projeto = planejar(texto, duracao=args.duracao, personagens=args.personagens, cta=args.cta, titulo=args.titulo)
    pasta = os.path.abspath(args.saida or os.path.join("diretor-studio-saida", slug(nome if nome != "roteiro" else projeto["titulo"])))
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "roteiro.txt"), "w", encoding="utf-8") as f:
        f.write(texto)

    pj = os.path.join(pasta, "projeto.json")
    if args.etapa == "montar" and os.path.exists(pj):
        antigo = ler_json(pj)
        # mantém edições manuais feitas pela IA (prompts, narração, legendas) se o roteiro não mudou
        if antigo.get("_roteiro") == texto:
            projeto = antigo
    projeto["_roteiro"] = texto
    salvar_json(pj, projeto)
    escrever_prompts_md(projeto, os.path.join(pasta, "prompts.md"))
    log(f"plano: {len(projeto['cenas'])} cenas + cartela CTA | personagens: {projeto['personagens'] or '(nenhum detectado)'} | "
        f"duração alvo: {projeto['duracao_alvo'] or 'automática (~%.0f s)' % projeto['duracao_estimada_pelo_roteiro']}")
    log("projeto:", pj)
    if args.etapa == "planejar":
        print(json.dumps({"pasta": pasta, "projeto": pj, "prompts": os.path.join(pasta, "prompts.md")}, ensure_ascii=False, indent=2))
        return

    from ds_gerar import gerar_midia
    from ds_musica import sintetizar
    from ds_montar import montar
    from ds_tts import ajustar_velocidade, gerar_narracao
    from ds_verificar import verificar

    alvo = projeto.get("duracao_alvo")
    tl = gerar_narracao(projeto, pasta, args.voz, args.taxa)
    avisos = []

    def total_natural(tl):
        ult = tl["segmentos"][-1]
        return tl["fim_voz"] + (0.6 if ult["dur"] else 3.2)

    natural = total_natural(tl)
    if alvo and natural > alvo + 0.15:
        fator = min(1.35, (natural - 0.3) / max(1.0, alvo - 0.3))
        log(f"narração ({natural:.1f}s) maior que o alvo ({alvo:.1f}s): acelerando voz em {fator:.2f}x")
        tl = ajustar_velocidade(tl, fator, pasta)
        natural = total_natural(tl)
        if natural > alvo + 0.6:
            avisos.append(f"O roteiro é longo para {alvo:.0f}s: o vídeo ficou com {natural:.1f}s. Encurte o texto ou aumente --duracao.")
    total = max(alvo or 0, natural) if not (alvo and natural > alvo + 0.6) else natural
    total = round(total, 3)

    rel = gerar_midia(projeto, pasta, args.provedor, dur_clipes=6.0, permitir_storyboard=not args.sem_storyboard)
    if args.etapa == "gerar":
        print(json.dumps({"pasta": pasta, "midia": rel}, ensure_ascii=False, indent=2))
        return

    if args.musica:
        musica = os.path.abspath(args.musica)
    else:
        musica = os.path.join(pasta, "musica.wav")
        sintetizar(total + 1.0, musica)
    cfg = {
        "musica": musica, "volume_musica": 0.0 if args.sem_musica else args.volume_musica,
        "logo": args.logo, "site": args.site, "contato": args.contato, "contato_rotulo": args.contato_rotulo,
        "endereco": args.endereco, "linhas_cta": args.linha_cta, "cor_fundo": args.cor_fundo, "fonte": args.fonte,
        "capa_cena": args.capa_cena, "capa_titulo": args.capa_titulo, "lufs": args.lufs,
        "cta_tela": args.cta,
    }
    final = os.path.join(pasta, "final.mp4")
    capa = os.path.join(pasta, "capa.jpg")
    info_mont = montar(projeto, tl, pasta, cfg, final, capa, total)
    ver = verificar(final, capa, pasta, alvo if not avisos else None, args.lufs)
    if any("storyboard" in str(v) for v in rel["imagens"].values()):
        avisos.append("Algumas cenas usam storyboard provisório (sem gerador de imagem). Gere as imagens 3D com os prompts de prompts.md e rode de novo.")
    if any("ken-burns" in str(v) for v in rel["clipes"].values()):
        avisos.append("Alguns clipes foram animados com Ken Burns (zoom/pan). Para animação 3D real, gere os clipes com os prompts de vídeo.")
    resultado = {"video": final, "capa": capa, "pasta": pasta, "duracao_total": total, "midia": rel,
                 "montagem": info_mont, "verificacao": ver, "avisos": avisos}
    salvar_json(os.path.join(pasta, "resultado.json"), resultado)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    if not ver["ok"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
