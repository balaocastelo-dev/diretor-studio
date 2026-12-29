"""Funções comuns da skill DIRETOR STUDIO (sem caminhos fixos, sem segredos)."""
import json
import os
import shutil
import subprocess
import sys

W, H, FPS = 1080, 1920, 30


def log(*a):
    print("[diretor-studio]", *a, flush=True)


def checar_ferramentas():
    faltando = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if faltando:
        sys.exit("ERRO: instale o ffmpeg (faltando: %s). Veja o README.md." % ", ".join(faltando))


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError("Comando falhou: %s\n%s" % (" ".join(map(str, cmd)), r.stderr[-3000:]))
    return r


def probe_dur(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ]).decode().strip()
    return float(out)


def ler_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def salvar_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _fc_list():
    if shutil.which("fc-list") is None:
        return []
    try:
        return subprocess.check_output(["fc-list", ":file"]).decode(errors="ignore").splitlines()
    except Exception:
        return []


def achar_fonte(negrito=True, caminho=None):
    """Acha uma fonte TTF com acentos (Linux, macOS, Windows). Use --fonte para forçar."""
    if caminho:
        if os.path.exists(caminho):
            return caminho
        raise RuntimeError("Fonte não encontrada: %s" % caminho)
    env = os.environ.get("DIRETOR_FONTE")
    if env and os.path.exists(env):
        return env
    win = os.environ.get("WINDIR", "C:\\Windows")
    if negrito:
        cands = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/noto/NotoSans-Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            os.path.join(win, "Fonts", "arialbd.ttf"),
            os.path.join(win, "Fonts", "segoeuib.ttf"),
        ]
    else:
        cands = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/Library/Fonts/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            os.path.join(win, "Fonts", "arial.ttf"),
        ]
    for p in cands:
        if os.path.exists(p):
            return p
    linhas = [l.split(":")[0].strip() for l in _fc_list()]
    pref = [l for l in linhas if l.lower().endswith((".ttf", ".otf")) and (("bold" in l.lower()) == negrito)]
    if pref:
        return pref[0]
    qualquer = [l for l in linhas if l.lower().endswith((".ttf", ".otf"))]
    if qualquer:
        return qualquer[0]
    raise RuntimeError("Nenhuma fonte TTF encontrada. Passe --fonte /caminho/fonte.ttf")


def hex_rgb(s, padrao=(255, 255, 255)):
    if not s:
        return padrao
    s = s.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return padrao
