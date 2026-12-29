import re
"""Confere o vídeo final (formato, duração, loudness) e extrai quadros para revisão visual."""
import json
import os
import subprocess

from PIL import Image, ImageDraw

from ds_comum import run


def medir_lufs(caminho):
    """Loudness integrado EBU R128 (ffmpeg ebur128), o mesmo padrão de -14 LUFS das redes."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", caminho, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    resumo = p.stderr[p.stderr.rfind("Summary:"):]
    mi = re.search(r"I:\s+(-?[\d.]+|-inf)\s+LUFS", resumo)
    mp = re.search(r"Peak:\s+(-?[\d.]+|-inf)\s+dBFS", resumo)
    if mi:
        try:
            return float(mi.group(1)), (float(mp.group(1)) if mp else None)
        except ValueError:
            return None, None
    return _medir_loudnorm(caminho)


def _medir_loudnorm(caminho):
    p = subprocess.run(["ffmpeg", "-i", caminho, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    try:
        st = json.loads(p.stderr[p.stderr.rfind("{"):p.stderr.rfind("}") + 1])
        return float(st["input_i"]), float(st["input_tp"])
    except Exception:
        return None, None


def verificar(mp4, capa, pasta, duracao_alvo=None, lufs_alvo=-14.0):
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", mp4]).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    num, den = (v.get("r_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den or 1)
    dur = float(info["format"]["duration"])
    lufs, tp = medir_lufs(mp4) if a else (None, None)
    problemas = []
    if (v["width"], v["height"]) != (1080, 1920):
        problemas.append(f"resolução {v['width']}x{v['height']} (esperado 1080x1920)")
    if abs(fps - 30) > 0.01:
        problemas.append(f"fps {fps:.2f} (esperado 30)")
    if duracao_alvo and abs(dur - duracao_alvo) > 0.6:
        problemas.append(f"duração {dur:.2f}s longe do alvo {duracao_alvo}s")
    if lufs is None or abs(lufs - lufs_alvo) > 1.0:
        problemas.append(f"loudness {lufs} LUFS (esperado {lufs_alvo})")
    if tp is not None and tp > -1.0:
        problemas.append(f"true peak {tp} dBTP alto")
    if not os.path.exists(capa):
        problemas.append("capa não gerada")

    vdir = os.path.join(pasta, "verificacao")
    os.makedirs(vdir, exist_ok=True)
    n = 8
    quadros = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = os.path.join(vdir, f"q{i + 1}_{t:.1f}s.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", mp4, "-frames:v", "1", "-q:v", "3", p])
        quadros.append((p, t))
    folha = os.path.join(vdir, "folha_quadros.jpg")
    tw, th = 270, 480
    sheet = Image.new("RGB", (tw * 4, th * 2), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (p, t) in enumerate(quadros):
        im = Image.open(p).convert("RGB").resize((tw, th))
        x, y = (i % 4) * tw, (i // 4) * th
        sheet.paste(im, (x, y))
        d.rectangle([x + 6, y + 6, x + 110, y + 36], fill=(0, 0, 0))
        d.text((x + 12, y + 10), f"{t:.1f}s", fill=(255, 255, 0))
    sheet.save(folha, quality=88)

    return {
        "arquivo": mp4,
        "capa": capa,
        "resolucao": f"{v['width']}x{v['height']}",
        "fps": round(fps, 3),
        "duracao_s": round(dur, 2),
        "codec_video": v.get("codec_name"),
        "codec_audio": a.get("codec_name") if a else None,
        "lufs": lufs,
        "true_peak_dbtp": tp,
        "folha_quadros": folha,
        "problemas": problemas,
        "ok": not problemas,
    }
