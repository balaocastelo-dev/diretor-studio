"""Geração de imagens e clipes por cena.

Ordem de preferência:
1. Arquivos que a IA hospedeira já colocou em <projeto>/imagens/sN.png e <projeto>/clipes/sN.mp4.
2. API com a chave do próprio usuário em variável de ambiente:
   - fal.ai:    FAL_KEY
   - Replicate: REPLICATE_API_TOKEN
3. Sem nenhuma imagem: quadro provisório desenhado (storyboard) só para testar o fluxo.
Clipes que faltarem são animados a partir da imagem com ffmpeg (Ken Burns: zoom/pan suave).
"""
import base64
import json
import mimetypes
import os
import time
import urllib.error
import urllib.request

from PIL import Image, ImageDraw, ImageFont

from ds_comum import FPS, H, W, achar_fonte, log, run

FAL_IMG_PADRAO = "fal-ai/flux/schnell"
FAL_VID_PADRAO = "fal-ai/kling-video/v2.1/standard/image-to-video"
REP_IMG_PADRAO = "black-forest-labs/flux-schnell"
REP_VID_PADRAO = "wan-video/wan-2.2-i2v-fast"


def _http(url, dados=None, headers=None, metodo=None, timeout=120):
    req = urllib.request.Request(url, data=dados, headers=headers or {}, method=metodo)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("Content-Type", "")


def _baixar(url, destino):
    corpo, _ = _http(url, timeout=300)
    with open(destino, "wb") as f:
        f.write(corpo)
    return destino


def _data_uri(caminho):
    mime = mimetypes.guess_type(caminho)[0] or "image/png"
    with open(caminho, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def escolher_provedor(pedido="auto"):
    if pedido and pedido != "auto":
        return pedido
    if os.environ.get("FAL_KEY"):
        return "fal"
    if os.environ.get("REPLICATE_API_TOKEN"):
        return "replicate"
    return "nenhum"


# ---------------- fal.ai ----------------
def _fal(modelo, payload, timeout_total=900):
    chave = os.environ["FAL_KEY"]
    h = {"Authorization": f"Key {chave}", "Content-Type": "application/json"}
    corpo, _ = _http(f"https://queue.fal.run/{modelo}", json.dumps(payload).encode(), h, "POST")
    sub = json.loads(corpo)
    status_url, resp_url = sub["status_url"], sub["response_url"]
    t0 = time.time()
    while True:
        st = json.loads(_http(status_url, headers=h)[0])
        if st.get("status") == "COMPLETED":
            break
        if st.get("status") in ("FAILED", "ERROR"):
            raise RuntimeError(f"fal.ai falhou: {st}")
        if time.time() - t0 > timeout_total:
            raise TimeoutError("fal.ai demorou demais")
        time.sleep(4)
    return json.loads(_http(resp_url, headers=h)[0])


def fal_imagem(prompt, destino, referencia=None):
    modelo = os.environ.get("DIRETOR_FAL_IMG_MODEL", FAL_IMG_PADRAO)
    payload = {"prompt": prompt, "image_size": {"width": 768, "height": 1344}, "num_images": 1}
    if referencia and os.path.exists(referencia) and "edit" in modelo:
        payload["image_urls"] = [_data_uri(referencia)]
    res = _fal(modelo, payload)
    return _baixar(res["images"][0]["url"], destino)


def fal_video(prompt, imagem, destino):
    modelo = os.environ.get("DIRETOR_FAL_VIDEO_MODEL", FAL_VID_PADRAO)
    res = _fal(modelo, {"prompt": prompt, "image_url": _data_uri(imagem), "aspect_ratio": "9:16"})
    url = (res.get("video") or {}).get("url") or res.get("video_url")
    if not url:
        raise RuntimeError(f"fal.ai não devolveu vídeo: {list(res)}")
    return _baixar(url, destino)


# ---------------- Replicate ----------------
def _replicate(modelo, entrada, timeout_total=900):
    token = os.environ["REPLICATE_API_TOKEN"]
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Prefer": "wait=60"}
    corpo, _ = _http(f"https://api.replicate.com/v1/models/{modelo}/predictions",
                     json.dumps({"input": entrada}).encode(), h, "POST", timeout=120)
    pred = json.loads(corpo)
    t0 = time.time()
    while pred.get("status") not in ("succeeded", "failed", "canceled"):
        if time.time() - t0 > timeout_total:
            raise TimeoutError("Replicate demorou demais")
        time.sleep(4)
        pred = json.loads(_http(pred["urls"]["get"], headers=h)[0])
    if pred["status"] != "succeeded":
        raise RuntimeError(f"Replicate falhou: {pred.get('error')}")
    out = pred["output"]
    return out[0] if isinstance(out, list) else out


def replicate_imagem(prompt, destino, referencia=None):
    modelo = os.environ.get("DIRETOR_REPLICATE_IMG_MODEL", REP_IMG_PADRAO)
    entrada = {"prompt": prompt, "aspect_ratio": "9:16", "output_format": "png"}
    if referencia and os.path.exists(referencia):
        entrada["image"] = _data_uri(referencia)
        entrada.pop("aspect_ratio", None)
    return _baixar(_replicate(modelo, entrada), destino)


def replicate_video(prompt, imagem, destino):
    modelo = os.environ.get("DIRETOR_REPLICATE_VIDEO_MODEL", REP_VID_PADRAO)
    url = _replicate(modelo, {"prompt": prompt, "image": _data_uri(imagem)})
    return _baixar(url, destino)


# ---------------- storyboard provisório ----------------
PALETA = [(38, 70, 140), (120, 60, 150), (30, 120, 120), (170, 90, 40), (40, 110, 60), (140, 50, 80)]


def _quebrar(draw, texto, fonte, largura):
    linhas, atual = [], ""
    for w in texto.split():
        teste = (atual + " " + w).strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = w
    if atual:
        linhas.append(atual)
    return linhas


def storyboard(cena, indice, destino, personagens):
    """Quadro provisório vertical (não é a animação final; serve para testar e planejar)."""
    cor = PALETA[indice % len(PALETA)]
    img = Image.new("RGB", (W, H), cor)
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c * (1 - 0.55 * k) + 20 * k) for c in cor))
    # "personagem" estilizado simples
    cx, cy = W // 2, 980
    d.ellipse([cx - 230, cy + 250, cx + 230, cy + 330], fill=(0, 0, 0))
    d.rounded_rectangle([cx - 170, cy - 40, cx + 170, cy + 300], radius=90, fill=(240, 200, 90))
    d.ellipse([cx - 190, cy - 420, cx + 190, cy - 40], fill=(250, 214, 180))
    d.pieslice([cx - 200, cy - 450, cx + 200, cy - 150], 180, 360, fill=(70, 45, 30))
    d.ellipse([cx - 95, cy - 270, cx - 45, cy - 200], fill=(30, 30, 40))
    d.ellipse([cx + 45, cy - 270, cx + 95, cy - 200], fill=(30, 30, 40))
    d.arc([cx - 70, cy - 190, cx + 70, cy - 110], 20, 160, fill=(120, 50, 50), width=10)
    # sem texto no quadro: as legendas e a capa são aplicadas depois
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    img.save(destino)
    return destino


