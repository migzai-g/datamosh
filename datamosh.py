#!/usr/bin/env python3
"""Datamosh entre dois videos, na resolucao do video A, 30 fps. Requer ffmpeg."""
import argparse, json, re, subprocess, tempfile, wave
from pathlib import Path

FPS, RATE = 30, 48000
SPF = RATE // FPS * 4  # bytes de audio por quadro (s16 estereo)

p = argparse.ArgumentParser()
p.add_argument("a"); p.add_argument("b"); p.add_argument("saida")
p.add_argument("--bloom", type=int, default=30, help="repeticoes de um quadro de B")
p.add_argument("--ponto", type=float, default=30, help="onde fica o bloom em B (%%)")
p.add_argument("--eco", type=int, default=1, help="repete cada quadro de B")
p.add_argument("--q", type=int, default=2, help="1 = melhor, 31 = pior")
p.add_argument("--crf", type=int, default=15, help="qualidade final (menor = melhor)")
o = p.parse_args()

def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", *map(str, args)], check=True)

def probe(f, *args):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", *args, "-of", "json", f]))

v = probe(o.a, "-select_streams", "v:0", "-show_streams")["streams"][0]
W, H = v["width"], v["height"]
rot = next((d["rotation"] for d in v.get("side_data_list", []) if "rotation" in d), 0)
if abs(int(rot)) % 180 == 90:
    W, H = H, W
W, H = W // 2 * 2, H // 2 * 2

with tempfile.TemporaryDirectory(dir=Path(o.saida).resolve().parent) as tmp:
    tmp = Path(tmp)

    def prepara(src, nome):
        video, audio = tmp / f"{nome}.m4v", tmp / f"{nome}.pcm"
        vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,format=yuv420p"
        ff("-i", src, "-an", "-vf", vf, "-c:v", "mpeg4", "-q:v", o.q, "-bf", "0",
           "-strict", "-2", "-g", "1000000", "-sc_threshold", "1000000000", "-f", "m4v", video)
        data = video.read_bytes()
        pos = [m.start() for m in re.finditer(b"\x00\x00\x01\xb6", data)]
        frames = [data[i:j] for i, j in zip(pos, pos[1:] + [len(data)])]
        if probe(src, "-select_streams", "a", "-show_streams")["streams"]:
            ff("-i", src, "-vn", "-ac", "2", "-ar", RATE, "-f", "s16le", audio)
            som = audio.read_bytes()
        else:
            som = b""
        return data[:pos[0]], frames, som

    cab, fa, sa = prepara(o.a, "a")
    _, fb, sb = prepara(o.b, "b")

    # (quadro, audio, indice); os quadros-chave de B ficam de fora
    lista = [(f, sa, n) for n, f in enumerate(fa)]
    deltas = [(f, sb, n) for n, f in enumerate(fb) if f[4] >> 6 != 0]
    alvo = min(len(deltas) - 1, int(len(deltas) * o.ponto / 100))
    for i, d in enumerate(deltas):
        lista += [d] * (o.eco + (o.bloom if i == alvo else 0))

    with open(tmp / "mosh.m4v", "wb") as m, wave.open(str(tmp / "mosh.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
        m.write(cab)
        for quadro, som, n in lista:
            m.write(quadro)
            w.writeframes(som[n * SPF:(n + 1) * SPF].ljust(SPF, b"\x00"))

    ff("-framerate", FPS, "-f", "m4v", "-i", tmp / "mosh.m4v", "-i", tmp / "mosh.wav",
       "-c:v", "libx264", "-crf", o.crf, "-preset", "medium", "-pix_fmt", "yuv420p",
       "-fps_mode", "passthrough", "-c:a", "aac", "-b:a", "320k", o.saida)
    print(f"\n{o.saida}: {W}x{H}, {len(lista)} quadros")
