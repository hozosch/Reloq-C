"""Listening-test fixtures for the 3.0 transition. No stored speech or reference phoneme data."""
import argparse
import re
from array import array
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from test_eci_decimal_ranges import (DirectEciEngine, EciIndex, NATIVE_SPEED,
                                     PROCESS_TAGS, SAMPLE_RATE, render_limited)
from _reloq_eci_direct import (CAMEL_CASE, CAMEL_IGNORE_DICTIONARY, EciText, GENDER, HEAD_SIZE, NATIVE_VOLUME, NUMBER_READING,
                               ORIGINAL_ACOUSTIC_CLOCK, ORIGINAL_QUESTIONS,
                               PUNCTUATION, PUNCTUATION_BASE)
from test_eci_german_clock_native import phonemes
from test_eci_german_overlay_case import lexicon

GERMAN = (
    ("Schieberegler für die ", "Leserichtung."),
    ("Das Gras wächst, ", "bis es hoch genug ist."),
    ("Die Braillezeile zeigt ", "„iPhone“ und „Windows“ an."),
    ("Die Aussprache des ", "Abkürzungswörterbuchs."),
    ("Fünfundachtzig, sechsundachtzig ", "und zweiundneunzig."),
    ("Heute um 08:05:03 Uhr ", "geht es weiter."),
    ("Der Bildschirmleser liest ", "den nächsten Absatz vor."),
    ("Satzende. ", "Komma, Doppelpunkt: Frage?"),
    ("Überprüfen Sie die ", "Sprachausgabeeinstellungen."),
    ("Ich wechsle die Sprache ", "und lese weiter."),
    ("Das Gerät samt ", "Touchpad ist da."),
    ("Samt, samtig ", "und Samtstoff."),
    ("Touch und Tatsch, ", "Cup und Weltcup."),
    ("Sprachauswahl und Suchauswahl, ", "Unterricht und Überschrift."),
    ("Er hat sich konzentriert ", "und alles veröffentlicht."),
    ("Barriere, Karriere, ", "Restaurant und Homepage."),
    ("Famos, rigoros, ", "Infos und Fotos."),
    ("Bei 3,14 und 0,05 ", "liest sie weiter."),
    ("1.234,56 Euro ", "und 1,01 EUR."),
    ("Die Werte sind 1,02", "7 und 1.24."),
    ("Wie geht es dir? ", "Kommst du morgen?"),
)
ENGLISH = (
    ("Windows 11 ", "is ready."),
    ("December 23, ", "24 and 25."),
    ("Boston, ", "MA 02108."),
    ("The updated record ", "is on the desk."),
    ("They stored the record ", "in the database."),
    ("It has 120 Cal. ", "per serving."),
    ("The first of May ", "is a Friday."),
    ("On 20 May ", "Be Ready for Rain."),
    ("20 May ", "2026 at noon."),
    ("On 20 March ", "we started testing."),
)
FRENCH = (
    ("Il y a un ", "livre sur la table."),
    ("Il y a 1 ", "livre sur la table."),
    ("Un ami, une amie, ", "un autre ami."),
    ("J’ai 1 euro ", "et 1 centime."),
    ("Le numéro 1 ", "est disponible."),
)
JAPANESE = (
    ("hello ", "と hello。"),
    ("NVDA ", "を使います。"),
    ("CyberAgent ", "と Liverpool。"),
    ("日本語の文章を", "続けて読みます。"),
    ("一人と二人、", "一本と三本。"),
)
REVIEWED = (
    ("Windows ", "と windows。"),
    ("Window ", "と hello。"),
    ("Tokyo ", "と Chicago。"),
)


# Include accents, word edges and mixed case in every supported dialect.
SPANISH = (
    ("El médico ", "me lo explicó."),
    ("Ese teléfono ", "es para mí."),
    ("¿Cómo está ", "María hoy?"),
    ("Halla, haya, ", "llama y yema."),
)
DIALECTS = {
    0x10000: ENGLISH, 0x10001: ENGLISH,
    0x20000: SPANISH, 0x20001: SPANISH,
    0x30000: FRENCH, 0x30001: FRENCH,
    0x40000: GERMAN,
    0x50000: (("La città ", "è già sveglia."), ("Perché ", "leggi così?"),
              ("Paglia, ", "figlia e aglio.")),
    0x60000: (("你好，", "今天星期五。"), ("中国和", "北京。")),
    0x60001: (("你好，", "今天星期五。"), ("中國和", "臺北。")),
    0x70000: (("A música ", "começou agora."), ("São Paulo ", "é uma cidade.")),
    0x80000: JAPANESE,
    0x90000: (("Hyvää päivää, ", "mitä kuuluu?"), ("Ääni ja ", "näppäimistö.")),
    0xA0000: (("오늘은 ", "금요일입니다."), ("한글을 ", "읽습니다.")),
    0x120000: (("Η φωνή ", "είναι καθαρή."), ("Καλημέρα ", "σε όλους.")),
    0x130000: (("Dotze libros ", "y tretze casas."), ("Chent ", "y casa."), ("Luna ", "y treballo.")),
    0x140000: (("La música ", "és aquí."), ("He escrit ", "vint-i-dues pàgines."),
               ("Pala, paia, ", "vila i vil·la.")),
}


def check_catalan_lateral(engines):
    # Full ll shifts the next reading position by its extra duration.
    # Align there to compare the unchanged remainder of the sentence.
    for suffix in ("", " en català"):
        left, right = "He llegit ", "vint-i-dues pàgines" + suffix + "."
        before, after = [phonemes(core, left + right) for core in engines]
        if before != after or "L" not in after:
            raise AssertionError((left, right, before, after))
        parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
        for rate, speed in ((0, 95), (2, 58), (3, 95), (6, 160)):
            for core in engines:
                core.set_parameter(SAMPLE_RATE, rate)
                core.set_parameter(NATIVE_SPEED, speed)
            (old, marks), (new, positions) = [render_limited(core, parts, rate) for core in engines]
            for pcm, indexes in ((old, marks), (new, positions)):
                if (len(indexes) != 3 or indexes[0] != (1, 0) or indexes[2] != (3, len(pcm))
                        or indexes[1][0] != 2 or not 0 < indexes[1][1] < len(pcm)):
                    raise AssertionError((left, right, rate, speed, indexes))
            start, shifted = marks[1][1], positions[1][1]
            if not 0 < shifted - start == len(new) - len(old):
                raise AssertionError(("Catalan ll timing", rate, speed, marks, positions))
            if rate != 6:
                if old[start:] != new[shifted:]:
                    raise AssertionError(("changed Catalan suffix", right, rate, speed))
                continue
            # At 160 the words run together. Bound the total residual energy
            # and require the filter tail to settle within 60 ms at 48 kHz.
            a, b = array("h", old[start:]), array("h", new[shifted:])
            error = [x - y for x, y in zip(a, b)]
            if (1000 * sum(e * e for e in error) > sum(x * x for x in a)
                    or max(map(abs, error[48 * 60:])) > 4):
                raise AssertionError(("changed Catalan suffix", right, rate, speed))


