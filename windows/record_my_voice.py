# Records your voice once so JARVIS obeys only you.
# Start it with "Record My Voice.bat". Read each sentence out loud when asked.
import sys
import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
import sherpa_onnx

BASE = Path(__file__).resolve().parent
MODEL = BASE / "models" / "speaker" / "campplus_en.onnx"
OUT = BASE / "owner_voice.npy"
RATE = 16000

SENTENCES = [
    "Hey Jarvis, what is the time now?",
    "Open YouTube and play my favourite song.",
    "ನಮಸ್ಕಾರ JARVIS, ಇವತ್ತು weather ಹೇಗಿದೆ?",
    "Send a message to my friend on Instagram.",
    "JARVIS, ನನಗೆ ಒಂದು ಹಾಡು play ಮಾಡು.",
    "Tell me something interesting about space.",
]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def record(seconds_max=7.0):
    """Record until you stop talking (or 7 seconds)."""
    frames, started, quiet = [], False, 0
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
        noise = np.median([np.sqrt(np.mean(mic.read(1280)[0][:, 0].astype(np.float64) ** 2))
                           for _ in range(6)])
        limit = max(150.0, noise * 2.5)
        for _ in range(int(seconds_max * RATE / 1280)):
            f = mic.read(1280)[0][:, 0].copy()
            frames.append(f)
            if np.sqrt(np.mean(f.astype(np.float64) ** 2)) > limit:
                started, quiet = True, 0
            else:
                quiet += 1
            if started and quiet > 15:
                break
    return np.concatenate(frames), started


def main():
    extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(MODEL), num_threads=2))

    print("=" * 60)
    print(" JARVIS - RECORD MY VOICE")
    print("=" * 60)
    print("Sit where you normally talk to JARVIS. Read each sentence")
    print("out loud in your normal voice after you see  >>> SPEAK NOW")
    print()
    input("Press Enter when you are ready...")

    prints = []
    for number, sentence in enumerate(SENTENCES, 1):
        while True:
            print(f"\n[{number}/{len(SENTENCES)}]  {sentence}")
            time.sleep(0.8)
            print(">>> SPEAK NOW")
            audio, heard = record()
            if not heard or len(audio) < RATE:
                print("I could not hear you. Let's try that one again.")
                continue
            stream = extractor.create_stream()
            stream.accept_waveform(RATE, audio.astype(np.float32) / 32768)
            stream.input_finished()
            e = np.array(extractor.compute(stream), dtype=np.float32)
            prints.append(e / np.linalg.norm(e))
            print("Got it.")
            break

    owner = np.mean(prints, axis=0)
    owner /= np.linalg.norm(owner)
    agree = min(float(owner @ p) for p in prints)
    np.save(OUT, owner)
    print()
    print("=" * 60)
    print(f"Done! Your voice print is saved (consistency {agree:.2f}).")
    print("Restart JARVIS: from now on it only obeys your voice.")
    print("Say 'guest mode on' to let everyone talk, 'guest mode off' to lock again.")
    print("=" * 60)


if __name__ == "__main__":
    main()
    input("\nPress Enter to close this window.")