def folha_storyboard(projeto, destino):
    cena = {"id": "folha", "descricao_visual": "Folha de personagem: " + (", ".join(projeto["personagens"]) or "personagem original")}
    return storyboard(cena, 2, destino, projeto["personagens"])


# ---------------- Ken Burns ----------------
def ken_burns(imagem, destino, dur, indice=0):
    quadros = max(2, int(round(dur * FPS)))
    modo = indice % 4
    if modo == 0:
        z, x, y = f"1+0.12*on/{quadros}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif modo == 1:
        z, x, y = "1.12", f"(iw-iw/zoom)*on/{quadros}", "ih/2-(ih/zoom/2)"
    elif modo == 2:
        z, x, y = f"1.12-0.12*on/{quadros}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    else:
        z, x, y = "1.12", f"(iw-iw/zoom)*(1-on/{quadros})", "ih/2-(ih/zoom/2)"
    vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={quadros}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p")
    run(["ffmpeg", "-y", "-v", "error", "-i", imagem, "-vf", vf, "-frames:v", str(quadros), "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", destino])
    return destino


def gerar_midia(projeto, pasta, provedor="auto", dur_clipes=6.0, permitir_storyboard=True):
    prov = escolher_provedor(provedor)
    for sub in ("imagens", "clipes", "personagens"):
        os.makedirs(os.path.join(pasta, sub), exist_ok=True)
    relatorio = {"provedor": prov, "imagens": {}, "clipes": {}}

    folha = os.path.join(pasta, projeto["folha_personagem"]["arquivo"])
    if not os.path.exists(folha) and prov in ("fal", "replicate"):
        try:
            (fal_imagem if prov == "fal" else replicate_imagem)(projeto["folha_personagem"]["prompt"], folha)
            log("folha de personagem gerada via", prov)
        except Exception as e:
            log("aviso: folha de personagem não gerada:", e)
    if not os.path.exists(folha) and permitir_storyboard:
        folha_storyboard(projeto, folha)
        relatorio["folha"] = "storyboard provisório"
    else:
        relatorio["folha"] = "existente" if os.path.exists(folha) else "ausente"

    for i, c in enumerate(projeto["cenas"]):
        img = os.path.join(pasta, c["imagem"])
        clipe = os.path.join(pasta, c["clipe"])
        if not os.path.exists(img):
            feito = False
            if prov in ("fal", "replicate"):
                try:
                    (fal_imagem if prov == "fal" else replicate_imagem)(c["prompt_imagem"], img, folha)
                    feito = True
                    relatorio["imagens"][c["id"]] = prov
                except Exception as e:
                    log(f"aviso: imagem {c['id']} via {prov} falhou: {e}")
            if not feito:
                if not permitir_storyboard:
                    raise SystemExit(f"ERRO: falta a imagem {img}. Gere-a com o prompt em prompts.md.")
                storyboard(c, i, img, projeto["personagens"])
                relatorio["imagens"][c["id"]] = "storyboard provisório"
        else:
            relatorio["imagens"][c["id"]] = "existente"

        if not os.path.exists(clipe):
            feito = False
            if prov in ("fal", "replicate"):
                try:
                    (fal_video if prov == "fal" else replicate_video)(c["prompt_video"], img, clipe)
                    feito = True
                    relatorio["clipes"][c["id"]] = prov
                except Exception as e:
                    log(f"aviso: vídeo {c['id']} via {prov} falhou: {e}; usando Ken Burns")
            if not feito:
                ken_burns(img, clipe, dur_clipes, i)
                relatorio["clipes"][c["id"]] = "ken-burns (ffmpeg)"
        else:
            relatorio["clipes"][c["id"]] = "existente"
        log(f"{c['id']}: imagem={relatorio['imagens'][c['id']]}, clipe={relatorio['clipes'][c['id']]}")
    return relatorio