def check_german_defaults(candidate):
    # Compare against explicit phones, including when a symbol expands
    # to the word. The old release needed a separate entry for "plus".
    readings = {
        "samt": "`[.1zAmt]", "Samt": "`[.1zAmt]", "Plus": "`[.1plUs]",
        "plus": "`[.1plUs]", "+": "plus", "±": "plus minus",
        "Touch": "`[.1tAC]", "Tatsch": "`[.1taC]", "Touchpad": "`[.1tAC.2pat]",
        "Multitouch": "`[.1mUl.0ti.2tAC]", "Touchscreen": "`[.1tAC.2skrin]",
        "Touchscreens": "`[.1tAC.2skrins]",
        "Eberhart": "Eberhard", "Eberharts": "Eberhards",
        "Pirmasens": "`[.1pIr.0mA.2zEns]",
        "Duisburg": "Düsburg", "Duisburgs": "Düsburgs",
        "Duisburger": "Düsburger", "Duisburgerin": "Düsburgerin",
        "Duisburg-Hochfeld": "Düsburg-Hochfeld",
        "Soest": "Sohst", "Soests": "Sohsts", "Soester": "Sohster",
        "Soester Börde": "Sohster Börde",
    }
    compounds = (("Touch", "Screen"), ("Touch", "Screens"), ("Multi", "Touch"),
                 ("Multi", "Touchscreen"), ("Der Touch", "Screen ist an."),
                 ("Touch", "Screensteuerung"), ("Das Multi", "Touchscreenmenü."))
    count = 0
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        custom = "`[.1tEst]"
        words = ("samt", "plus", "Touch", "Touchscreen", "Eberhart", "Pirmasens", "Duisburg", "Soest",
                 "App", "Browser", "Chat", "Download", "Update", "User")
        # The German name for ± starts with capital Plus, while + expands
        # to lower-case plus. Check the two case-sensitive paths separately.
        upper = "`[.1hUs]"
        lexicon(path / "words.rlex", (*((word, custom) for word in words), ("Plus", upper)))
        (path / "DEURoot.dic").write_text(
            "".join(f"{word.lower()}\t{custom}\n" for word in words)
            + f"system-update\t{upper}\n", encoding="ascii")
        for mode in ("native", "community", "root", "overlay"):
            core = DirectEciEngine(candidate.resolve(), dialect=0x40000, encoding="utf8",
                                   native_voice=True, lexicon_path=path / "words.rlex" if mode == "overlay" else None)
            try:
                core.set_parameter(PROCESS_TAGS, 1)
                if mode == "community":
                    core.set_dictionary_path(Path(__file__).resolve().parents[1] / "data/community")
                if mode == "root":
                    core.set_dictionary_path(path)
                if mode in ("root", "overlay"):
                    for word in (*words, "+", "±", "Touch-Screen"):
                        result = phonemes(core, word)
                        expected = upper if mode == "overlay" and word == "±" else custom
                        if expected[:-1] not in result:
                            raise AssertionError((mode, word, result))
                        count += 1
                    expected = ".1zAmt" if mode == "overlay" else ".1tEst"
                    if expected not in phonemes(core, "Samt"):
                        raise AssertionError((mode, "Samt", expected))
                    count += 1
                    for text in ("Web-Browser", "Windows-Update", "System-Update"):
                        expected = upper if mode == "root" and text == "System-Update" else ".2tEst]"
                        if expected not in phonemes(core, text):
                            raise AssertionError((mode, text, expected))
                        count += 1
                    continue
                for rate in range(7):
                    core.set_parameter(SAMPLE_RATE, rate)
                    for text, expected in readings.items():
                        a, b = [render_limited(core, [EciIndex(1), t, EciIndex(2)], rate)
                                for t in (text, expected)]
                        if not any(a[0]) or a != b:
                            raise AssertionError((mode, rate, text, expected, a[1], b[1]))
                        count += 1
                    for left, right in compounds:
                        a, b = [render_limited(core, [EciIndex(1), left + join, EciIndex(2),
                                                      right, EciIndex(3)], rate) for join in ("", "-")]
                        if not any(a[0]) or a != b or [i for i, _ in a[1]] != [1, 2, 3]:
                            raise AssertionError((mode, rate, left, right, a[1], b[1]))
                        count += 1
            finally:
                core.close()
    print(f"German defaults: {count} pronunciation, index and dictionary checks")


def check_computer_terms(release, candidate):
    """Use the pinned German dictionary as the reference for built-in loanwords."""
    terms = """
        account app bluetooth browser button chat chatt default device devices download
        driver drivers escape feature features file files firewall flatscreen flatscreens
        freeware gadget handy input keyboard laptop messenger motherboard mouse output patch
        sample samples screen shareware shortcut spam spamm synthesizer synthesizern
        synthesizers timer timern tool update updates upgrade upgrades upload user users
    """.split()
    controls = ("Appel", "Appenzell", "Appenzeller", "Apparat", "Applikation", "Abuser",
                "Filet", "Haus", "Kappe", "Schatten", "Store", "out", "Outdoor", "live", "read")
    compounds = ("App-Store", "App-Einstellungen", "Browserfenster", "Downloadordner",
                 "Spamfilter", "Sie laden das Update im Browser.",
                 "Downloadende", "Downloadverlaufsordner", "Downloadverlaufsliste", "Handys",
                 "Web-Browser", "Windows-Update", "Instant-Messenger", "App-Store-Update")
    with ExitStack() as stack:
        engines = []
        for path in (release, candidate, candidate, release):
            engine = DirectEciEngine(path.resolve(), dialect=0x40000, encoding="utf8", native_voice=True)
            stack.callback(engine.close)
            engine.set_parameter(PROCESS_TAGS, 1)
            engine.set_parameter(NATIVE_SPEED, 95)
            engines.append(engine)
        previous, current, supplied, reference = engines
        for engine in (supplied, reference):
            engine.set_dictionary_path(Path(__file__).resolve().parents[1] / "data/community")
        for text in controls:
            if phonemes(current, text) != phonemes(previous, text):
                raise AssertionError(("unchanged German word", text))
        examples = terms + [word.capitalize() for word in terms] + list(compounds)
        examples.extend("Test-" + word.capitalize() for word in terms)
        for i, word in enumerate(examples):
            rate = i % 7
            for engine in (current, supplied, reference):
                engine.set_parameter(SAMPLE_RATE, rate)
            split = word.rindex("-") + 1 if "-" in word else 2
            parts = [EciIndex(1), word[:split], EciIndex(2), word[split:], EciIndex(3)]
            a, b, expected = [render_limited(engine, parts, rate)
                              for engine in (current, supplied, reference)]
            if not any(a[0]) or a != expected or b != expected or [mark for mark, _ in a[1]] != [1, 2, 3]:
                raise AssertionError(("German computer term", word, rate, a[1], b[1], expected[1]))
    print(f"German computer terms: {len(examples)} indexed comparisons and {len(controls)} controls")


