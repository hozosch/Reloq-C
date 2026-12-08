"""Stop a long, phrase-predicted utterance and verify exact next speech."""

import argparse
import hashlib
import threading
import time
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_SPEED,
                                PHRASE_PREDICTION, SAMPLE_RATE)

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = (
    (0x10001, "The reader handles a long sentence with many ordinary words"),
    (0x20000, "La voz lee una frase larga con muchas palabras normales"),
    (0x20001, "La voz lee una frase larga con muchas palabras normales"),
    (0x30000, "La voix lit une longue phrase avec de nombreux mots"),
    (0x30001, "La voix lit une longue phrase avec de nombreux mots"),
    (0x50000, "La voce legge una frase lunga con molte parole"),
    (0x70000, "A voz lê uma frase longa com muitas palavras"),
    (0x80000, "これは多くの言葉を含む長い文章です"),
    (0x90000, "Ääni lukee pitkän lauseen jossa on monta sanaa"),
    (0x60000, "这个长句包含许多普通的中文词语"),
    (0x60001, "這個長句包含許多普通的中文詞語"),
    (0xa0000, "이것은 많은 단어를 포함하는 긴 문장입니다"),
)


def capture(engine, text):
    digest = hashlib.sha256()
    samples = 0
    marks = []

    def pcm(data):
        nonlocal samples
        digest.update(data)
        samples += len(data) // 2

    assert engine.speak([text, EciIndex(7)], pcm, lambda n: marks.append((n, samples)))
    assert samples and marks == [(7, samples)]
    return digest.digest(), samples, marks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=ROOT / "eci/libreloq_eci.so")
    args = parser.parse_args()
    checks = 0
    for language, text in LANGUAGES:
        engine = DirectEciEngine(args.library.resolve(), dialect=language,
                                 encoding="utf8", native_voice=True)
        try:
            engine.set_parameter(NATIVE_SPEED, 75)
            engine.set_parameter(SAMPLE_RATE, 1)
            engine.set_parameter(PHRASE_PREDICTION, 1)
            expected = capture(engine, (text + " ") * 4 + ".")
            stopping = threading.Event()

            def stop():
                time.sleep(0.025)
                stopping.set()
                engine.cancel()

            worker = threading.Thread(target=stop)
            worker.start()
            try:
                completed = engine.speak([(text + " ") * 1024], lambda data: None,
                                         lambda index: None)
            finally:
                worker.join(timeout=10)
            assert not worker.is_alive() and stopping.is_set()
            assert not completed, f"{language:#x}: long speech finished before cancellation"
            assert capture(engine, (text + " ") * 4 + ".") == expected, (
                f"{language:#x}: cancellation changed the next PCM or indices"
            )
            checks += 1
        finally:
            engine.close()
    print(f"Phrase cancellation: {checks} language stop/recovery comparisons passed")


if __name__ == "__main__":
    main()
