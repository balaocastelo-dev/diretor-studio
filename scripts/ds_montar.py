"""Montagem final: clipes + cartela CTA + legendas + música + narração -> 1080x1920 30 fps, -14 LUFS, capa."""
import json
import math
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ds_comum import FPS, H, W, achar_fonte, hex_rgb, log, probe_dur, run

XFADE = 0.25


def _fonte(caminho, tam, negrito=True):
    return ImageFont.truetype(achar_fonte(negrito, caminho), tam)


def quebrar(draw, texto, fonte, largura, stroke=0):
    linhas, atual = [], ""
    for w in texto.split():
        teste = (atual + " " + w).strip()
        bb = draw.textbbox((0, 0), teste, font=fonte, stroke_width=stroke)
        if bb[2] - bb[0] <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = w
    if atual:
        linhas.append(atual)
    return linhas


def _centro(draw, y, texto, fonte, fill, stroke=0, stroke_fill=(0, 0, 0)):
    bb = draw.textbbox((0, 0), texto, font=fonte, stroke_width=stroke)
    draw.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y), texto, font=fonte, fill=fill,
              stroke_width=stroke, stroke_fill=stroke_fill)


def _encaixar(img, w, h):
    img = img.convert("RGB")
    s = max(w / img.width, h / img.height)
    img = img.resize((max(w, int(img.width * s)), max(h, int(img.height * s))), Image.LANCZOS)
    cx, cy = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((cx, cy, cx + w, cy + h))