def check_closed_computer_compounds(release, candidate):
    # Verify both spellings acoustically and check the internal word
    # structure independently. Two separate accents can sound plausible
    # in isolation and still be wrong inside quotation marks.
    pairs = (
        "Download|verlauf", "download|verlauf", "DOWNLOAD|VERLAUF", "Download|Verlauf",
        "Download|verläufe", "Download|verläufen", "Download|verlaufs", "Download|verzeichnis",
        "Download|manager", "Download|link", "Download|geschwindigkeit", "Download|größe",
        "Download|pfad", "Download|taste", "Download|symbol", "Download|datei", "Download|dauer",
        "Download|liste", "Upload|verlauf", "Browser|daten", "Chat|anfrage", "Chat|verlauf",
        "Update|prüfung", "Update|meldung", "Update|datei", "Update|suche", "App|entwicklung",
        "App|verwaltung", "Laptop|akku", "Web|browser", "Standard|browser", "Internet|browser",
        "Datei|download", "System|update", "Software|update", "Sicherheits|update",
        "Treiber|update", "System|updates", "Sample|datei", "Output|datei",
        "Download|warteschlange", "Download|warteschlangen", "Download|einträge",
        "Download|einträgen", "Download|verlaufsordner", "Browser|seitenleiste",
        "Chat|dialog", "Patch|ordner", "Handy|app", "Handy|update", "Web|user",
        "Benutzer|app", "Eingabe|app", "Geräte|app", "Bildschirm|app", "Hintergrund|app",
    )
    controls = ("Applaus", "Apparat", "Appetit", "Appell", "Applikation", "Kappe",
                "Schatten", "Filet", "Filetspitze", "Profil", "Profileinstellungen",
                "Mauser", "Abuser", "Krankheitsverlauf", "Dateiverlauf", "Verlauf",
                "Downloadverlauf2", "Test_Downloadverlauf", "DownloadverlaufExtra",
                "2Downloadverlauf", "Downloadverlauf_Test")
    with ExitStack() as stack:
        def make(path, dictionary=None, overlay=None):
            engine = DirectEciEngine(path.resolve(), dialect=0x40000, encoding="utf8",
                                     native_voice=True, lexicon_path=overlay)
            stack.callback(engine.close)
            engine.set_parameter(PROCESS_TAGS, 1)
            engine.set_parameter(NATIVE_SPEED, 95)
            if dictionary:
                engine.set_dictionary_path(dictionary)
            return engine

        native = make(candidate)
        supplied = make(candidate, Path(__file__).resolve().parents[1] / "data/community")
        old = make(release)
        for word in controls:
            if phonemes(native, word) != phonemes(old, word):
                raise AssertionError(("unchanged compound", word))
        for i, pair in enumerate(pairs):
            rate = i % 7
            left, right = pair.split("|")
            for engine in (native, supplied):
                engine.set_parameter(SAMPLE_RATE, rate)
            spoken = [render_limited(engine, [EciIndex(1), left, EciIndex(2), right, EciIndex(3)], rate)
                      for engine in (native, supplied)]
            expected, _ = render_limited(native, [left + "-" + right, EciIndex(3)], rate)
            audio, marks = spoken[0]
            if (spoken[0] != spoken[1] or audio != expected or not any(audio)
                    or [i for i, _ in marks] != [1, 2, 3] or not 0 < marks[1][1] < len(audio)):
                raise AssertionError(("closed compound", pair, marks, spoken[1][1]))
        # A boundary supplied by the grammar must never be spoken as punctuation.
        for engine in (native, supplied):
            engine.set_parameter(SAMPLE_RATE, 3)
            engine.set_parameter(PUNCTUATION_BASE, ord("-"))
            for left, right in (("Download", "verlauf"), ("Download", "einträge"),
                                ("Download", "warteschlange"), ("Web", "browser")):
                parts = [left, EciIndex(2), right, EciIndex(3)]
                engine.set_parameter(PUNCTUATION, 0)
                expected = render_limited(engine, parts, 3)
                for mode in (4, 5):
                    engine.set_parameter(PUNCTUATION, mode)
                    if render_limited(engine, parts, 3) != expected:
                        raise AssertionError(("internal hyphen spoken", left, right, mode))
            engine.set_parameter(PUNCTUATION, 0)
        # A quoted spelling must still yield exactly one lexical group.
        # With punctuation enabled, only the real quotes add spoken names.
        def groups(engine, text):
            return re.findall(r"`\[([^\]]+)\]", phonemes(engine, text))

        quoted = ("Downloadverlauf", "Downloadverläufe", "Downloadwarteschlange",
                  "Webbrowser", "Systemupdate", "Handyapp", "Browserseitenleiste",
                  "Chatanfrage", "Chatdialog", "Benutzerapp", "Softwareupdate")
        for engine in (native, supplied):
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                for word in quoted:
                    expected = groups(engine, word)
                    if len(expected) != 1 or expected[0].count(".1") != 1:
                        raise AssertionError(("compound stress", word, expected))
                    if word == "Downloadverlauf" and expected != [".1d'aw'n.0lot.0fEr.2l'aw'f"]:
                        raise AssertionError(("primary and secondary stress", word, expected))
                    for opening, closing in ('„“', '""', '»«', '“”', '«»', '‚‘'):
                        if groups(engine, opening + word + closing) != expected:
                            raise AssertionError(("quoted compound", tags, opening, word))
                    engine.set_parameter(PUNCTUATION, 4)
                    spoken = groups(engine, "„" + word + "“")
                    engine.set_parameter(PUNCTUATION, 0)
                    if spoken.count(expected[0]) != 1 or len(spoken) <= 1:
                        raise AssertionError(("spoken quotes", word, spoken))
                    whole = render_limited(engine, ["„" + word + "“", EciIndex(4)], 3)
                    split = render_limited(engine, ["„", word[:3], word[3:], "“", EciIndex(4)], 3)
                    if split != whole or not any(whole[0]):
                        raise AssertionError(("fragmented quoted word", word))
        sentence = "Der „Downloadverlauf“ ist leer."
        for engine in (native, supplied):
            engine.set_parameter(SAMPLE_RATE, 3)
            reference = render_limited(engine, [sentence, EciIndex(4)], 3)
            for cut in range(1, len(sentence)):
                if render_limited(engine, [sentence[:cut], sentence[cut:], EciIndex(4)], 3) != reference:
                    raise AssertionError(("split compound", cut))
        root = Path(stack.enter_context(TemporaryDirectory()))
        (root / "DEURoot.dic").write_text("downloadverlauf\t`[.1tEst]\ndownload\t`[.1hUs]\n",
                                         encoding="ascii")
        lexicon(root / "custom.rlex", (("Downloadverlauf", "`[.1tEst]"), ("Download", "`[.1hUs]")))
        for engine in (make(candidate, root), make(candidate, overlay=root / "custom.rlex")):
            for form in ("{}", "„{}“"):
                if ".1tEst]" not in phonemes(engine, form.format("Downloadverlauf")) or (
                        ".1hUs" not in phonemes(engine, form.format("Downloadgeschwindigkeit"))):
                    raise AssertionError("a German compound overrode a personal pronunciation")
    print(f"Closed computer compounds: {len(pairs)} audio pairs, {len(controls)} controls, "
          "text fragments and personal entries")


