"""Central Catalan pronunciation, contrasts and native ECI speech checks."""
import argparse
import ctypes
import math
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (
    DICTIONARY, DirectEciEngine, EciIndex, EciText, NATIVE_INFLECTION, NATIVE_SPEED,
    PROCESS_TAGS, PUNCTUATION, REPEAT_COUNTS, SAMPLE_RATE,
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
    "30": "trenta",
    "32 persones": "trenta-dues persones",
    "90": "noranta",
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
    "1%": "un per cent",
    "25%": "vint-i-cinc per cent",
    "34 %": "trenta-quatre per cent",
    "51%": "cinquanta-un per cent",
    "100%": "cent per cent",
    "0,5%": "zero coma cinc per cent",
    "A les 11.": "A les onze.",
    "A les 10:30.": "A les deu i trenta.",
    "51 persones": "cinquanta-una persones",
    "51 anys": "cinquanta-un anys",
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
TENS = ("vint-i-", "trenta-", "quaranta-", "cinquanta-", "seixanta-",
        "setanta-", "vuitanta-", "noranta-")
UNITS = ("u", "dos", "tres", "quatre", "cinc", "sis", "set", "vuit", "nou")
for decade, stem in enumerate(TENS, 2):
    for unit, name in enumerate(UNITS, 1):
        NUMBERS[str(10 * decade + unit)] = stem + name

ABBREVIATIONS = {
    "Pàg. 22": "pàgina vint-i-dos",
    "El Dr. Martí": "El doctor Martí",
    "La Sra. Puig": "La senyora Puig"
}
PHONES = {
    "La lluna i la pruna.": ".0lA.1Lu.0nAy", "Anem a Tarragona.": ".0A.0tA.0RA.1go.0nA",
    "Girona i a Tarragona.": ".0yA.0tA.0RA.1go.0nA", "Ell i ella.": ".1ye.0LA",
    "Hola nois i noies.": ".0i.1nO.0yAs", "Gats i gossos.": ".0i.1go.0sus",
    "pa i vi": ".1pay", "i ara": ".1ya.0rA", "ni carn ni peix": ".0ni.1karn",
    "si cal": ".0si.1kal", "sí": ".1si", "què": ".1kE", "pa o vi": ".0O.1bi",
    "Sí O no?": ".0O.1no", "O bé": ".0O.1be", "ò": ".1O", "ó": ".1o",
    "Vols un dia amb pa o sense pa?": ".0O.0sen.0sA.1pa",
    "Anem a la piscina o a la platja?": ".0O.0A.0lA.1plad.0ZA",
    "sense pa": ".0sen.0sA.1pa", "amb pa o sense?": ".0O.1sen.0sA",
    "sense amics": ".0sen.0sA.1miks", "sense aigua": ".0sen.0sA.1ay.0gwA",
    "i": ".1i", "a": ".1a", "o": ".1o", "I si no?": ".0i.0si.1no",
    "a casa": ".0A.1ka.0zA", "amb tu": ".0Am.1tu", "en tu": ".0An.1tu",
    "de casa": ".0dA.1ka.0zA", "per tu": ".0pAr.1tu", "per a tu": ".0pA.0rA.1tu",
    "al parc": ".0Al.1park", "als fills": ".0Als.1fiLs", "del parc": ".0dAl.1park",
    "dels fills": ".0dAls.1fiLs", "pel parc": ".0pAl.1park", "pels fills": ".0pAls.1fiLs",
    "com a casa": ".1kOm", "cap a casa": ".1kap", "des de casa": ".1dez",
    "fins a casa": ".1finz", "tot i que sí": ".0i.0kA.1si", "encara que sí": ".0kA.1si",
    "sinó": ".0si.1no", "però": ".0pA.1rO", "perquè": ".0pAr.1kE",
    "doncs": ".1dOHs", "mentre": ".1men.0trA", "quan": ".1kwaH",
    "sobre": ".1so.0brA", "sota": ".1so.0tA", "entre": ".1en.0trA",
    "envers": ".0Am.1bErs", "sense": ".1sen.0sA", "segons": ".0sA.1gons",
    "malgrat": ".0mAl.1grat", "contra": ".1kOn.0trA", "durant": ".0du.1raH",
    "Guillem": ".0gi.1LEm", "Guilem": ".0gi.1lem",
    "noi": ".1nOy", "nois": ".1nOys", "noia": ".1nO.0yA", "noies": ".1nO.0yAs",
    "heroi": ".0A.1rOy", "herois": ".0A.1rOys", "combois": ".0kum.1bOys",
    "xirois": ".0Si.1rOys", "nóis": ".1noys", "heroïna": ".0A.0ru.1i.0nA",
    "boira": ".1bOy.0rA", "aire": ".1ay.0rA", "agrairé": ".0A.0grA.0i.1re",
    "lluna": ".1Lu.0nA", "palla": ".1pa.0LA", "cavall": ".0kA.1baL",
    "any": ".1aN", "casa": ".1ka.0zA", "caixa": ".1ka.0SA",
    "català": ".0kA.0tA.1la", "plaça": ".1pla.0sA", "l'enllaç": ".0lAn.1Las",
    "col·legi": ".0ku.1lE.0Zi", "col·legis": ".0ku.1lE.0Zis",
    "novel·la": ".0nu.1bE.0lA", "il·lusió": ".0i.0lu.1zyo",
    "paral·lel": ".0pA.0rA.1lEl", "sol·licitud": ".0su.0li.0si.1tut",
    "intel·ligència": ".0in.0tA.0li.1ZEn.0syA",
    "oficial": ".0u.0fi.1syal", "oficials": ".0u.0fi.1syals",
    "socials": ".0su.1syals", "especials": ".0A.0spA.1syals",
    "comercials": ".0ku.0mAr.1syals", "artificial": ".0Ar.0ti.0fi.1syal",
    "oficialment": ".0u.0fi.1syal.1meH", "especialitzats": ".0A.0spA.0syA.0lid.1zats",
    "les escoles oficials d'idiomes": ".0u.0fi.1syalz",
    "el col·legi electoral": ".0Al.0ku.1lE.0Zi",
    "oficina": ".0u.0fi.1si.0nA", "policia": ".0pu.0li.1si.0A",
    "l’aigua": ".1lay.0gwA", "raïm": ".0RA.1im",
    "aigua": ".1ay.0gwA", "reina": ".1Rey.0nA", "Lluís": ".0Lu.1is",
    "reunió": ".0RA.0u.1nyo", "reiniciar": ".0RA.0i.0ni.0si.1a",
    "aquesta": ".0A.1kE.0stA", "pàgines": ".1pa.0Zi.0nAs",
    "Girona": ".0Zi.1ro.0nA", "Tarragona": ".0tA.0RA.1go.0nA",
    "Barcelona": ".0bAr.0sA.1lo.0nA", "Que bé!": ".0kA.1be", "anirem": ".0A.0ni.1rem",
    "hi ha": ".1ya", "N’hi ha dos": ".1nya",
    "vint-i-una": ".0bin.0ti.1u.0nA", "vint-i-dues": ".0bin.0ti.1du.0As",
    "30": ".1trEn.0tA", "32": ".0trEn.0tA.1dos", "10:30": ".0i.1trEn.0tA",
    "dos-cents": ".1do.1sens", "dues-centes": ".1du.0A.1sen.0tAs",
    "tres": ".1trEs", "tres-cents": ".0trA.1sens", "tres-centes": ".0trA.1sen.0tAs",
    "vaig": ".1baC", "fer-ho": ".1fe.0ru", "fer": ".1fe",
    "anar-hi": ".0A.1na.0ri", "d'anar-hi": ".0dA.1na.0ri", "anar": ".0A.1na",
    "tornar-hi": ".0tur.1na.0ri", "dir-ho": ".1di.0ru", "dir-li": ".1dir",
    "bueno": ".1bwE.0nu", "jo": ".1ZO", "ja": ".1Za", "que jo": ".0kA.1ZO",
    "joc": ".1ZOk", "digital": ".0di.0Zi.1tal", "pluja": ".1plu.0ZA",
    "estem": ".0A.1stEm", "deixem": ".0dA.1SEm", "parlem": ".0pAr.1lEm",
    "tem": ".1tem", "extrem": ".0Ak.1strem", "estém": ".0A.1stem",
    "feina": ".1fEy.0nA", "feines": ".1fEy.0nAs", "feta": ".1fe.0tA",
    "miqueta": ".0mi.1kE.0tA", "miquetes": ".0mi.1kE.0tAs",
    "Fes la teva pregunta.": ".0lA.1te.0bA",
    "aquí estem": ".0A.1stEm", "i ja està": ".0i.0ZA.1sta", "ja estic": ".0ZA.1stik",
    "I AQUÍ   ESTEM parlant": ".0A.1stEm", "ja estem": ".0ZA.1stEm",
    "una miqueta això": ".1SO", "que ara": ".1ka.0rA", "que és": ".1kes",
    "aquí ho deixem": ".0A.1kiw", "no ho sé": ".1now", "cotxe": ".1ko.0CA",
}
CHARACTERS = {
    "X": "ics", "v": "ve baixa", "w": "ve doble", "Y": "i grega", "Z": "zeta",
    "e\u0301": "é amb accent agut", "Ö": "o amb dièresi", "u\u0308": "u amb dièresi",
    "ñ": "ena amb titlla", "Ø": "o barrada", "ß": "essa doble alemanya", "æ": "lligadura a e",
    "œ": "lligadura o e", "ý": "i grega amb accent agut", "ÿ": "i grega amb dièresi",
    "Ł": "ela barrada", "ń": "ena accent agut", "č": "cé hàtxec", "\u0308": "dièresi",
    "«": "obre cometes baixes", "»": "tanca cometes baixes", "…": "punts suspensius",
    "&": "i comercial", "@": "arrova", "!": "exclamació", "?": "interrogant", "#": "coixinet",
    "¼": "un quart", "½": "un mig", "¾": "tres quarts", "²": "superíndex dos",
    "ŀ": "ela punt volat", "Ŀ": "ela punt volat", "l·l": "ela punt volat ela",
    "%": "per cent", "ç": "ce trencada", "ll": "ela ela", "è": "è amb accent greu",
    ".": "punt", " ": "espai", "b": "bé", "2": "dos", "·": "punt volat",
    "[": "obre claudàtor", "]": "tanca claudàtor", "_": "guió baix",
    "£": "lliura", "©": "drets d’autor", "™": "marca comercial", "•": "punt de llista",
    "×": "signe de multiplicació", "\\": "barra inversa", "`": "accent greu",
}


def band_power(samples, ms, bins):
    # At 22050 Hz a 20 ms window spans 441 samples, i.e. 50 Hz per bin.
    center = round(22050 * ms / 1000)
    frame = [v * (1 - math.cos(math.tau * i / 440))
             for i, v in enumerate(samples[center - 220:center + 221])]

    def power(bin_index):
        coeff = 2 * math.cos(math.tau * bin_index / 441)
        x = y = 0.0
        for sample in frame:
            x, y = sample + coeff * x - y, x
        return x*x + y*y - coeff*x*y

    return sum(power(k) for k in bins)


def pitch(samples, ms):
    """Estimate F0 by normalized autocorrelation in a voiced 30 ms window."""
    center = round(22050 * ms / 1000)
    frame = samples[center - 330:center + 331]

    def correlation(lag):
        a, b = frame[:-lag], frame[lag:]
        energy = sum(x*x for x in a) * sum(y*y for y in b)
        return sum(x*y for x, y in zip(a, b)) / math.sqrt(energy) if energy else 0

    lag = max(range(122, 262), key=correlation)
    assert correlation(lag) > 0.5, (ms, lag)
    return 22050 / lag


def check_character_context(ca):
    def speech(text):
        return render(ca, [text])[0]

    for tags in (0, 1):
        ca.set_parameter(PROCESS_TAGS, tags)
        for level in (0, 4):
            ca.set_parameter(PUNCTUATION, level)
            expected = speech("Kopfgrösse: 50")
            phones = phonemes(ca, "Kopfgröße: 50")
            assert phones == phonemes(ca, "Kopfgrösse: 50"), phones
            assert "[.0kupf.1gro.0sA]" in phones and ": " in phones and "[.0siH.1kwan.0tA]" in phones
            assert ("[.1puns]" in phones) == (level == 4), phones
            for text in ("Kopfgröße: 50", "KOPFGRÖẞE: 50"):
                assert expected and speech(text) == expected, text
            for split in (7, 8):
                label = "Kopfgröße: 50"
                audio, marks = render(ca, [label[:split], EciIndex(33), label[split:], EciIndex(88)])
                assert audio == expected and [i for i, _ in marks] == [33, 88]
                assert 0 < marks[0][1] <= marks[-1][1] == len(audio)
            if not tags:
                for literal in ("`[.1a]", "`[.1kopf.0gru]", "`vh50", "`ts2"):
                    assert speech(literal) == speech(EciText(literal, True)), literal
    ca.set_parameter(PUNCTUATION, 0)
    for symbol in ("*", "_", "$", "[", "]", "£", "©", "\\"):
        assert speech("pa" + symbol + "sol") == speech("pa " + symbol + " sol"), symbol
    assert speech("123-456") == speech("123 -456")
    # Commands at a word boundary still work. Explicit spelling and
    # rejected phonetic input must go through the Catalan character path.
    for command in ("`[.1a]", "`p20", "`ts2 abc `ts0"):
        assert speech("pa" + command + "sol") == speech("pa " + command + " sol"), command
    assert speech("`[.1a]") == speech("a") != speech(EciText("`[.1a]", True))
    assert speech("`ts2 `[.1a] `ts0") == speech(EciText("`[.1a]", True))
    for malformed in ("`[foo]", "`[.1a", "`[.1ñ]", "`1"):
        assert speech(malformed) == speech(EciText(malformed, True)), malformed


def check_transitions(ca):
    """Windows refer to the default preset at 22.05 kHz and native speed 58."""
    ca.set_parameter(NATIVE_SPEED, 58)
    # In la teva both weak a's need more energy around 550-650 Hz
    # than a closed e. Check each nucleus, including the intervening e.
    samples = array("h", render(ca, ["Fes la teva pregunta."])[0])
    for ms, schwa in ((310, True), (450, False), (570, True)):
        low = band_power(samples, ms, range(8, 11))
        high = band_power(samples, ms, range(11, 14))
        assert (high > 0.75 * low) == schwa, (ms, high, low)

    samples = array("h", render(ca, ["Girona i a Tarragona."])[0])
    # Measure each schwa either side of the glide. Mixing a negative
    # transition flag into the vowel target caused two dips to ~850 Hz.
    for ms in (255, 350):
        low = band_power(samples, ms, range(15, 23))
        middle = band_power(samples, ms, range(25, 36))
        assert middle > 0.5 * low, (ms, middle, low)

    # At the lateral release in Guillem, F2 should rise above that of l.
    # Hold the following vowel constant so open e cannot mask a regression.
    for text, palatal in (("Guillem.", True), ("Guilèm.", False)):
        samples = array("h", render(ca, [text])[0])
        low = band_power(samples, 145, range(29, 36))
        high = band_power(samples, 145, range(36, 43))
        assert (high > low) == palatal, (text, high, low)

    # The short ll released into schwa at the same time as the glide in
    # paia. At 170 ms only palla should still have a strong palatal F2.
    for text in ("palla", "paia", "pala"):
        samples = array("h", render(ca, [text])[0])
        low = band_power(samples, 170, range(29, 36))
        high = band_power(samples, 170, range(36, 43))
        if text == "palla":
            assert high > 4 * low, (text, high, low)
        else:
            assert high < low, (text, high, low)

    # Check /ʎ/ at word onset, between vowels and at word end. With /l/'s
    # fourth formant near /u/, the upper band was 5-9 dB above F2.
    # Limit it to 3 dB above F2, without losing the palatal cue tested above.
    for text, ms in (("lluna", 43), ("fulla", 223), ("ull", 154)):
        samples = array("h", render(ca, [text])[0])
        palatal = band_power(samples, ms, range(29, 45))
        upper = band_power(samples, ms, range(48, 86))
        assert 0 < upper < 2 * palatal, (text, ms, upper, palatal)

    # In caixa, F2 rises before the frication. At 210 ms the noise
    # should still dominate, with the final schwa audible by 260 ms.
    samples = array("h", render(ca, ["Caixa."])[0])
    assert band_power(samples, 120, range(36, 43)) > band_power(samples, 120, range(29, 36))
    for ms, frication in ((210, True), (260, False)):
        high = band_power(samples, ms, range(50, 90))
        low = band_power(samples, ms, range(4, 44))
        assert (high > low) == frication, (ms, high, low)

    # Two primary accents caused a rise to ~147 Hz at the join in 51.
    samples = array("h", render(ca, ["51."])[0])
    first, join = pitch(samples, 265), pitch(samples, 420)
    assert join < 1.08 * first and join < 125, (first, join)


def check_intonation(ca):
    """Compare F0 within each utterance at 22.05 kHz, default voice, speed 58."""
    ca.set_parameter(NATIVE_SPEED, 58)

    def contour(text, *times):
        samples = array("h", render(ca, [text])[0])
        return [pitch(samples, t) for t in times]

    # A short answer peaks on -ri- and falls on -nes.
    start, peak, end = contour("Mandarines.", 110, 265, 380)
    assert peak > 1.04 * start and end < start, (start, peak, end)

    # The second accent is lower, but the valley between accents stays
    # well above the end of the phrase.
    first, valley, second, end = contour("La Maria menja mandarines.", 335, 445, 575, 950)
    assert first > second > valley > 1.12 * end, (first, valley, second, end)

    early, low, end = contour("Teniu mandarines?", 340, 500, 630)
    assert end > early > 1.12 * low, (early, low, end)
    # In a choice question the voice comes down through o. Check
    # the last vowel of piscina, the conjunction and the a of platja.
    pool, conjunction, beach = contour("Anem a la piscina o a la platja?", 680, 745, 1050)
    assert pool > conjunction > 1.1 * beach, (pool, conjunction, beach)
    for text, rise in (("L'heu llogada?", True), ("Que l'heu llogada?", False)):
        start, end = contour(text, 165, 475)
        assert (end > start) == rise, (text, start, end)

    # Pitch targets must scale with the user's inflection setting.
    saved = ca._dll.eciGetParam(ca._handle, NATIVE_INFLECTION)
    try:
        ca.set_parameter(NATIVE_INFLECTION, 0)
        flat = contour("Teniu mandarines?", 340, 500, 630)
        assert max(flat) < 1.04 * min(flat), flat
    finally:
        ca.set_parameter(NATIVE_INFLECTION, saved)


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
        for text in ("La lluna, i la pruna.", "La lluna `0 i la pruna.",
                     "La lluna i `0 la pruna.", "La lluna i.", "La lluna í la pruna."):
            assert ".0nAy" not in phonemes(ca, text), text
        for separator in (", ", " `0 "):
            assert "[.1sen.0sA]" in phonemes(ca, "sense" + separator + "pa")
            assert "[.0A.1stEm]" in phonemes(ca, "aquí" + separator + "estem")
            assert "[.1Za]" in phonemes(ca, "ja" + separator + "està")
            assert "[.0u]" in phonemes(ca, "aquí" + separator + "ho deixem")
            assert "[.1a.0rA]" in phonemes(ca, "que" + separator + "ara")
        for text, retained in (("aquí ens quedem", ".0An"), ("què ara", "[.1kE]"),
                               ("que aquí", ".0kA.0A"), ("aquí ho `0 deixem", "[.0u]"),
                               ("fer-hora", "[.1fe]"), ("aquí estém", "[.0A.1stem]")):
            assert retained in phonemes(ca, text), text
        for text, spoken in (("La lluna i la pruna.", "`[.0lA.1Lu.0nAy] `[.0lA.1pru.0nA]."),
                             ("Anem a Tarragona.", "`[.0A.1nEm] `[.0A.0tA.0RA.1go.0nA]."),
                             ("Hola nois i noies.", "Hola nòis i nòies."),
                             ("Herois i combois.", "Heròis i combòis.")):
            assert render(ca, [text]) == render(ca, [spoken]), text
        # Dotted and compatibility spellings keep the same dictionary key.
        for spelling in ("COL·LEGI", "coŀlegi", "COĿLEGI"):
            assert phonemes(ca, spelling) == phonemes(ca, "col·legi"), spelling
            assert render(ca, [spelling]) == render(ca, ["col·legi"]), spelling
        for dotted, simple in (("col·legi", "colègi"), ("il·lusió", "ilusió"),
                               ("tranquil·la", "tranquila"), ("paral·lel", "paralel"),
                               ("pel·lícula", "película"), ("novel·la", "novèla")):
            assert render(ca, [dotted]) == render(ca, [simple]), dotted
        assert render(ca, ["·"]) == render(ca, ["punt volat"])
        assert render(ca, ["oficials"]) == render(ca, ["`[.0u.0fi.1syals]"])
        for text in ("hi havia", "hi haurà", "hi, ha", "hi han"):
            assert "[.1ya]" not in phonemes(ca, text), text
        for ordinary, joined in (("hi ha", "hi  ha"), ("dues centes", "dues-centes"),
                                 ("tres centes", "tres-centes"), ("vint i dos", "vint-i-dos")):
            assert render(ca, [ordinary]) == render(ca, [joined]), ordinary
        for text, ending in (("Com estàs?", "."), ("Que hi ets?", "."), ("Vindràs demà?", "?"),
                             ("Vols un dia amb pa o sense pa?", "."), ("O vols anar-hi?", "?"),
                             ("Pa o vi? Vols pa?", "?"), ("2 o 3?", ".")):
            assert phonemes(ca, text).endswith(ending), text
        for digits, expanded in NUMBERS.items():
            actual = phonemes(ca, digits)
            assert actual == phonemes(ca, expanded), (digits, actual)
            if digits.isdigit() and 20 < int(digits) < 100 and int(digits) % 10:
                assert actual.count("`[") == actual.count(".1") == 1, (digits, actual)
            assert render(ca, [digits]) == render(ca, [expanded]), digits
        for short, expanded in ABBREVIATIONS.items():
            assert render(ca, [short]) == render(ca, [expanded]), short
            ca.set_parameter(DICTIONARY, 1)
            assert render(ca, [short]) != render(ca, [expanded]), short
            ca.set_parameter(DICTIONARY, 0)
        pair = phonemes(ca, "La dona em dona la mà.")
        assert pair.index("[.0lA.1dO.0nA]") < pair.index("[.0Am.1do.0nA]"), pair
        check_character_context(ca)
        for char, name in CHARACTERS.items():
            assert render(ca, [EciText(char, True)]) == render(ca, [name]), char
        for char in ("%", "&", "@", "#", "·", "«", "»", "!", "?", "…"):
            named = render(ca, [CHARACTERS[char]])
            ca.set_parameter(PUNCTUATION, 4)
            assert render(ca, [char]) == named, char
            ca.set_parameter(PUNCTUATION, 0)
        for char in ("%", "&", "#"):
            named = render(ca, ["2 " + CHARACTERS[char]])
            ca.set_parameter(REPEAT_COUNTS, 1)
            assert render(ca, [char * 2]) == named, char
            ca.set_parameter(REPEAT_COUNTS, 0)
        for start, end in (("ca", "vall"), ("1.234", ".567,89 euros."), ("L’a", "igua."),
                           ("col", "·legi"), ("col·", "legi"), ("coŀ", "legi"),
                           ("escoles ofici", "als"), ("Hi ", "ha 21 persones."), ("dues-", "centes"), ("vint-i-", "dos"),
                           ("La lluna ", "i la pruna."), ("La lluna i ", "la pruna."),
                           ("Anem a ", "Tarragona."), ("Girona i ", "a Tarragona."),
                           ("A les ", "10:30."), ("El ", "Dr. Martí"), ("5", "1%"),
                           ("aquí ", "estem"), ("aquí h", "o deixem"), ("que ", "ara"),
                           ("amb pa o ", "sense pa?"), ("amb pa o sense ", "pa?"),
                           ("Anem a la piscina o a ", "la platja?"),
                           ("I ja ", "està."), ("d’anar-", "hi"), ("fer-", "ho")):
            pcm, marks = render(ca, [start, EciIndex(42), end, EciIndex(43)])
            assert pcm == render(ca, [start + end])[0], start
            assert [n for n, _ in marks] == [42, 43]
            assert 0 < marks[0][1] <= marks[-1][1] == len(pcm)
        assert render(ca, ["catala", "\u0300"]) == render(ca, ["català"])
        # An overlong run must never fall back to reading the SPR punctuation.
        long_word = phonemes(ca, "a" * 100)
        assert long_word.count("`[") == 4 and "ko.1mi.0La" not in long_word
        with TemporaryDirectory() as folder:
            (Path(folder) / "CATmain.dic").write_bytes(
                b"prova\tcasa\ni\tamb\ncol\xb7legi\tcasa\nho\tcasa\nhi\tcasa\nestem\tcasa\n")
            ca.set_dictionary_path(folder)
            assert render(ca, ["Kopfgröße: 50"]) == render(ca, ["Kopfgrösse: 50"])
            assert render(ca, ["prova"]) == render(ca, ["casa"])
            assert ".0nAy" not in phonemes(ca, "La lluna i la pruna.")
            for text in ("aquí ho deixem", "anar-hi", "fer-ho", "aquí estem", "ja estem"):
                assert "[.1ka.0zA]" in phonemes(ca, text), text
            assert render(ca, ["coŀlegi"]) == render(ca, ["casa"]) != render(ca, ["colegi"])
            ca.set_dictionary_path(None)
        assert render(ca, ["prova"]) != render(ca, ["casa"])
        check_transitions(ca)
        check_intonation(ca)
        # Compare actual waveforms. The parent voice also calls its phone L.
        for rate in (1, 2, 6):
            for engine in (ca, es):
                engine.set_parameter(SAMPLE_RATE, rate)
            for speed in (50, 95):
                for engine in (ca, es):
                    engine.set_parameter(NATIVE_SPEED, speed)
                for phones in (("pa", "pA", "pe", "pE", "po", "pO"),
                               ("pa.0LA", "pa.0yA", "pa.0lA")):
                    waves = {render(ca, ["`[.1" + p + "]"])[0] for p in phones}
                    assert b"" not in waves and len(waves) == len(phones), (rate, speed, phones)
                assert render(ca, ["vil·la"]) == render(ca, ["vila"]) != render(ca, ["villa"])
                for written, spoken in (("anar-hi", "anari"), ("hem d'anar-hi, no?", "hem d'anari, no?"),
                                        ("fer-ho", "feru"), ("i ja està", "`[.0i.0ZA.1sta]"),
                                        ("jo", "`[.1ZO]"), ("ja", "`[.1Za]"),
                                        ("o sense pa", "`[.0O.0sen.0sA.1pa]"),
                                        ("o a la platja", "`[.0O.0A.0lA.1plad.0ZA]"),
                                        ("aquí estem", "`[.0A.1ki] `[.0A.1stEm]")):
                    assert render(ca, [written]) == render(ca, [spoken]), (rate, speed, written)
                assert render(ca, ["ja"]) != render(ca, ["hi ha"])
                # The lateral demo used the full Castilian L timing. Match
                # that timing in all positions while keeping distinct sounds.
                for speech in ("`[.1Lu.0na]", "`[.1pa.0La]", "`[.0ka.1baL]", "`[.1a.0La]"):
                    lateral, _ = render(ca, [speech])
                    parent, _ = render(es, [speech])
                    assert len(lateral) == len(parent) and lateral != parent, (speech, rate, speed)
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
          "eight presets, intonation, questions, indexes, dictionary and acoustic contrasts at three rates and two speeds.")


if __name__ == "__main__":
    main()