def _colar_logo(base, logo_path, caixa):
    x0, y0, x1, y1 = caixa
    logo = Image.open(logo_path).convert("RGBA")
    s = min((x1 - x0 - 60) / logo.width, (y1 - y0 - 50) / logo.height)
    logo = logo.resize((max(1, int(logo.width * s)), max(1, int(logo.height * s))), Image.LANCZOS)
    base.paste(logo, (x0 + (x1 - x0 - logo.width) // 2, y0 + (y1 - y0 - logo.height) // 2), logo)


# ---------------- cartela final ----------------
def montar_endcard(projeto, cfg, pasta, fundo=None):
    cor = hex_rgb(cfg.get("cor_fundo"), (16, 40, 105))
    destaque = hex_rgb(cfg.get("cor_destaque"), (255, 214, 48))
    if fundo and os.path.exists(fundo):
        img = _encaixar(Image.open(fundo), W, H).convert("RGBA")
        img = Image.alpha_composite(img, Image.new("RGBA", (W, H), cor + (200,)))
    else:
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        for y in range(H):
            k = math.sin(y / H * math.pi)
            d.line([(0, y), (W, y)], fill=tuple(int(c * (0.55 + 0.45 * k)) for c in cor))
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([140, 180, 940, 980], fill=(255, 255, 255, 45))
        img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(85)))
    d = ImageDraw.Draw(img)
    fonte = cfg.get("fonte")
    y = 230
    logo = cfg.get("logo")
    if logo and os.path.exists(logo):
        d.rounded_rectangle([130, y, 950, y + 330], radius=42, fill=(255, 255, 255, 250))
        _colar_logo(img, logo, (130, y, 950, y + 330))
        y += 400
    else:
        y += 60

    texto = (cfg.get("cta_tela") or projeto["cta"].get("texto_tela") or projeto["titulo"]).strip()
    ft = _fonte(fonte, 72)
    linhas = quebrar(d, texto, ft, 900, 3)[:4]
    while len(linhas) > 2 and ft.size > 52:
        ft = _fonte(fonte, ft.size - 6)
        linhas = quebrar(d, texto, ft, 900, 3)[:4]
    for i, ln in enumerate(linhas):
        _centro(d, y, ln, ft, destaque if i == len(linhas) - 1 and len(linhas) > 1 else (255, 255, 255),
                3, (10, 22, 55))
        y += int(ft.size * 1.25)
    y += 50

    extras = [e for e in (cfg.get("linhas_cta") or []) if e]
    if extras:
        fp = _fonte(fonte, 40)
        todas = [l for e in extras for l in quebrar(d, e, fp, 860)]
        alt = 40 + 58 * len(todas)
        d.rounded_rectangle([70, y, 1010, y + alt], radius=28, fill=(9, 22, 58, 255), outline=(120, 180, 255, 255), width=3)
        yy = y + 22
        for ln in todas:
            _centro(d, yy, ln, fp, (240, 247, 255))
            yy += 58
        y += alt + 60

    contato = cfg.get("contato")
    if contato:
        fc1, fc2 = _fonte(fonte, 38), _fonte(fonte, 62)
        d.rounded_rectangle([95, y, 985, y + 210], radius=36, fill=(34, 197, 94, 255), outline=(255, 255, 255, 220), width=4)
        _centro(d, y + 28, (cfg.get("contato_rotulo") or "FALE COM A GENTE").upper(), fc1, (255, 255, 255))
        _centro(d, y + 95, contato, fc2, (255, 255, 255))
        y += 270
    site = cfg.get("site")
    if site:
        fs = _fonte(fonte, 58)
        larg = max(600, int(d.textlength(site, font=fs)) + 120)
        d.rounded_rectangle([(W - larg) // 2, y, (W + larg) // 2, y + 110], radius=28, fill=(239, 68, 68, 255))
        _centro(d, y + 20, site, fs, (255, 255, 255))
        y += 170
    if cfg.get("endereco"):
        fe = _fonte(fonte, 36, False)
        for ln in quebrar(d, cfg["endereco"], fe, 900):
            _centro(d, y, ln, fe, (220, 235, 255))
            y += 52
    caminho = os.path.join(pasta, "endcard.png")
    img.convert("RGB").save(caminho)
    return caminho


# ---------------- legendas ----------------
def montar_legendas(tl, pasta, fonte=None, destacar=None):
    cap_dir = os.path.join(pasta, "legendas")
    os.makedirs(cap_dir, exist_ok=True)
    fc = _fonte(fonte, 54)
    eventos, idx = [], 0
    destaque_re = re.compile(destacar, re.I) if destacar else re.compile(r"R\$|\d+x\b|grátis|gratis|promoção|promocao|desconto", re.I)
    for seg in tl["segmentos"]:
        if seg["tipo"] == "cta" or not seg["dur"]:
            continue
        legendas = seg["legendas"] or [[seg["texto"], 0.0, 1.0]]
        for texto, f0, f1 in legendas:
            t0 = round(seg["start"] + seg["dur"] * f0, 3)
            t1 = round(seg["start"] + seg["dur"] * f1, 3)
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            linhas = quebrar(d, texto, fc, 900, 5)
            lh = 68
            maior = max(d.textbbox((0, 0), ln, font=fc, stroke_width=5)[2] for ln in linhas)
            bw, bh = min(W - 80, maior + 64), len(linhas) * lh + 40
            bx0, by0 = (W - bw) // 2, 1560 - bh // 2
            d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=26, fill=(10, 18, 42, 195),
                                outline=(255, 214, 48, 220), width=3)
            yy = by0 + 18
            for ln in linhas:
                bb = d.textbbox((0, 0), ln, font=fc, stroke_width=5)
                cor = (255, 218, 60, 255) if destaque_re.search(ln) else (255, 255, 255, 255)
                d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], yy), ln, font=fc, fill=cor,
                       stroke_width=5, stroke_fill=(8, 12, 24, 255))
                yy += lh
            p = os.path.join(cap_dir, f"leg_{idx:02d}.png")
            img.save(p)
            eventos.append((p, t0, t1))
            idx += 1
    return eventos


# ---------------- linha do tempo das cenas ----------------
def limites_cenas(tl, total):
    segs = tl["segmentos"]
    b = [0.0]
    for i in range(len(segs) - 1):
        b.append(round((segs[i]["end"] + segs[i + 1]["start"]) / 2.0, 3))
    if not segs[-1]["dur"]:
        # CTA sem narração: reserva os últimos segundos
        reserva = min(4.0, max(2.5, total * 0.15))
        if len(b) > 1:
            b[-1] = round(max(b[-2] + 1.0, total - reserva), 3)
        else:
            b[-1] = round(total - reserva, 3)
    b.append(round(total, 3))
    return b