def check_english_characters(engines, language):
    """Cover both the character API and the word planner's spelling fallback."""
    previous, current = engines
    for engine in engines:
        engine.set_parameter(NATIVE_SPEED, 95)
        engine.set_parameter(SAMPLE_RATE, 3)
    samples = ("".join(map(chr, range(32, 127))) + "".join(map(chr, range(160, 256))) +
               "ŠšŽžŒœŸ–—‘’“”…€•™")
    checks = 0
    for letter in samples:
        parts = [EciIndex(1), EciText(letter, character_mode=True), EciIndex(2)]
        if render_limited(previous, parts, 3) != render_limited(current, parts, 3):
            raise AssertionError(("English spelling", hex(language), repr(letter)))
        checks += 1
    phrases = [
        "A A B", "a A B", "A - A B", "Part — A book", "NASA A book", "A (test) A book",
        "WA A book", "The `ts0 A letter.", "I `vs95 A letter.", "Send A1@ab.net",
        "A man. A book.", "I read a book.", 'The word "I" and "a".', "A. B. Smith.",
        "I am a student.", "An A letter.", "I A two.", "2A", "A1B2", "I/O", "A-Z",
        "§ 1", "§§ 3", "¶¶ 2", "A #10", "# 42", "555-0123", "800-123-4567", "-5",
        "3/02/04", "Boston, MA 02108-0101.", "10 km/h", "12 ft/s", "A1@ab.net and b@c.de",
        "0.0040", "12.33", "192.0.2.1", "a & b", "a@b", "www.example.com", "word.txt",
        "NVDA", "x @ y.", "a.b+tag@example.net", "£45", "a's", "3/4", "C++", "• A",
    ]
    for mode in range(4):
        for run in ("ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789", "abcdefghijklmnopqrstuvwxyz",
                    """!#$% &'()*+,-./ :;<=>?@[]^_ {|}~"\\""",
                    "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖØÙÚÛÜÝÞßŸ", "Œœ ÿ éåÜ × ÷ ¡ ¿ § ¶ £ © € ® ™ ± ½",
                    "A a I i 0.5 & @ #123 $1.00 800-123-4567", "AB. C, a. i?! A@B.de."):
            phrases.append(f"`ts{mode} {run}`ts0 .")
    for text in phrases:
        if phonemes(previous, text) != phonemes(current, text):
            raise AssertionError(("English character context", hex(language), text))
        checks += 1
    for text in ("NVDA", "a@b.com", "12.33", "£45", "2A", "555-0123", "A. B. Smith."):
        cut = len(text) // 2
        parts = [EciIndex(1), text[:cut], EciIndex(2), text[cut:], EciIndex(3)]
        audio, marks = render_limited(current, parts, 3)
        if (not any(audio) or [i for i, _ in marks] != [1, 2, 3] or
                (audio, marks) != render_limited(previous, parts, 3)):
            raise AssertionError(("spelling marks", hex(language), text, marks))
        checks += 1
    print(f"English character names {hex(language)}: {checks} checks")


