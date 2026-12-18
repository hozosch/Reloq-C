"""Central Catalan pronunciation, contrasts and native ECI speech checks."""
import argparse
import ctypes
import math
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (
    DICTIONARY, DirectEciEngine, EciIndex, EciText, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE,
)
from test_eci_german_clock_native import phonemes, render

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = {
    "0": "zero",
    "1": "u",
    "2": "dos",
    "3": "tres",
    "7": "set",
    "11": "onze",
    "12": "dotze",
    "13": "tretze",
    "14": "catorze",
    "15": "quinze",
    "16": "setze",
    "17": "disset",
    "18": "divuit",
    "19": "dinou",
    "20": "vint",
    "21": "vint-i-u",
    "22": "vint-i-dos",
    "29": "vint-i-nou",
    "30": "trenta",
    "31": "trenta-u",
    "32": "trenta-dos",
    "33": "trenta-tres",
    "32 persones": "trenta-dues persones",
    "45": "quaranta-cinc",
    "56": "cinquanta-sis",
    "67": "seixanta-set",
    "78": "setanta-vuit",
    "89": "vuitanta-nou",
    "90": "noranta",
    "99": "noranta-nou",
    "100": "cent",
    "101": "cent u",
    "200": "dos-cents",
    "222": "dos-cents vint-i-dos",
    "300": "tres-cents",
    "300 pàgines": "tres-centes pàgines",
    "330": "tres-cents trenta",
    "333": "tres-cents trenta-tres",
    "332 persones": "tres-centes trenta-dues persones",
    "999": "nou-cents noranta-nou",
    "1000": "mil",
    "2001": "dos mil u",
    "2026": "dos mil vint-i-sis",
    "21 anys": "vint-i-un anys",
    "21 persones": "vint-i-una persones",
    "22 dones": "vint-i-dues dones",
    "222 pàgines": "dues-centes vint-i-dues pàgines",
    "1.234.567": "un milió dos-cents trenta-quatre mil cinc-cents seixanta-set",
    "1 234 567": "un milió dos-cents trenta-quatre mil cinc-cents seixanta-set",
    "1.000.000.000": "mil milions",
    "1000000000000": "un bilió",
    "25%": "vint-i-cinc per cent",
    "1000000 €": "un milió d'euros",
    "23,45 €": "vint-i-tres euros i quaranta-cinc cèntims",
    "0,01 €": "un cèntim",
    "-42": "menys quaranta-dos",
    "3,14": "tres coma catorze",
    "0,05": "zero coma zero cinc",
    "2 kg": "dos quilograms",
    "23/04/2026": "vint-i-tres d'abril de dos mil vint-i-sis",
    "09:05": "nou i cinc",
    "10:30": "deu i trenta",
    "12:00": "dotze en punt",
    "1r": "primer",
    "2a": "segona",
    "5è": "cinquè",
    "001": "zero zero u",
    "L'11 de setembre": "l'onze de setembre",
    "1,5 €": "un euro i cinquanta cèntims",
    "1,25 kg": "u coma vint-i-cinc quilograms",
    "2,5 km": "dos coma cinc quilòmetres",
    "2.000.000 anys": "dos milions d'anys",
    "3.000.000 d'anys": "tres milions d'anys",
    "1000000 persones": "un milió de persones",
    "2.000.000 habitants": "dos milions d'habitants",
    "1.000.000,00 €": "un milió d'euros",
    "1.000.000 usuaris": "un milió d'usuaris",
    "21.000 anys": "vint-i-un mil anys",
    "29/02/2024": "vint-i-nou de febrer de dos mil vint-i-quatre",
    "2:02": "dues i dos",
    "101 persones": "cent una persones",
    "1.002.003.004": "mil dos milions tres mil quatre"
}
ABBREVIATIONS = {
    "Pàg. 22": "pàgina vint-i-dos",
    "El Dr. Martí": "El doctor Martí",
    "La Sra. Puig": "La senyora Puig"
}
PHONES = {
    "lluna": ".1Lu.0nA", "palla": ".1pa.0LA", "cavall": ".0kA.1baL",
    "any": ".1aN", "casa": ".1ka.0zA", "caixa": ".1ka.0SA",
    "català": ".0kA.0tA.1la", "plaça": ".1pla.0sA", "l'enllaç": ".0lAn.1Las",
    "col·legi": ".0ku.1Ke.0Zi", "l’aigua": ".1lay.0gwA", "raïm": ".0RA.1im",
    "aigua": ".1ay.0gwA", "reina": ".1Rey.0nA", "Lluís": ".0Lu.1is",
    "reunió": ".0RA.0u.1nyo", "reiniciar": ".0RA.0i.0ni.0si.1a",
    "aquesta": ".0A.1kE.0stA", "pàgines": ".1pa.0Zi.0nAs",
    "Girona": ".0Zi.1ro.0nA", "Tarragona": ".0tA.0RA.1go.0nA",
    "Barcelona": ".0bAr.0sA.1lo.0nA", "Que bé!": ".0kA", "anirem": ".0A.0ni.1rem",
    "hi ha": ".1ya", "N’hi ha dos": ".1nya",
    "21": ".1bin.0ti.1u", "22": ".1bin.0ti.1dos", "23": ".1bin.0ti.1trEs",
    "vint-i-una": ".1bin.0ti.1u.0nA", "vint-i-dues": ".1bin.0ti.1du.0As",
    "30": ".1trEn.0tA", "32": ".1trEn.0tA.1dos", "10:30": ".1trEn.0tA",
    "dos-cents": ".1do.1sens", "dues-centes": ".1du.0A.1sen.0tAs",
    "tres": ".1trEs", "tres-cents": ".0trA.1sens", "tres-centes": ".0trA.1sen.0tAs",
    "vaig": ".1baC", "fer-ho": ".1fer", "fer": ".1fe",
}
CHARACTERS = {
    "ç": "ce trencada", "ll": "ela ela", "è": "è amb accent greu",
    ".": "punt", " ": "espai", "b": "bé", "2": "dos", "·": "punt volat",
    "×": "signe de multiplicació", "\\": "barra inversa", "`": "accent greu",
}