def normalizar(clipe, saida, dur, imagem_fallback=None):
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p,"
          f"tpad=stop_mode=clone:stop_duration={dur + 1:.3f}")
    run(["ffmpeg", "-y", "-v", "error", "-i", clipe, "-vf", vf, "-t", f"{dur:.3f}", "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", saida])


def montar(projeto, tl, pasta, cfg, saida_mp4, saida_capa, total):
    norm_dir = os.path.join(pasta, "norm")
    os.makedirs(norm_dir, exist_ok=True)
    cenas = projeto["cenas"]
    bounds = limites_cenas(tl, total)
    n = len(cenas) + 1  # + cartela
    assert len(bounds) == n + 1, (bounds, n)

    ultima_img = os.path.join(pasta, cenas[-1]["imagem"])
    endcard = montar_endcard(projeto, cfg, pasta, fundo=ultima_img if cfg.get("cta_com_fundo") else None)

    partes = []
    for i, c in enumerate(cenas):
        precisa = (bounds[i + 1] - bounds[i]) + XFADE
        p = os.path.join(norm_dir, c["id"] + ".mp4")
        normalizar(os.path.join(pasta, c["clipe"]), p, precisa)
        partes.append(p)
    dur_fim = bounds[n] - bounds[n - 1]
    fim = os.path.join(norm_dir, "cta.mp4")
    quadros = max(2, int(round(dur_fim * FPS)))
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", endcard,
         "-vf", f"scale=1140:2026,zoompan=z='1+0.035*on/{quadros}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={quadros}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p",
         "-t", f"{dur_fim:.3f}", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", fim])
    partes.append(fim)

    base = os.path.join(pasta, "base_concat.mp4")
    if len(partes) == 1:
        run(["ffmpeg", "-y", "-v", "error", "-i", partes[0], "-c", "copy", base])
    else:
        entradas = []
        for p in partes:
            entradas += ["-i", p]
        durs = [(bounds[i + 1] - bounds[i]) + (XFADE if i < n - 1 else 0.0) for i in range(n)]
        fc, cur, acc = [], "[0:v]", durs[0]
        for i in range(1, n):
            off = acc - XFADE
            lbl = f"[v{i}]" if i < n - 1 else "[vout]"
            fc.append(f"{cur}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={off:.3f}{lbl}")
            cur = lbl
            acc = off + durs[i]
        run(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join(fc), "-map", "[vout]",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", base])

    eventos = montar_legendas(tl, pasta, cfg.get("fonte"), cfg.get("destacar"))
    com_leg = os.path.join(pasta, "video_legendas.mp4")
    if eventos:
        entradas, fc, cur = ["-i", base], [], "[0:v]"
        for k, (p, t0, t1) in enumerate(eventos):
            entradas += ["-i", p]
            lbl = f"[o{k}]" if k < len(eventos) - 1 else "[vf]"
            fc.append(f"{cur}[{k + 1}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1:.3f})'{lbl}")
            cur = lbl
        run(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join(fc), "-map", "[vf]",
             "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", com_leg])
    else:
        com_leg = base

    # áudio
    musica = cfg["musica"]
    bruto = os.path.join(pasta, "mix_bruto.wav")
    entradas = ["-i", musica]
    vol_mus = cfg.get("volume_musica", 0.19)
    fc = [f"[0:a]atrim=0:{total:.3f},apad=whole_dur={total:.3f},volume={vol_mus},afade=t=in:st=0:d=0.4,"
          f"afade=t=out:st={max(0, total - 1.2):.3f}:d=1.2,aformat=channel_layouts=stereo[mus]"]
    labels = ["[mus]"]
    k = 1
    for seg in tl["segmentos"]:
        if not seg["wav"]:
            continue
        entradas += ["-i", seg["wav"]]
        ms = int(round(seg["start"] * 1000))
        fc.append(f"[{k}:a]aformat=channel_layouts=stereo,adelay={ms}|{ms},volume=1.15[s{k}]")
        labels.append(f"[s{k}]")
        k += 1
    fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,"
              f"alimiter=limit=0.95,atrim=0:{total:.3f}[aout]")
    run(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join(fc), "-map", "[aout]",
         "-ar", "48000", "-ac", "2", bruto])

    alvo = cfg.get("lufs", -14.0)
    p1 = subprocess.run(["ffmpeg", "-i", bruto, "-af", f"loudnorm=I={alvo}:TP=-1.5:LRA=11:print_format=json",
                         "-f", "null", "-"], capture_output=True, text=True)
    st = json.loads(p1.stderr[p1.stderr.rfind("{"):p1.stderr.rfind("}") + 1])
    norm = os.path.join(pasta, "mix_norm.wav")
    if float(st["input_i"]) < -70:
        run(["ffmpeg", "-y", "-v", "error", "-i", bruto, "-ar", "48000", norm])
    else:
        ln = (f"loudnorm=I={alvo}:TP=-1.5:LRA=11:linear=true:measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
              f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:offset={st['target_offset']}")
        run(["ffmpeg", "-y", "-v", "error", "-i", bruto, "-af", ln, "-ar", "48000", "-ac", "2", norm])

    os.makedirs(os.path.dirname(os.path.abspath(saida_mp4)), exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-i", com_leg, "-i", norm, "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}",
         "-movflags", "+faststart", saida_mp4])

    montar_capa(projeto, cfg, pasta, saida_capa, bounds)
    return {"limites_cenas": bounds, "legendas": len(eventos), "endcard": endcard}