def check_english_read(engines, language):
    """Issue 108. Compare full utterances and keep the ambiguous cases stable."""
    previous, current = engines
    question = "How do print disabled individuals read documents made accessible with Scribe?"
    conditional = "If you read more, you'll improve your vocabulary."
    contrast = ("All engines like MS Neural, Phonon and eSpeak read this one properly, "
                "but ReLoq/ Eloquence Classic don't.")
    time_clause = ("As you read the second half of the program, I think you'll find yourself "
                   "paying closer attention to words and caring more about how you use them.")
    directive = "As you read them, ask yourself if you can distinguish their meanings."
    long_vowels = (
        time_clause, directive, time_clause.replace("'", "’"),
        "When you read the next page, please notice the change.",
        "While we read the notes, they will prepare the room.",
        "As they read, we expect that they will notice the difference.",
        "Before you read the story, look at its title.",
        "As you read, think about the question.",
        "As you read the story, take notes.",
        "As you read them, do you notice the difference?",
        "When you read this, please let me know.",
        "As you read this, don't forget the first chapter.",
        "As you read the text and the notes, ask yourself a question.",
        "When you read a book, you learn new things.",
        "As you read these words, I am writing this.",
        "You will see it when you read the text.",
        conditional, contrast, conditional.replace("'", "’"), contrast.replace("'", "’"),
        "If they read more, they will learn more.", "If we read more we'll learn more.",
        "If I read this, you won't have to.", "You'll understand if you read more.",
        "You will understand if you read more.", "You would read more.",
        "If you would read more, you would understand.", "Would you read this?",
        "If you read the last chapter, you'll know.",
        "They read, but we don't.", "We read the instructions, but he doesn't.",
        "Some readers read this correctly, but others do not.",
        question, "How do print disabled individuals read",
        "How do print-disabled individuals read this?",
        "Why does the screen reader read the label?",
        "How did those two students read it?",
        "How do people who use screen readers read?",
        "How do people who rely on screen readers read?",
        "How do people who are blind read books?",
        "What do people with a visual impairment read?",
        "Why don't print disabled individuals read?",
        "Do you and I read?", "I do sometimes read at night.",
    )
    controls = (
        "It was read.", "I read.", "I read yesterday.", "I have read it.",
        "As you read them, I listened.", "As you read, I thought you would ask.",
        "As you read them yesterday, I took notes.", "While you read, I was waiting.",
        "When you read this last week, did you notice it?",
        "As you read them, I thought you would notice.",
        "When you read it, what did you think?",
        "While we read it, he was asleep.",
        "As you read it yesterday, do you remember it?",
        "As she read the book, I think she smiled.",
        "As you read it. Ask yourself a question.", "As it was read, ask yourself.",
        "When you have read them, ask yourself.", "As I read the news, I felt sad.",
        "Do you think he read it?", "Do you know who read it?",
        "How do you know it was read?", "Did you have the book read to you?",
        "I did the work Joe read.", "Do not assume the committee read this.",
        "I do, I read it yesterday.", "I do. I read it.", "Do you read?",
        "Do you think the students have read it?", "They read the book.",
        "Do you want to enable read receipts?", "It is read-only.",
        "If you read more, you would improve your vocabulary.",
        "If they read more, they'd learn more.", "If you read yesterday, you'll know.",
        "If you read it last year, you will remember.", "If I read more, I might win.",
        "If you have read it, you will know.", "If it was read, you will know.",
        "If he read it, he will know.", "If you read the will, you would know.",
        "If you read that book, I think you will agree.", "I read. You will know.",
        "They read it yesterday, but I don't.", "I read it, but you don't know that.",
        "They read that, but we didn't.", "They read it. We don't.",
        "It was read, but we don't.", "Don't you think they read it yesterday?",
        "I read your will.", "He would have read it.", "It would be read.",
        "If you read more, you'd improve your vocabulary.",
        "If you read this, you wouldn't forget.", "Will it be read?",
    )
    count = 0
    for original in (0, 1):
        for c in engines:
            c.set_parameter(ORIGINAL_QUESTIONS, original)
            c.set_parameter(NATIVE_SPEED, 95)
            c.set_parameter(SAMPLE_RATE, 3)
        for text in long_vowels:
            prefix, suffix = text.rsplit(" read", 1)
            ref = prefix + " reed" + suffix
            actual = phonemes(current, text)
            if ".1ri" not in actual or actual != phonemes(current, ref):
                raise AssertionError((hex(language), original, text, actual))
            count += 1
        for text in controls:
            if phonemes(previous, text) != phonemes(current, text):
                raise AssertionError(("unchanged reading", hex(language), original, text))
            count += 1
        for text in (question, "How do print disabled individuals read", conditional,
                     contrast, time_clause, directive, "It was read.", "I read."):
            left, right = text.split(" read", 1)
            expected = "reed" if text in long_vowels else "red"

            def indexed(word):
                parts = [EciIndex(1), left + " ", EciIndex(2), word[:2],
                         EciIndex(3), word[2:], EciIndex(4)]
                if right:
                    parts.append(right)
                return render_limited(current, parts + [EciIndex(5)], 3)

            pcm, marks = indexed("read")
            ref_pcm, ref_marks = indexed(expected)
            plain, _ = render_limited(current, [text], 3)
            if (not any(pcm) or pcm != plain or len(pcm) != len(ref_pcm) or
                    marks != ref_marks or [i for i, _ in marks] != [1, 2, 3, 4, 5] or
                    (not right and pcm != ref_pcm)):
                raise AssertionError((hex(language), text, original, marks, ref_marks))
            count += 1
    # Spoken marks split contractions into a name and separate letters.
    # The punctuation and its pause must survive the pronunciation choice.
    for level in range(5):
        current.set_parameter(PUNCTUATION, level)
        for text, sound in ((conditional, "reed"), (contrast, "reed"),
                            (directive, "reed"), (time_clause, "reed"),
                            (conditional.replace("'", "’"), "reed"),
                            (contrast.replace("'", "’"), "reed"),
                            (conditional.replace("you'll", "you would"), "red"),
                            ("If you read it, I won't have to.", "reed")):
            ref = text.replace(" read ", " " + sound + " ")
            if phonemes(current, text) != phonemes(current, ref):
                raise AssertionError(("punctuation", hex(language), level, text))
            count += 1
    current.set_parameter(PUNCTUATION, 0)
    def camel_cases(with_dictionary):
        # Both subjects can contain prominence marks. Keep actual splitting
        # and whole-name dictionary priority independent of the vowel.
        checked = 0
        current.set_parameter(CAMEL_CASE, 1)
        for override in (0, 1):
            current.set_parameter(CAMEL_IGNORE_DICTIONARY, override)
            for level in range(5):
                current.set_parameter(PUNCTUATION, level)
                for text in (conditional, contrast, contrast.replace("eSpeak", "ESpeak"),
                             contrast.replace("ReLoq", "Reloq"), contrast.replace("eSpeak", "Espeak"),
                             "One and MyScreenReader read it, but NextReader and OtherReader don't."):
                    actual = phonemes(current, text)
                    if actual != phonemes(current, text.replace(" read ", " reed ")) or not re.search(r"\.1ri[dF]\]", actual):
                        raise AssertionError(("CamelCase read", hex(language), override, level, text, actual))
                    if text == contrast and (".1i.2spik" in actual) != (with_dictionary and not override):
                        raise AssertionError(("CamelCase dictionary priority", hex(language), override, actual))
                    checked += 1
            current.set_parameter(PUNCTUATION, 0)
            for text in (contrast.replace("don't", "didn't"), contrast.replace("don't", "don't agree"),
                         contrast.replace("properly", "yesterday"), "It was read by MyReader, but we don't.",
                         "If you read more, you would improve your vocabulary."):
                if phonemes(current, text) != phonemes(current, text.replace(" read ", " red ")):
                    raise AssertionError(("CamelCase past", hex(language), text, phonemes(current, text)))
                checked += 1
        current.set_parameter(CAMEL_IGNORE_DICTIONARY, 0)
        current.set_parameter(CAMEL_CASE, 0)
        return checked

    count += camel_cases(False)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / ("ENURoot.dic" if language == 0x10000 else "ENGRoot.dic")
        # A phonetic dictionary entry in the subject must not introduce
        # a clause boundary at each syllable dot.
        root.write_text("assistive\t`[.0x.1sI.0stXv]\nespeak\t`[.1i.2spik]\n", encoding="ascii")
        current.set_dictionary_path(Path(tmp))
        count += camel_cases(True)
        subject = "Why do assistive technology users read this?"
        speech = phonemes(current, subject)
        if ".1rid]" not in speech or speech != phonemes(current, subject.replace("read", "reed")):
            raise AssertionError(("subject dictionary", hex(language), speech))
        count += 1
        for level in range(5):
            current.set_parameter(PUNCTUATION, level)
            actual = phonemes(current, contrast)
            if (".1i.2spik" not in actual or
                    actual != phonemes(current, contrast.replace(" read ", " reed "))):
                raise AssertionError(("coordinated dictionary subject", hex(language), level, actual))
            count += 1
        current.set_parameter(PUNCTUATION, 0)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / ("ENURoot.dic" if language == 0x10000 else "ENGRoot.dic")
        root.write_text("read\t`[.1tEst]\nlead\t`[.1tEst]\n", encoding="ascii")
        current.set_dictionary_path(Path(tmp))
        for text in (question, conditional, contrast, directive, "It was read.",
                     "They have the lead.", "The lead pipes are old."):
            if ".1tEst" not in phonemes(current, text):
                raise AssertionError(("read dictionary", hex(language), text))
            count += 1
    print(f"Contextual read {hex(language)}: {count} checks")