def check_schwa_transitions(ca):
    """Catch the short, spurious drop of the second formant around 'i'."""
    ca.set_parameter(NATIVE_SPEED, 58)
    pcm, _ = render(ca, ["Girona i a Tarragona."])
    samples = array("h", pcm)
    # At 22050 Hz a 20 ms window spans 441 samples, i.e. 50 Hz per bin.
    # Measure the end of each schwa with a Hann window. Mixing a negative
    # transition flag into the vowel target caused two dips to ~850 Hz.
    for ms in (275, 385):
        center = round(22050 * ms / 1000)
        frame = [v * (1 - math.cos(math.tau * i / 440))
                 for i, v in enumerate(samples[center - 220:center + 221])]

        def power(bin_index):
            coeff = 2 * math.cos(math.tau * bin_index / 441)
            x = y = 0.0
            for sample in frame:
                x, y = sample + coeff * x - y, x
            return x*x + y*y - coeff*x*y

        low = sum(power(k) for k in range(15, 23))
        middle = sum(power(k) for k in range(25, 36))
        assert middle > 0.5 * low, (ms, middle, low)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=ROOT / "eci/libreloq_eci.so")
    library = parser.parse_args().library.resolve()
    ca = DirectEciEngine(library, dialect=0x140000, encoding="utf8", native_voice=True)
    es = DirectEciEngine(library, dialect=0x20000, encoding="utf8", native_voice=True)
    try:
        for engine in (ca, es):
            engine.set_parameter(PROCESS_TAGS, 1)
            engine.set_parameter(SAMPLE_RATE, 2)
        for word, spr in PHONES.items():
            actual = phonemes(ca, word)
            assert f"`[{spr}]" in actual, (word, actual)
        for text in ("hi havia", "hi haurà", "hi, ha", "hi han"):
            assert "[.1ya]" not in phonemes(ca, text), text
        for ordinary, joined in (("hi ha", "hi  ha"), ("dues centes", "dues-centes"),
                                 ("tres centes", "tres-centes"), ("vint i dos", "vint-i-dos")):
            assert render(ca, [ordinary]) == render(ca, [joined]), ordinary
        for text, ending in (("Com estàs?", "."), ("Que hi ets?", "."), ("Vindràs demà?", "?")):
            assert phonemes(ca, text).endswith(ending), text
        for digits, expanded in NUMBERS.items():
            assert phonemes(ca, digits) == phonemes(ca, expanded), digits
            assert render(ca, [digits]) == render(ca, [expanded]), digits
        for short, expanded in ABBREVIATIONS.items():
            assert render(ca, [short]) == render(ca, [expanded]), short
            ca.set_parameter(DICTIONARY, 1)
            assert render(ca, [short]) != render(ca, [expanded]), short
            ca.set_parameter(DICTIONARY, 0)
        pair = phonemes(ca, "La dona em dona la mà.")
        assert pair.index("[.1dO.0nA]") < pair.index("[.1do.0nA]"), pair
        for char, name in CHARACTERS.items():
            assert render(ca, [EciText(char, True)]) == render(ca, [name]), char
        for start, end in (("ca", "vall"), ("1.234", ".567,89 euros."), ("L’a", "igua."),
                           ("Hi ", "ha 21 persones."), ("dues-", "centes"), ("vint-i-", "dos")):
            pcm, marks = render(ca, [start, EciIndex(42), end, EciIndex(43)])
            assert pcm == render(ca, [start + end])[0], start
            assert [n for n, _ in marks] == [42, 43]
            assert 0 < marks[0][1] <= marks[-1][1] == len(pcm)
        assert render(ca, ["catala", "\u0300"]) == render(ca, ["català"])
        # An overlong run must never fall back to reading the SPR punctuation.
        long_word = phonemes(ca, "a" * 100)
        assert long_word.count("`[") == 4 and "ko.1mi.0La" not in long_word
        with TemporaryDirectory() as folder:
            (Path(folder) / "CATmain.dic").write_bytes(b"prova\tcasa\n")
            ca.set_dictionary_path(folder)
            assert render(ca, ["prova"]) == render(ca, ["casa"])
            ca.set_dictionary_path(None)
        assert render(ca, ["prova"]) != render(ca, ["casa"])
        check_schwa_transitions(ca)
        # Compare actual waveforms. The parent voice also calls its phone L.
        for rate in (1, 2, 6):
            for engine in (ca, es):
                engine.set_parameter(SAMPLE_RATE, rate)
            for speed in (50, 95):
                for engine in (ca, es):
                    engine.set_parameter(NATIVE_SPEED, speed)
                for phones in (("pa", "pA", "pe", "pE", "po", "pO"),
                               ("pa.0LA", "pa.0yA", "pa.0lA", "pa.0KA")):
                    waves = {render(ca, ["`[.1" + p + "]"])[0] for p in phones}
                    assert b"" not in waves and len(waves) == len(phones), (rate, speed, phones)
                for speech in ("`[.1Lu.0na]", "`[.1pa.0La]", "`[.0ka.1baL]"):
                    lateral, _ = render(ca, [speech])
                    parent, _ = render(es, [speech])
                    assert 0 < len(lateral) < len(parent), speech
                for plain, closed, opened in (("Girona", "Giróna", "Giròna"),
                                              ("Tarragona", "Tarragóna", "Tarragòna")):
                    assert render(ca, [plain]) == render(ca, [closed]) != render(ca, [opened])
                assert render(ca, ["30"]) == render(ca, ["trènta"]) != render(ca, ["trénta"])
        copy_voice = ca._dll.eciCopyVoice
        copy_voice.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
        copy_voice.restype = ctypes.c_int
        voices = set()
        for preset in range(1, 9):
            assert copy_voice(ca._handle, preset, 0)
            pcm, _ = render(ca, ["La lluna i vint-i-dues estrelles."])
            assert any(pcm)
            voices.add(pcm)
        assert len(voices) == 8
    finally:
        ca.close()
        es.close()
    print(f"Central Catalan passed {len(NUMBERS)} number and date pairs, "
          f"{len(PHONES)} pronunciations, {len(CHARACTERS)} character names, "
          "eight presets, questions, indexes, dictionary and acoustic contrasts at three rates and two speeds.")


if __name__ == "__main__":
    main()
