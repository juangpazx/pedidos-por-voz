"""Add a Spanish voice-over to docs/demo.mp4.

    python media/narrate.py
Each line starts at a fixed second of the video (when that tour step appears) and must end
before the next one; clips that run long are sped up slightly. Needs: pip install edge-tts, ffmpeg.
"""
import asyncio
import subprocess
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT.parent / "docs" / "demo.mp4"
VOICE = "es-ES-AlvaroNeural"
LINES = [  # (start second, end second, text)
    (0.3, 6.4, "Los bares piden por notas de voz de WhatsApp. Esto las convierte en pedidos, sin teclear nada."),
    (6.6, 15.0, "Bar Pepe manda un audio: tres cajas de coca, dos barriles de Cruzcampo, y lo de siempre de servilletas."),
    (15.3, 20.3, "Claude entiende cómo habla el bar, y lo cruza con el catálogo y los precios."),
    (20.5, 24.6, "El bar lo confirma con un toque."),
    (24.8, 28.1, "Y el stock se descuenta solo."),
    (28.3, 32.5, "El pedido entra en el camión de su zona."),
    (32.7, 38.6, "El almacén sabe qué cargar, y cada movimiento queda apuntado."),
    (38.8, 42.0, "Cada pedido sale con su albarán."),
    (42.2, 46.4, "Y te avisa de los bares que dejan de pedir."),
    (46.6, 51.1, "Con los números del dueño: lo que gana cada mes."),
    (51.4, 57.1, "Desde audio con ruido: las reglas aciertan un setenta y ocho por ciento. Claude, el cien."),
    (57.4, 61.6, "El código, las pruebas y la demo, en GitHub."),
]


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout)


async def main():
    tmp = ROOT / "voice"
    tmp.mkdir(exist_ok=True)
    inputs, filters = [], []
    for i, (start, end, text) in enumerate(LINES):
        clip = tmp / f"{i}.mp3"
        await edge_tts.Communicate(text, VOICE, rate="+8%").save(str(clip))
        speed = max(1.0, duration(clip) / (end - start))
        if speed > 1.25:
            print(f"line {i} too long ({speed:.2f}x): shorten it")
        inputs += ["-i", str(clip)]
        filters.append(f"[{i + 1}]atempo={speed:.3f},adelay={int(start * 1000)}:all=1[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(LINES)))
    filters.append(f"{mix}amix=inputs={len(LINES)}:normalize=0,apad[aud]")
    wav, out = tmp / "voice.wav", VIDEO.with_name("demo_voice.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", *inputs,
                    "-filter_complex", ";".join(filters), "-map", "[aud]", "-t", str(duration(VIDEO)), str(wav)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(VIDEO), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)], check=True)
    out.replace(VIDEO)
    print("ok", round(duration(VIDEO), 1), "s")


asyncio.run(main())