def check_english_roles(engines, language):
    """Keep lexical stress in the dialect grammar, including a flapped d."""
    previous, current = engines
    verbs = (
        "Be sure to record all your expenses.",
        "A device that measures and records the intensity of earthquakes.",
        "Please record the television program for me.",
        "An official document that records what the group decided.",
        "This is built to record something interesting.",
        "A document that records the acts of an officer.",
        "Please also record your answers.", "It automatically records the result.",
        "They helped record the conversation.",
        "How do print disabled individuals record documents?",
        "A camera which records every movement.", "We need to record it.",
        "Record this message.", "Record all calls.", "Record what you hear.",
        "The system records what happens.", "The device records sound.",
        "It is easy to record audio.", "I need you to record audio.",
    )
    nouns = (
        "Most people know the first two records inside and out.",
        "Lost from both memory and records.", "He went on the record.",
        "We are at record highs.", "Prices remain near record lows.",
        "This was a record year.", "All three launches were record breaking.",
        "The updated record is on the desk.", "I know that records are missing.",
        "The measures and records were reviewed.", "Access to record stores.",
        "The record label closed.", "His records were lost.", "Record.",
        "The old records the school kept are gone.", "Record sales fell.",
    )
    stress = re.compile(r"\.([012])r[EXI]\.([012])k[cR]r?[dF]z?\]")
    count = 0
    for original in (0, 1):
        for core in engines:
            core.set_parameter(ORIGINAL_QUESTIONS, original)
            core.set_parameter(SAMPLE_RATE, 3)
        for expected, sentences in ((1, verbs), (0, nouns)):
            for sentence in sentences:
                p = phonemes(current, sentence)
                values = stress.findall(p)
                if len(values) != 1 or values[0][expected] != "1":
                    raise AssertionError(("record stress", hex(language), sentence, p))
                if not expected and p != phonemes(previous, sentence):
                    raise AssertionError(("noun changed", hex(language), sentence))
                count += 1
        for sentence in ("My first record.", "The first record.", "Her second record arrived."):
            values = stress.findall(phonemes(current, sentence))
            if len(values) != 1 or values[0][0] != "1":
                raise AssertionError((hex(language), sentence, values))
            count += 1
        for sentence in ("Please record the record.", "The device records the records."):
            values = stress.findall(phonemes(current, sentence))
            if len(values) != 2 or values[0][1] != "1" or values[1][0] != "1":
                raise AssertionError((hex(language), sentence, values))
            count += 1
        for word, following in (("project", "the image"), ("conduct", "the interview"),
                                ("import", "the file"), ("increase", "the volume"),
                                ("present", "the report"), ("survey", "the area")):
            def token(text, position):
                return re.findall(r"\[[^]]+\]", phonemes(current, text))[position]
            requested = token(f"Please {word} {following}.", 1)
            verb = token(f"We can {word} {following}.", 2)
            noun = token(f"The {word}.", 1)
            if requested != verb or verb == noun:
                raise AssertionError((hex(language), word, requested, verb, noun))
            count += 1
        for text in (verbs[0], verbs[1], verbs[2], verbs[4]):
            left, right = text.split("record")
            plain, _ = render_limited(current, [text], 3)
            pcm, marks = render_limited(current, [EciIndex(1), left, EciIndex(2), "re",
                                         EciIndex(3), "cord", EciIndex(4), right, EciIndex(5)], 3)
            if pcm != plain or [i for i, _ in marks] != [1, 2, 3, 4, 5] or marks != sorted(marks, key=lambda x:x[1]):
                raise AssertionError(("indexed record", hex(language), text, marks))
            count += 1
    for core in engines:
        core.set_parameter(ORIGINAL_QUESTIONS, 0)
    print(f"Contextual noun and verb stress {hex(language)}: {count} checks")


def check_english_lead(engines, language):
    """Check pronunciation in context. The two vowels can have different codas."""
    previous, current = engines
    front = (
        "The runner from Kenya was in the lead for most of the race.",
        "Most recent polls show him with a narrow lead.",
        "Your partner has the lead.",
        "She was the romantic lead in the movie.",
        "The story of his arrest was the lead in newspapers across the country.",
        "a lead article.",
        "The only thing locked in right now is that Williams is the lead guy.",
        "They extended their lead.", "She regained the lead.",
        "He has a very slim lead.", "The lead in this film is unforgettable.",
        "We interviewed the lead researcher.", "He played the lead in the musical.",
        "The lead singer called.", "Take the lead.", "The lead developer arrived.",
        "Our lead grew.", "The lead changed hands twice.",
        "She was cast as the lead.", "She sang the lead.",
        "We have a new lead in the case.", "The lead on this project resigned.",
        "The lead in today's newspaper was a surprise.",
        "His lead over the other candidates grew.",
    )
    metal = (
        "There is no safe amount of lead exposure in food products.",
        "Scientists detected an infinitesimal amount of mercury and lead in the city's tap water.",
        "They found traces of lead.", "The lead in the drinking water was measured.",
        "The sample contained copper and lead.", "They tested for lead.",
        "They detected silver and lead.", "They found traces of both copper and lead.",
        "Copper and lead.", "How much lead is in the water?",
        "The metal lead is toxic.", "I know that lead is a metal.",
        "They were exposed to lead.", "The lead pipes were replaced.",
        "The report discussed lead and cadmium.", "She tested the paint for lead.",
    )
    controls = (
        "The lead was heavy.", "The lead.", "Will he lead?",
        "They lead us home.", "She will lead the team.", "The guide leads us.",
        "The leader arrived.", "We are leading the group.", "A pencil.",
        "Leadership matters.", "The dog was on a lead.", "Have you seen my lead?",
    )
    count = 0
    for original in (0, 1):
        for core in engines:
            core.set_parameter(ORIGINAL_QUESTIONS, original)
            core.set_parameter(NATIVE_SPEED, 95)
            core.set_parameter(SAMPLE_RATE, 3)
        for text in front + metal:
            word = "leed" if text in front else "led"
            actual = phonemes(current, text)
            ref = phonemes(current, text.replace("lead", word))
            if actual != ref or (".1li" if text in front else ".1lE") not in actual:
                raise AssertionError(("lead", hex(language), original, text, actual, ref))
            count += 1
        for text in controls:
            if phonemes(previous, text) != phonemes(current, text):
                raise AssertionError(("unchanged lead", hex(language), original, text))
            count += 1
        for text in (front[0], front[1], front[5], metal[0], metal[1]):
            left, right = text.split("lead")
            plain, _ = render_limited(current, [text], 3)
            pcm, marks = render_limited(current, [EciIndex(1), left, EciIndex(2), "le",
                                                 EciIndex(3), "ad", EciIndex(4), right, EciIndex(5)], 3)
            if pcm != plain or not any(pcm) or [i for i, _ in marks] != [1, 2, 3, 4, 5]:
                raise AssertionError(("lead marks", hex(language), text, marks))
            count += 1
    for option in (0, 1):
        current.set_parameter(CAMEL_CASE, option)
        for level in range(5):
            current.set_parameter(PUNCTUATION, level)
            for text in (front[0], front[4], metal[0], metal[1], metal[4], metal[6]):
                ref = text.replace("lead", "leed" if text in front else "led")
                if phonemes(current, text) != phonemes(current, ref):
                    raise AssertionError(("lead punctuation", hex(language), level, option, text))
                count += 1
    current.set_parameter(PUNCTUATION, 0)
    current.set_parameter(CAMEL_CASE, 0)
    mixed = "The lead scientist tested the water for lead."
    ref = "The leed scientist tested the water for led."
    if phonemes(current, mixed) != phonemes(current, ref):
        raise AssertionError(("mixed lead", hex(language), phonemes(current, mixed)))
    print(f"Contextual lead {hex(language)}: {count+1} checks")