def montar_capa(projeto, cfg, pasta, saida_capa, bounds):
    cenas = projeto["cenas"]
    idx = cfg.get("capa_cena")
    idx = int(idx) - 1 if idx else min(len(cenas) - 1, max(0, len(cenas) // 2))
    idx = max(0, min(idx, len(cenas) - 1))
    fonte_img = os.path.join(pasta, cenas[idx]["imagem"])
    if not os.path.exists(fonte_img):
        t = (bounds[idx] + bounds[idx + 1]) / 2
        fonte_img = os.path.join(pasta, "_capa_frame.png")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", os.path.join(pasta, "base_concat.mp4"),
             "-frames:v", "1", fonte_img])
    bg = _encaixar(Image.open(fonte_img), W, H).convert("RGBA")
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(560):
        sd.line([(0, y), (W, y)], fill=(8, 16, 40, int(205 * (1 - y / 560) ** 1.3)))
    for y in range(H - 460, H):
        sd.line([(0, y), (W, y)], fill=(8, 16, 40, int(215 * ((y - (H - 460)) / 460) ** 1.2)))
    bg = Image.alpha_composite(bg, scrim)
    d = ImageDraw.Draw(bg)
    fonte = cfg.get("fonte")
    titulo = (cfg.get("capa_titulo") or projeto["titulo"]).upper()
    ft = _fonte(fonte, 78)
    linhas = quebrar(d, titulo, ft, 920, 6)[:3]
    y = 110
    for i, ln in enumerate(linhas):
        _centro(d, y, ln, ft, (255, 214, 48) if i == 1 else (255, 255, 255), 6, (10, 18, 40))
        y += int(ft.size * 1.18)
    logo = cfg.get("logo")
    if logo and os.path.exists(logo):
        d.rounded_rectangle([240, 1590, 840, 1745], radius=30, fill=(255, 255, 255, 242))
        _colar_logo(bg, logo, (240, 1590, 840, 1745))
    if cfg.get("site"):
        _centro(d, 1775, cfg["site"], _fonte(fonte, 40), (230, 240, 255), 4, (10, 18, 40))
    os.makedirs(os.path.dirname(os.path.abspath(saida_capa)), exist_ok=True)
    bg.convert("RGB").save(saida_capa, quality=92)
    return saida_capa
