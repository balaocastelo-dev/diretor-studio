"""Narração pt-BR com edge-tts (gratuito, sem chave) e linha do tempo das cenas."""
import asyncio
import os
import subprocess

from ds_comum import log, probe_dur, run, salvar_json

GAP = 0.22
INICIO = 0.20


async def _gerar(texto, mp3, voz, taxa):
    import edge_tts
    for tentativa in range(5):
        try:
            await edge_tts.Communicate(texto, voz, rate=taxa).save(mp3)
            if os.path.exists(mp3) and os.path.getsize(mp3) > 500:
                return
        except Exception as e:  # rede instável
            log(f"TTS tentativa {tentativa + 1} falhou: {e}")
        await asyncio.sleep(1.5 * (tentativa + 1))
    raise RuntimeError(f"Falha ao gerar narração para: {texto[:60]}")


def _aparar(mp3, wav):
    run([
        "ffmpeg", "-y", "-v", "error", "-i", mp3,
        "-af", "silenceremove=start_periods=1:start_threshold=-45dB:detection=peak,areverse,"
               "silenceremove=start_periods=1:start_threshold=-45dB:detection=peak,areverse",
        "-ar", "48000", "-ac", "1", wav,
    ])


def gerar_narracao(projeto, pasta, voz="pt-BR-AntonioNeural", taxa="+8%"):
    tts_dir = os.path.join(pasta, "tts")
    os.makedirs(tts_dir, exist_ok=True)
    itens = list(projeto["cenas"]) + [projeto["cta"]]
    segmentos = []
    t = INICIO
    for item in itens:
        fala = (item.get("fala_tts") or item.get("narracao") or "").strip()
        seg = {"id": item["id"], "tipo": item["tipo"], "texto": item.get("narracao", ""),
               "legendas": item.get("legendas", []), "wav": None, "dur": 0.0}
        if fala:
            mp3 = os.path.join(tts_dir, item["id"] + ".mp3")
            wav = os.path.join(tts_dir, item["id"] + ".wav")
            asyncio.run(_gerar(fala, mp3, voz, taxa))
            _aparar(mp3, wav)
            seg["wav"] = wav
            seg["dur"] = round(probe_dur(wav), 3)
        seg["start"] = round(t, 3)
        seg["end"] = round(t + seg["dur"], 3)
        segmentos.append(seg)
        t = seg["end"] + GAP
        log(f"narração {item['id']}: {seg['dur']:.2f}s")
    fim_voz = segmentos[-1]["end"] if segmentos[-1]["dur"] else segmentos[-1]["start"]
    tl = {"voz": voz, "taxa": taxa, "segmentos": segmentos, "fim_voz": round(fim_voz, 3)}
    salvar_json(os.path.join(tts_dir, "timeline.json"), tl)
    return tl


def ajustar_velocidade(tl, fator, pasta):
    """Acelera/desacelera a narração (atempo) para caber na duração pedida."""
    if abs(fator - 1.0) < 0.005:
        return tl
    tts_dir = os.path.join(pasta, "tts")
    t = INICIO
    for seg in tl["segmentos"]:
        if seg["wav"]:
            novo = os.path.join(tts_dir, seg["id"] + "_aj.wav")
            run(["ffmpeg", "-y", "-v", "error", "-i", seg["wav"], "-af", f"atempo={fator:.4f}", novo])
            seg["wav"] = novo
            seg["dur"] = round(probe_dur(novo), 3)
        seg["start"] = round(t, 3)
        seg["end"] = round(t + seg["dur"], 3)
        t = seg["end"] + GAP
    ult = tl["segmentos"][-1]
    tl["fim_voz"] = round(ult["end"] if ult["dur"] else ult["start"], 3)
    tl["fator_velocidade"] = round(fator, 4)
    salvar_json(os.path.join(tts_dir, "timeline.json"), tl)
    return tl