def english_context_variants():
    """Vary the subject, clause and word order independently of the reports."""
    for subject in ("you", "we", "they"):
        for opening in ("When", "While", "As", "After"):
            for obj in ("the message", "the page", "this text"):
                for clause, vowel in (("ask yourself what happened", "i"),
                                      ("please check the details", "i"),
                                      ("you'll notice new things", "i"),
                                      ("I think you'll be surprised", "i"),
                                      ("I noticed something", "E"),
                                      ("I thought you would ask", "E"),
                                      ("I was working", "E")):
                    yield "r", vowel, f"{opening} {subject} read {obj}, {clause}."
    for metal in ("copper", "zinc", "mercury", "arsenic", "cadmium", "silver",
                  "tin", "iron", "nickel", "antimony"):
        for text in ("Tests found {} and lead.", "The sample contained lead and {}.",
                     "The sample contained {} and lead in the drinking water.",
                     "They detected {} and lead.", "We tested the water for {} and lead."):
            yield "l", "E", text.format(metal)
    for job in ("editor", "developer", "scientist", "researcher", "engineer", "investigator",
                "singer", "guitarist", "actor", "designer", "analyst", "author"):
        for text in ("The lead {} spoke.", "We interviewed the lead {}.", "Our lead {} arrived."):
            yield "l", "i", text.format(job)
    for adjective in ("narrow", "slim", "comfortable", "very slight", "strong", "commanding",
                      "surprisingly large", "growing", "substantial", "decisive", "clear",
                      "significant", "wide", "tiny", "solid", "remarkably strong",
                      "small but significant"):
        for text in ("We held a {} lead.", "They had a {} lead.",
                     "Our team lost a {} lead.", "The player kept a {} lead."):
            yield "l", "i", text.format(adjective)
    for verb in ("tied for", "held onto", "took over", "held on to", "were sharing",
                 "shared", "claimed", "captured"):
        yield "l", "i", f"The two runners {verb} the lead."
    for amount in ("traces", "small amounts", "two grams", "high levels",
                   "several milligrams", "tiny particles"):
        for text in ("They found {} of lead.", "This sample contained {} of lead.",
                     "The lab measured {} of lead."):
            yield "l", "E", text.format(amount)
    yield "l", "E", "The workers handled solid lead."
    yield "l", "E", "They replaced a solid lead pipe."
    # A finite predicate can make bare lead the subject of a subordinate
    # clause. Use identical predicates with different introductory verbs.
    for opening in ("We know that", "They found that", "They warned us that",
                    "The evidence shows that", "It is clear that", "They said that",
                    "The scientists reported that", "We found out that",
                    "I am concerned because", "My question is whether"):
        for result in ("can harm children", "was used in paint", "is dangerous",
                       "has been detected", "may be present in the water"):
            yield "l", "E", f"{opening} lead {result}."
    for opening in ("Lead", "We know that lead", "They confirmed that lead"):
        for result in ("causes problems", "harms people", "damages the brain",
                       "affects children", "leaks into drinking water",
                       "melts at high temperatures", "often contaminates water"):
            yield "l", "E", f"{opening} {result}."
    for sentence in ("Lead causes of accidents.", "Lead me through the garden.",
                     "Lead researchers published their findings.",
                     "The people that lead us are here.", "Follow that lead if you can.",
                     "The runners that lead can set the pace.",
                     "The paths that lead to the park are short.",
                     "A lead can help the investigators.", "A lead was enough to win."):
        yield "l", "i", sentence


def check_english_context_variants(current, language):
    # Check only the target vowel. The stressed word may end in a flap
    # before a vowel. A substitution can change other prominence marks.
    count = 0
    for initial, vowel, sentence in english_context_variants():
        actual = phonemes(current, sentence)
        tokens = re.findall(r"\.1" + initial + r"([iE])[dF]\]", actual)
        if tokens != [vowel]:
            raise AssertionError(("English context", hex(language), sentence, vowel, actual))
        count += 1
    for text, expected in (("The lead scientist warned that lead can harm children.", ["i", "E"]),
                           ("The lead scientist found copper and lead.", ["i", "E"]),
                           ("Exposure to lead can lead to serious problems.", ["E", "i"])):
        actual = phonemes(current, text)
        if re.findall(r"\.1l([iE])[dF]\]", actual) != expected:
            raise AssertionError(("English mixed senses", hex(language), text, actual))
        count += 1
    print(f"English context variants {hex(language)}: {count} checks")


def check_german_timing(engines):
    # Split the digits before expansion. The two sides can have quite
    # different durations in German, since the unit is pronounced first.
    count = 0

    def indexed(left, right, rate, restored=False):
        parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
        a, b = [render_limited(core, parts, rate) for core in engines]
        if (not any(b[0]) or len(a[0]) != len(b[0]) or a[1] != b[1] or
                (a[0] != b[0]) != restored or [i for i, _ in a[1]] != [1, 2, 3]
                or a[1][0][1] != 0 or a[1][-1][1] != len(a[0])):
            raise AssertionError(("German timing", left, right, rate, a[1], b[1]))

    for core in engines:
        core.set_parameter(SAMPLE_RATE, 3)
        core.set_parameter(NATIVE_SPEED, 95)
    for n in range(100):
        indexed(str(n // 10), str(n % 10), 3)
        count += 1

    # Check single digits and teens as cardinals, as ordinals and in
    # dates. Put an index before the point and between the two digits.
    modes = [core.get_parameter(NUMBER_READING) for core in engines]
    for mode in range(3):
        for core in engines:
            core.set_parameter(NUMBER_READING, mode)
        for n in range(20):
            digits = str(n)
            for left, right in ((digits, " von 20"), ("Der " + digits, ". Tag."),
                                ("Am " + digits[:1], digits[1:] + ". Mai.")):
                text = left + right
                old, new = [phonemes(core, text) for core in engines]
                if not new or old != new:
                    raise AssertionError(("German number", mode, text, old, new))
                indexed(left, right, 3)
                count += 1
    for core, mode in zip(engines, modes):
        core.set_parameter(NUMBER_READING, mode)

    # Reading back generated phonemes must preserve the unit-to-und
    # transition. The release had an extra onset in the SPR for 49.
    previous, current = engines
    units = ("", "einund", "zweiund", "dreiund", "vierund", "fünfund",
             "sechsund", "siebenund", "achtund", "neunund")
    tens = ("zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig",
            "siebzig", "achtzig", "neunzig")
    for n in range(20, 100):
        written = units[n % 10] + tens[n // 10 - 2]
        spr = phonemes(current, str(n))
        if not spr or spr != phonemes(current, written):
            raise AssertionError((n, written, spr))
        expected = render_limited(previous, [str(n), EciIndex(1)], 3)
        for text in (str(n), written, spr):
            if render_limited(current, [text, EciIndex(1)], 3) != expected:
                raise AssertionError(("German number", n, text))
        count += 1
    for text in ("neun und vierzig", "sieben und acht", "zwei und drei"):
        spr = phonemes(current, text)
        if render_limited(previous, [spr], 3) != render_limited(current, [spr], 3):
            raise AssertionError(("Separate words", text, spr))
        count += 1

    # Exercise the third frication pole at the 8 kHz threshold, including
    # the adjacent, unaffected heads, then check every higher rate.
    profiles = [(0, 0, h, clock) for h in (29, 30, 31) for clock in (0, 1)]
    profiles += [(0, 1, h, 1) for h in (29, 30, 40, 41)]
    profiles += [(1, 0, 30, 0), (2, 1, 39, 1), (3, 0, 50, 0),
                 (4, 0, 40, 0), (5, 1, 41, 1), (6, 1, 50, 0)]
    samples = (
        ("eins von ", "zwei, eins für zwei."),
        ("zweiundvierzig ", "und dreiundvierzig."),
        ("vierundsechzig ", "und x64-Zweig."),
        ("fünfundachtzig ", "und sechsundachtzig."),
        ("siebenundzwanzig ", "und neunundzwanzig."),
        ("Wasser, Susi, ", "Smiley, Snob, Zeit."),
        ("Richtig. ", "Hörbücher und Reise."),
        ("Amerika, ", "Europa und Asien."),
    )
    for rate, gender, head, clock in profiles:
        for core in engines:
            for param, value in ((SAMPLE_RATE, rate), (GENDER, gender), (HEAD_SIZE, head),
                                 (ORIGINAL_ACOUSTIC_CLOCK, clock), (NATIVE_VOLUME, 30),
                                 (NATIVE_SPEED, 160 if clock else 75)):
                core.set_parameter(param, value)
        for left, right in samples:
            # Every sample here contains /s/ or /z/. The repaired
            # profile must differ in PCM only, with identical timing.
            indexed(left, right, rate, rate == 0 and gender == 1 and 30 <= head <= 40)
            count += 1
        if rate == 0 and not gender and head <= 30:
            # Check audibility independently of reference identity.
            pcm, _ = render_limited(engines[1], ["`[.1sA]"], rate)
            if max(map(abs, array("h", pcm[:800]))) <= 20:
                raise AssertionError(("silent initial s", head, clock))
            count += 1
    print(f"German number and acoustic timing: {count} checks")


def check_sibilants(engines, language):
    targets = {
        0x40000: ("`[.1sA]", "`[.1zA]", "Zeit."),
        0x10000: ("Sue.",),
        0x60000: ("四",),
        0x60001: ("四",),
    }
    if language not in targets:
        return 0
    count = 0

    def compare_audio(parts, rate, changed):
        (old, before), (new, after) = [render_limited(c, parts, rate) for c in engines]
        if (not any(new) or len(old) != len(new) or before != after or
                [i for i, _ in after] != [p.value for p in parts if isinstance(p, EciIndex)] or
                (old != new) != changed):
            raise AssertionError(("sibilant", hex(language), parts, rate, changed, before, after))
        return array("h", old), array("h", new)

    def onset_variation(samples):
        return sum(abs(x - y) for x, y in zip(samples[:400], samples[1:401]))

    # At 8 kHz the two models have different cutoffs. The German child
    # already had its own working /s/ and /z/ before the repair.
    for gender, heads in ((0, (0, 25, 30, 31, 50)), (1, (0, 29, *range(30, 42), 50))):
        for head in heads:
            for c in engines:
                for key, value in ((GENDER, gender), (HEAD_SIZE, head), (NATIVE_VOLUME, 30),
                                   (NATIVE_SPEED, 55), (SAMPLE_RATE, 0), (ORIGINAL_ACOUSTIC_CLOCK, 0)):
                    c.set_parameter(key, value)
            fixed = gender == 1 and head <= 40 and (
                (language == 0x40000 and head >= 30) or language in (0x60000, 0x60001))
            for word in targets[language]:
                old, new = compare_audio([EciIndex(1), word, EciIndex(2)], 0, fixed)
                # The first 50 ms precede the vowel. For voiced /z/ a
                # surviving voice bar alone would pass a simple peak test.
                if word != "`[.1zA]":
                    if max(map(abs, new[:400])) < 10 or (fixed and any(old[:400])):
                        raise AssertionError(("initial noise", word, gender, head))
                elif fixed and onset_variation(new) <= onset_variation(old):
                    raise AssertionError(("voiced frication", word, head))
                count += 1
            if language == 0x40000 and fixed:
                for other in ("Mama.", "Schaf.", "`[.1tA]", "`[.1dA]", "`[.1fA]"):
                    compare_audio([other, EciIndex(1)], 0, False)
                    count += 1

    # Start with a full bank and shrink it on the next word. An English
    # index is at the onset. A German index can precede the sentence pause.
    if language in (0x10000, 0x40000):
        for rate in range(7):
            for c in engines:
                c.set_parameter(GENDER, 0)
                c.set_parameter(HEAD_SIZE, 50)
                c.set_parameter(SAMPLE_RATE, rate)
            for tag in ("`vh20 ", "`vg1 `vh35 "):
                parts = ["Mama. ", tag, EciIndex(1), targets[language][0],
                         EciIndex(2), " `vg0 `vh50 Mama.", EciIndex(3)]
                old, new = compare_audio(parts, rate, rate < 2)
                if rate < 2:
                    first = next(i for i, (a, b) in enumerate(zip(old, new)) if a != b)
                    end = first + (400 if rate == 0 else 551)
                    if any(old[first:end]) or max(map(abs, new[first:end])) < 10:
                        raise AssertionError(("inline noise", language, tag, rate))
                count += 1
    return count


def compare(release, candidate, development):
    if release.samefile(candidate):
        raise ValueError("Supply two different ECI builds")
    analyses = waveforms = sibilants = 0
    for language, cases in DIALECTS.items():
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=language, encoding="utf8", native_voice=True)
                stack.callback(core.close)
                engines.append(core)
                core.set_parameter(PROCESS_TAGS, 1)
            if language == 0x80000:
                # The older release speaks an extra vowel in Windows and
                # drops the first syllable in Chicago. Use approved kana.
                for word, kana in (("Window", "ウインドー"), ("Chicago", "シカゴ")):
                    if phonemes(engines[1], word) != phonemes(engines[1], kana):
                        raise AssertionError((word, kana))
                single = phonemes(engines[1], "Window")
                plural = phonemes(engines[1], "Windows")
                if plural != phonemes(engines[1], "windows") or not plural.startswith(single.split("]")[0]):
                    raise AssertionError(("Window", "Windows", single, plural))
                if development:
                    cases += REVIEWED
            for left, right in cases:
                text = left + right
                original, actual = [phonemes(core, text) for core in engines]
                if not original or original != actual:
                    raise AssertionError((hex(language), text, "phonemes", original, actual))
                analyses += 1
            for rate, speed in ((0, 95), (3, 95), (6, 160)):
                for core in engines:
                    core.set_parameter(SAMPLE_RATE, rate)
                    core.set_parameter(NATIVE_SPEED, speed)
                for left, right in cases:
                    parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
                    original, actual = [render_limited(core, parts, rate) for core in engines]
                    audio, marks = original
                    # CJK analyzers can release indices together at the phrase
                    # boundary. Require the exact reference offset there too.
                    grouped = language in (0x60000, 0x60001, 0x80000, 0xA0000)
                    if (not any(audio) or actual != original or [i for i, _ in marks] != [1, 2, 3]
                            or marks[0][1] != 0 or marks[-1][1] != len(audio)
                            or not 0 < marks[1][1] <= len(audio)
                            or (not grouped and marks[1][1] == len(audio))):
                        raise AssertionError((hex(language), left, right, rate, speed, len(audio),
                                              marks, len(actual[0]), actual[1]))
                    waveforms += 1
            if language == 0x40000:
                check_german_timing(engines)
            if language == 0x140000:
                check_catalan_lateral(engines)
            sibilants += check_sibilants(engines, language)
            if language in (0x10000, 0x10001):
                check_english_characters(engines, language)
                check_english_lead(engines, language)
                check_english_context_variants(engines[1], language)
                check_english_read(engines, language)
                check_english_roles(engines, language)
    print(f"Head size and sibilants: {sibilants} checks")
    print(f"Pronunciation compatibility: {analyses} analyses and {waveforms} indexed PCM comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--development", action="store_true", help="reference already has the approved Latin readings")
    args = parser.parse_args()
    check_german_defaults(args.candidate)
    check_computer_terms(args.release, args.candidate)
    check_closed_computer_compounds(args.release, args.candidate)
    compare(args.release, args.candidate, args.development)
