# ReLoq C – Bedienungsanleitung

## Version 2.7.0

Unter „Pausen verkürzen“ kannst du jetzt „Benutzerdefiniert“ wählen. Die zehn Pausenlängen beginnen mit den Werten von „Nie“. Sie passen sich dem Sprechtempo an. In NVDA und Linda findest du die Einstellung in der Kategorie „ReLoq C“. Änderungen und das Zurücksetzen hörst du bei der nächsten Ansage.

Mit „Emojis vorlesen“ kannst du die Ansage von Emojis abschalten. Beim Bewegen des Cursors hält ReLoq die von NVDA angeforderte Wartezeit vor der Zeichenbeschreibung ein. Bei Satzzeichen, Ziffern und Leerzeichen entfällt die zusätzliche Ansage „Leerzeichen“.

Im US-Englischen liest ReLoq eingeklammerte Telefonvorwahlen auch am Zeilenanfang ziffernweise. Unter Android wurde ein Fehler behoben, durch den die Sprachausgabe verstummen konnte. Android, iOS und iPadOS verwenden eine angepasste Tonhöhenskalierung für Rückmeldungen des Screenreaders.

## Version 2.6.2

Zahlenlesung bietet Wert, Ziffern und Automatisch. Bei Ziffern lässt sich die Mindestlänge von 1 bis 20 Stellen wählen. Der Vorgabewert ist 5. So bleibt 2026 eine Zahl, während 12345 als eins zwei drei vier fünf gesprochen wird. Automatisch erkennt Hinweise wie „Bestellnummer“ oder „Telefonnummer“. Beträge, Dezimalzahlen, Uhrzeiten und Datumsangaben behalten ihre normale Lesung. Auf Android bleibt die bisherige Auswahl erhalten, auf den anderen Plattformen ist Wert voreingestellt. Nur Ziffern, die den Synthesizer erreichen, lassen sich umstellen.

## Version 2.6.1

In NVDA und Linda findest du „Wiederholte Symbole zusammenfassen“ und „Wiederholte Emojis zusammenfassen“ in den Sprachausgabeeinstellungen. Unter SAPI5 stehen sie in den Stimmeinstellungen, in der Apple-App unter „Output and reading“. Beide Optionen sind zunächst ausgeschaltet. NVDAs und Lindas eigene Symbolverarbeitung hat Vorrang. ReLoq fasst nur die Zeichen zusammen, die es noch als Zeichen erhält. Beim Speech Dispatcher schaltest du sie mit SmartSymbols 1 und SmartEmoji 1 in reloq.conf ein. ReLoq kann nur Zeichen zählen, die es tatsächlich erhält.

Für VoiceOver öffne nach dem Update einmal die ReLoq-App. Die Systemstimme liest für jede neue Ausgabe die gemeinsamen Einstellungen einschließlich Kopfgröße, Behauchtheit, Pausen und Abtastrate. App und Stimmerweiterung müssen beim Signieren Zugriff auf dieselbe App-Gruppe erhalten.

## Version 2.6.0

Alle acht Stimmen sprechen jetzt auch Zentralkatalanisch. Der Sprachcode ist ca-ES. Eigene Aussprachewörterbücher verwenden das Kürzel CAT.

## Version 2.5.0

Im amerikanischen und britischen Englisch fügt das schließende einfache Anführungszeichen nach einem Wort auf s keine zusätzliche Silbe mehr an. Die Besitzformen „Charles’ car“ und „Charles’s car“ bleiben erhalten. Im lateinamerikanischen Spanisch heißen V und W wieder „uve“ und „doble uve“.

ReLoq C ist auch als Systemstimme für iPhone, iPad und Mac verfügbar. Unter „Pronunciation dictionaries“ lassen sich in der Apple-App Gemeinschaftswörterbücher auswählen und aktualisieren sowie eigene ECI-Wörterbücher importieren. Die App und ihre Spracherweiterung benötigen Zugriff auf dieselbe App-Gruppe.

## Version 2.4.1

Abkürzungen werden stärker im Zusammenhang behandelt. Beispielsweise wird „TX“ in „TX card“ buchstabiert, während Namen von US-Bundesstaaten in Adressen wie „Boston, MA“ weiterhin ausgeschrieben werden. „approx. 4“ wird bei aktiviertem Abkürzungswörterbuch ausgeschrieben. Die Regeln greifen auch innerhalb von Anführungszeichen. Das unbetonte er am Ende von „Orchester“ klingt nun wie in „Fenster“.

Wenn ein Add-on-Update gefunden wird, zeigen NVDA und Linda einen Dialog mit dem Änderungsverlauf. Der Fokus liegt zunächst auf dem Knopf zum Herunterladen und Installieren; der Änderungsverlauf kann in einem eigenen Textfeld gelesen werden.

Auch SAPI5 und Android zeigen bei Updateangeboten den Änderungsverlauf. Auf Android öffnet ein ausgewählter Updatehinweis den Dialog; die APK wird im Browser heruntergeladen.

## Version 2.4.0

Das Wörterbuch lädt schneller. Große Zahlen können in allen unterstützten Sprachen bis zu 19 Stellen als Zahlwert gesprochen werden, wenn sie als Zahl erkannt werden. Die deutsche Zahlenregel greift auch in Zusammensetzungen wie „x64-Zweig“. Für Linux und Linda stehen zusätzlich ARM64-Pakete bereit.

Unter Android lässt sich die Ausgabe mit einem dynamischen Limiter in Schritten bis +12 dB verstärken. Bei der Ziffernlesung ist die Grenze zwischen 1 und 20 Stellen einstellbar; voreingestellt sind 5 Stellen. Wiederholte Symbole und Emojis können getrennt zusammengefasst werden. Die Einstellungen können exportiert und importiert werden; persönliche Wörterbuchdateien sind nicht Teil der Sicherung.

## Version 2.3.2

Im Englischen wird „project“ in Wendungen wie „unsaved project“ als Hauptwort betont. Im Deutschen wurde der Vokalbeginn in „eins von zwei“ korrigiert; der S-F-Übergang in Wörtern wie „Kombinationsfeld“ bleibt erhalten.

## Version 2.3.1

Bei der Einstellung **Nur am Textende** bleiben Satzpausen beim fortlaufenden Lesen erhalten, solange weiterer Text folgt. Auch Pausen vor einem Sprachwechsel innerhalb derselben Ausgabe bleiben erhalten. Das Linux-Modul für Speech Dispatcher kann Wörterbücher aktualisieren und lädt sie danach bei der nächsten Ausgabe neu.

## Version 2.3.0

Der neue gemeinsame Schieber **Tonhöhenabsenkung (%)** legt die maximale satzweite Absenkung fest. 100 erhält die ursprüngliche Absenkung, 4 entspricht der bisherigen deutschen Einstellung und 0 verhindert die satzweite Absenkung. Bei Chinesisch und Japanisch hat der Schieber keine Wirkung. Die Einstellung bleibt für andere Sprachen gespeichert. Der englische k-Laut nach s und die englischen Silbengrenzen entsprechen wieder Version 2.1.3.

## Version 2.2.1

Die ursprüngliche Tonhöhenabsenkung ist wieder voreingestellt. **Tonhöhenabsenkung verringern** schaltet die gleichmäßigere Tonhöhenführung aus 2.2.0 ein. Im amerikanischen Englisch wird der „oi“-Laut nicht mehr unbeabsichtigt abgesenkt.

## Version 2.2.0

Zusammenhängende Sprache behält in den unterstützten westlichen Sprachen eine gleichmäßigere Tonhöhe. Niedrige Kopfgrößen gehen sanfter ineinander über, auch bei 8 kHz. Im Englischen klingen s und z vor r sowie k nach s deutlicher. Im amerikanischen Englisch ist der Pegel von aw vor r oder j ausgeglichener; das r-gefärbte or behält seinen bisherigen Klang. Ausdrückliche englische Lautsilben werden berücksichtigt. In NVDA wird ein von Earcons and Speech Rules ergänztes Leerzeichen nicht mehr ungewollt angesagt. Nach erfolgreichen ReLoq-Add-on-Updates bieten NVDA und Linda einen Neustart an.

## Version 2.1.3

Die Wortzerlegung bei deutschen Zusammensetzungen wie „Schieberegler“ und „Leserichtung“ wurde korrigiert. „Wächst“ und verwandte Gewächs-Formen werden mit k gesprochen; „ihr wachst“ und „du wachst“ werden im direkten Satzkontext auch in Anführungszeichen und Klammern unterschieden. „Wachst ihr?“ erhält den k-Laut auch bei angesagtem Fragezeichen. In griechischer Sprachausgabe folgen englische Sätze besser der Betonung des US-Analysators; Zeichennamen werden auch bei fehlerhafter Lautschrift wie gewöhnlicher griechischer Text ausgesprochen. Das englische Fragezeichen `?` und das griechische Fragezeichen `;` erhalten unterschiedliche Zeichenansagen. Das griechische Fragezeichen löst eine Fragemelodie aus.

## Version 2.1.2

Der Klang von „sch“ vor „r“ nach „t“ wurde im amerikanischen und britischen Englisch verbessert. Im amerikanischen Englisch klingt außerdem der Schwa-Übergang in Wendungen wie „Iowa awaits“ natürlicher.

## Version 2.1.1

Ausdrückliche Tonhöhenwechsel können mit dem ECI-Tag `vfg` über eine einstellbare Zeit gleiten. Englische Camel-Case-Wörter werden besser betont; bei aktivierter Zerlegung lässt sich der Vorrang von Wörterbucheinträgen wählen. Deutsche Main-Wörterbucheinträge werden innerhalb typografischer Anführungszeichen erkannt.

## Version 2.1.0

Die chinesische Sprachmelodie bleibt beim Verkürzen von Pausen erhalten. Großgeschriebene Wörter in Buchstaben-Zahlen-Kombinationen wie `RICHEDIT50W` behalten ihre übliche Aussprache.

## Version 2.0.0

Aragonesisch ist jetzt als Sprache verfügbar. Großgeschriebene Wörter vor Zahlen, Währungsbeträge mit großem B und Ziffern nach Stimmänderungen werden zuverlässiger verarbeitet. Die Oberfläche und die Eloquence-Kategorie sind in weiteren Sprachen verfügbar.

## Version 1.4.1

Camel-Case-Wörter und Mehrzahlformen von Akronymen werden zuverlässiger behandelt; Aussprachewörterbücher behalten Vorrang. Bei automatischen Wörterbuchaktualisierungen sagt NVDA das Ergebnis an, statt einen Dialog zu öffnen. Manuell gestartete Aktualisierungen zeigen weiterhin einen Dialog.

## Version 1.4.0

Die Zahlen 12 und 19 verwenden auf Brasilianisch-Portugiesisch auch in größeren Zahlen die üblichen Vokale. ECI-Betonungsbefehle verwenden dieselbe Sprachmelodie wie der entsprechende Reglerwert.

In der NVDA-Einstellungskategorie ReLoq C kann die Zerlegung unbekannter englischer Wörter eingeschaltet werden. Sie ist zunächst deaktiviert und gilt unabhängig von der Groß- und Kleinschreibung für amerikanisches und britisches Englisch. Bei vollständig großgeschriebenen Wörtern bleibt Eloquences eigene Buchstabierung erhalten, wenn der Sprachkern das Wort buchstabiert; andere können weiterhin zerlegt werden. Erkannte Wörter und Wörterbucheinträge bleiben möglichst erhalten; die Erkennung kann sich bei unbekannten Namen und Fremdwörtern irren.

Die getrennte Option **Camel-Case-Wörter zerlegen (alle Sprachen)** setzt Wortgrenzen bei Binnen-Großbuchstaben, zum Beispiel `meinWort` und `HTTPServer`. Sie ist zunächst ausgeschaltet. Bei aktivierter Option erscheint direkt darunter **Wörterbucheinträge haben Vorrang**. Das Kontrollfeld ist zunächst aktiviert; ausgeschaltet werden erkannte Camel-Case-Wörter vor Einträgen für das gesamte Wort zerlegt. Eloquence-Wörterbücher können dabei die einzelnen Wortteile aussprechen. NVDA kann mit seinem eigenen eingebauten Sprachwörterbuch unabhängig davon ebenfalls Camel Case aufteilen.

Unter „Eigene Wörterbücher“ verwaltest du NVDA-Sprachwörterbücher und Eloquence-Aussprachewörterbücher gemeinsam. Mit „Datei hinzufügen“ wird das Format vorgeschlagen; bestätige oder ändere es und wähle die Sprache. Für NVDA-Dateien wählst du zusätzlich eine Stimme oder alle Stimmen, für Eloquence-Dateien den Wörterbuchtyp. Reguläre Ausdrücke, Groß-/Kleinschreibung und Kommentare der NVDA-Dateien bleiben erhalten. Eine importierte NVDA-Kopie lässt sich bearbeiten oder entfernen; die Originaldatei bleibt unverändert. NVDA-Importe und Bearbeitungen gelten sofort, Eloquence-Dateien werden mit OK oder Übernehmen gespeichert. Zuvor versehentlich als Eloquence-Dateien ausgewählte NVDA-Wörterbücher werden beim Start passend übernommen.

## Version 1.2.2

Die Grundtonhöhe lässt sich optional exakt in Hertz einstellen. Bei Deutsch wird das finale A auch vor Komma, Doppelpunkt und weiteren Pausen verwendet. Bei einer Neuinstallation in NVDA entspricht die Standardtonhöhe 65 der voreingestellten Stimme Reed.

## Version 1.2.1

Der weiche Modus wurde klanglich verfeinert: Er dämpft die stimmhaften Anteile breiter, verzichtet auf zusätzliche Richness und reduziert die Behauchung bei stimmhaften Lauten.

## Version 1.2.0

Die griechische Aussprache und Satzmelodie wurden verbessert. Die erste Sprachausgabe wartet auf die ausgewählten Wörterbücher, Lautstärke und SAPI-Reaktion wurden verbessert und ein Punkt nach einem einzelnen Buchstaben kann einen englischen Satz beenden. Der weiche Modus und die ursprüngliche Frageintonation sind als Optionen verfügbar.

## Version 1.1.3

Ein Absturz bei bestimmten langen Texten wurde behoben. HTTPS-Adressen nutzen die HTTP-Verarbeitung. Die Aussprache englischer Wörter in der griechischen Stimme wurde verbessert.

## Version 1.1.2

Ein abgesetzter Bindestrich vor einer Zahl wird als Pause gelesen. Chinesisch und Englisch wechseln flüssiger, die chinesische Betonung bleibt erhalten und deutsche Zahlwortkorrekturen gelten auch bei Tausendern.

## Version 1.1.1

Der Sprachkern berücksichtigt Gedankenstriche in den getesteten europäischen Sprachen auch ohne Leerzeichen. Bei der ausdrücklichen Zeichenlesung wird „Unterstrich“ als Nomen betont.

## Version 1.1.0

Der deutsche E-I-Gleitlaut ist auf Öffnung 85, Rücklage 45 und Weichheit 45 abgestimmt. Die deutsche Satz- und Lautplanung verbessert unter anderem Bindestrichwörter, Zahlwörter und Fragemelodie. In englischer Analyse werden bei „recosp“ der vollständige Stamm und bei „tzsche“ der Schlussvokal erhalten.

## Englische Uhrzeiten mit Sekunden

Englische Uhrzeiten wie `13:28:25` behalten die normale Stunden-/Minutenlesung und ergänzen „and twenty five seconds“. Bei einer Sekunde steht der Singular; Sekundenbruchteile bleiben in der gewöhnlichen Zahlenlesung. Dies gilt für US- und britisches Englisch im nativen Kern, auch für NVDA und andere ECI-Programme. Quellindizes bleiben ihren ursprünglichen Textpositionen zugeordnet.

Das NVDA-Add-on des Projekts [ReLoq C](https://github.com/hozosch/Reloq-C) entwickelt den Eloquence-Klang mit gezielten Aussprachekorrekturen, Unicode-Unterstützung und zusätzlichen Klangmöglichkeiten weiter. NVDA ist die erste Anbindung und dient derzeit zum Prüfen der Sprachausgabe. Derselbe Kern ist auch für Android mit ARM64 oder x86-64 und für Windows SAPI5 verfügbar.

## Installieren und auswählen

Benötigt wird NVDA ab 2026.1 mit einem 64-Bit-Prozess. Das Paket enthält eine Windows-x64-DLL.

1. Lade eine `.nvda-addon`-Datei aus den [Releases](https://github.com/hozosch/Reloq-C/releases), sobald dort ein Paket angeboten wird.
2. Öffne die Datei mit NVDA, bestätige die Installation und starte NVDA neu.
3. Drücke **NVDA+Strg+S**, wähle **ReLoq C** und bestätige.
4. Wähle in den NVDA-Einstellungen unter **Sprachausgabe** die gewünschte Sprache und Stimme.

Beim ersten Start übernimmt ReLoq C die NVDA-Sprache, sofern sie
unterstützt wird. Eine gespeicherte Sprachwahl hat Vorrang.

Die ZIP-Datei des Repository-Quellcodes ist kein installierbares Add-on. Weitere Bedienungshinweise bietet das [NVDA-Benutzerhandbuch](https://download.nvaccess.org/documentation/de/userGuide.html).

## Sprachen und Stimmen

Es gibt 16 Sprachauswahlen. Die beiden chinesischen Schriftvarianten teilen sich eine Auswahl. Aragonesisch verwendet eigene Regeln für Aussprache, Zahlen und Buchstabennamen.

| Sprache | Wörterbuch-Präfix |
| --- | --- |
| Chinesisch (Mandarin) | CHS |
| Deutsch | DEU |
| Britisches Englisch | ENG |
| Amerikanisches Englisch | ENU |
| Lateinamerikanisches Spanisch | ESM |
| Spanisch aus Spanien | ESP |
| Finnisch | FIN |
| Französisch | FRA |
| Kanadisches Französisch | FRC |
| Italienisch | ITA |
| Japanisch | JPN |
| Koreanisch | KOR |
| Brasilianisches Portugiesisch | PTB |
| Griechisch | ELL |
| Aragonesisch | ARA |
| Katalanisch (Zentralkatalanisch) | CAT |

Die Stimmprofile heißen **Reed, Shelly, Bobby, Rocko, Glen, Sandy, Grandma und Grandpa**. Die Sprachwahl legt die Aussprache fest, die Stimmwahl ein Klangprofil. NVDA kann bei entsprechend ausgezeichneten Texten automatisch zwischen unterstützten Sprachen wechseln, wenn diese NVDA-Option aktiviert ist.

## Die Stimme einstellen

Die folgenden Optionen befinden sich in den Sprachausgaben-Einstellungen:

- **Geschwindigkeit und Sprachgeschwindigkeit anheben:** Lesetempo und erweiterter Geschwindigkeitsbereich.
- **Stimmhöhe, Betonung und Lautstärke:** Grundtonhöhe, Umfang der Sprachmelodie und Wiedergabepegel.
- **Kopfgröße:** verändert die Resonanzen und damit den Stimmcharakter.
- **Rauigkeit und Behauchtheit:** zusätzliche Eigenschaften der Stimmquelle.
- **Abtastrate:** 8, 11,025, 16, 22,05, 32, 44,1 oder 48 kHz. Voreingestellt sind 11,025 kHz. Höhere Raten erweitern die Klangbandbreite und benötigen mehr Rechenleistung. Bei Aussetzern hilft zum Eingrenzen ein Vergleich mit 11,025 oder 22,05 kHz.

**Pausen verkürzen** bietet **Nie**, **Nur am Textende**, **Immer** und **Benutzerdefiniert**. Der Sprachkern entscheidet weiterhin, wo er eine Pause macht. So entsteht beispielsweise beim Komma in „3,14“ keine zusätzliche Pause. Die von NVDA angeforderte Wartezeit vor einer Zeichenbeschreibung und ausdrückliche ECI-Pausen bleiben erhalten.

In NVDA und Linda öffnest du die Einstellungen und wählst in der Kategorie **ReLoq C** unter **Pausen verkürzen** den Eintrag **Benutzerdefiniert**. Mit Tab erreichst du die zehn Zahlenfelder. Gib einen Wert direkt ein oder ändere ihn mit Pfeil nach oben oder unten um jeweils eine Millisekunde. Nach dem letzten Feld findest du die Schaltfläche **Pausen auf Standard zurücksetzen**. Damit stellst du für alle zehn Felder die Grundwerte der gewählten Sprache wieder her. Geänderte und zurückgesetzte Werte wirken schon bei der nächsten Ansage. Der Modus bleibt **Benutzerdefiniert**. Mit **Übernehmen** oder **OK** speicherst du die Änderungen. **Abbrechen** verwirft noch nicht gespeicherte Änderungen.

Beim ersten Öffnen stehen in den Feldern die Grundwerte von **Nie** für die gewählte Sprache. Für Deutsch sind das 400 ms für Punkt, Doppelpunkt, Ausrufezeichen, Fragezeichen und sonstige Pausen, 250 ms für das Semikolon und 150 ms für Komma, beide runden Klammern und Gedankenstrich. Zu **Sonstige Pausen** zählt auch das Textende ohne Satzzeichen. Unveränderte Felder behalten die ursprüngliche Dauer im jeweiligen Satz. Das gilt auch, wenn du den Grundwert wieder einträgst.

Gültig sind ganze Zahlen von 0 bis 5000 Millisekunden. Die Werte beziehen sich auf Eloquences Standardtempo **ECI 50**. Die Pausen werden beim schnelleren Lesen kürzer und beim langsameren Lesen länger. 200 im Feld **Komma** ergibt bei ECI 50 eine Pause von 200 ms. Bei NVDA-Geschwindigkeit 50 ohne Beschleunigung (ECI 95) sind es 82 ms. Stille direkt am Rand der Pause zählt mit. 0 ms lässt den letzten Laut vollständig ausklingen. Deine Eingaben bleiben beim Wechsel des Pausenmodus erhalten.

**Satzzeichen vorlesen** ist zunächst ausgeschaltet. So bleiben die bisherigen Sprachregeln aktiv. Schalte die Option in den Einstellungen unter **ReLoq C** ein und drücke Tab. Die **Satzzeichenstufe** steht beim ersten Einschalten auf **Keine**. **Einige** nennt häufige Zeichen wie @, #, %, + und Währungszeichen. **Die meisten** nimmt unter anderem Klammern und Gedankenstriche hinzu. **Alle** nennt auch Satzzeichen wie Punkt und Komma.

Bei **Benutzerdefiniert** gibst du im Feld **Vorzulesende Zeichen** bis zu 128 Zeichen direkt hintereinander ein. Mit **.!?** hörst du Punkt, Ausrufezeichen und Fragezeichen. Ein eingegebenes Komma zählt selbst als Zeichen.

ReLoq verwendet die Zeichennamen der gewählten Sprache. In „Hallo. Weiter.“ hörst du zuerst „Hallo Punkt“, dann die eingestellte Satzpause und danach „Weiter Punkt“. Beim Navigieren und Buchstabieren bleiben einzelne Zeichen hörbar. Die Option wirkt auf Zeichen, die der Screenreader an ReLoq weitergibt. Bereits in Wörter umgewandelte Zeichen bleiben Wörter.

**Emojis vorlesen** ist zunächst eingeschaltet. Schaltest du es aus, überspringt ReLoq auch wiederholte Emojis. Hat der Screenreader ein Emoji bereits in Wörter umgewandelt, liest ReLoq diese Wörter wie gewöhnlichen Text vor.

Wenn Android, iOS oder iPadOS die Tonhöhe steuert, gelten für Reed bei ECI 65 folgende Werte. Eine stärkere Absenkung auf 80 % ergibt ECI 58. Bei 95 % für Links ergibt sich unter Android ECI 59 und unter iOS und iPadOS ECI 60. Normale Ansagen bleiben bei ECI 65. Eine Anhebung auf 120 % ergibt ECI 78, etwa wenn TalkBack das Löschen eines Zeichens meldet. Der Screenreader bestimmt, welche Anhebung oder Absenkung er anfordert.

**Ursprüngliche Frageintonation verwenden** stellt für Deutsch und US-Englisch die Fragekontur des Sprachkerns ein. Die Option ist zunächst ausgeschaltet; dann bleibt die ansteigende Frageintonation erhalten.

**Lautstärkeverstärkung** steht in den NVDA-Spracheinstellungen direkt nach der Lautstärke. Zur Wahl stehen Aus, +3, +6, +9, +12 und +16 dB. Die Verstärkung ist anfangs ausgeschaltet. Bei aktiver Verstärkung begrenzt ReLoq laute Spitzen. Deshalb werden leise Stellen stärker angehoben als sehr laute.

**Tonhöhenabsenkung (%)** begrenzt die satzweite Absenkung der Grundtonhöhe für alle unterstützten Sprachen gemeinsam. Bei Chinesisch und Japanisch bleibt die ursprüngliche Sprachmelodie unabhängig von diesem Wert erhalten; nach einem Sprachwechsel gilt der gespeicherte Wert wieder. 100 ist die Standardeinstellung und lässt die ursprüngliche Absenkung unverändert. 4 begrenzt sie auf vier Prozent und entspricht der zuvor aktivierbaren deutschen Einstellung; 0 unterbindet die satzweite Absenkung. Betonungen und die eigenen Tonverläufe der Sprachen bleiben erhalten. Die Begrenzung greift nur, wenn die ursprüngliche Absenkung größer ist als der gewählte Wert. In NVDA und Linda ist der Schieber auch im Einstellungsring verfügbar. Bei Speech Dispatcher lässt sich der Wert in `reloq.conf` mit `PitchDeclination 4` setzen.

**Weicher Modus** senkt ab 16 kHz die Präsenz stimmhafter Anteile bei etwa 3 bis 4 kHz und lässt ab 22 kHz die zusätzliche Richness weg. Er reduziert außerdem die Behauchung stimmhafter Laute und ist zunächst ausgeschaltet.

Unter **NVDA-Einstellungen → ReLoq C → Genaue Grundtonhöhe** kann die Grundtonhöhe zusätzlich als ganze Zahl in Hertz angegeben werden. Aktiviere dazu **Grundtonhöhe in Hertz verwenden**, gib den Wert ein und wähle **OK** oder **Übernehmen**. Die normale NVDA-Stimmhöhe behält ihre ECI-Skala von 0 bis 100. Wird dieser Regler verändert, schaltet Eloquence mit einer Ansage zurück auf die ECI-Skala; der Hertz-Wert bleibt für eine spätere erneute Aktivierung gespeichert. Stimmen- und Sprachwechsel behalten die aktivierte Hertz-Vorgabe bei. Bei Betonung 0 lässt sich die Grundtonhöhe gut überprüfen; Tonsprachen können weiterhin sprachliche Tonverläufe verwenden.

Unter **NVDA-Einstellungen → ReLoq C → Genaue Sprechgeschwindigkeit** kann die Geschwindigkeit alternativ als ganze Zahl von 1 bis 6000 Wörtern pro Minute eingegeben werden. Die normale NVDA-Geschwindigkeit bleibt als eigener Wert erhalten. Wird der normale Regler oder die Geschwindigkeitsverstärkung verändert, schaltet Eloquence mit einer Ansage auf die normale Skala zurück; der WPM-Wert bleibt gespeichert. Die tatsächliche Wortzahl hängt von Sprache, Text und Pausen ab.

Hertz und WPM ändern die laufende Sprachausgabe bereits im Dialog. **Übernehmen** oder **OK** speichert die aktuellen Werte; **Abbrechen** stellt den zuletzt übernommenen Zustand wieder her.

Unter **NVDA-Einstellungen → ReLoq C → Equalizer** kann die Klangfarbe optional mit Tiefen, Mitten und Höhen von jeweils -12 bis +12 dB verändert werden. Die Voreinstellungen „Ausgewogen“, „Warm“, „Hell“ und „Sanft“ dienen als Ausgangspunkt. Sobald ein Band geändert wird, entsteht eine benutzerdefinierte Einstellung, die auch beim Wechsel zu einer Voreinstellung erhalten bleibt. Die Änderungen sind sofort hörbar und folgen ebenfalls Übernehmen, OK und Abbrechen. Der Equalizer ist zunächst ausgeschaltet; ausgeschaltet bleibt die Ausgabe unverändert. „Ausgewogen“ setzt die drei einfachen Bereiche auf null, lässt aber erweiterte Filter aktiv. Unter „Erweiterte Filter“ lassen sich fünf Filter einzeln aktivieren und mit Frequenz (1–24000 Hz), Verstärkung (-12 bis +12 dB) und Bandbreite (10–400 Prozent einer Oktave) einstellen. 100 Prozent entspricht einer Oktave. Frequenzen ab der halben Abtastrate sind ohne Wirkung, bleiben aber gespeichert. Der Pegel wird nur begrenzt, wenn das bearbeitete Signal sonst übersteuern würde.

**ECI-Tags verarbeiten** ist zunächst ausgeschaltet. Eingeschaltet können unterstützte Backtick-Befehle im Text Aussprache, Buchstabierung, Betonung, Stimmparameter, Stimmen und Sprachen steuern. Für gewöhnliches Lesen ist die Option nicht erforderlich. Eigene Aussprachewörterbücher können Ausspracheangaben unabhängig von dieser Einstellung enthalten.

Mit `` `vwpm150 `` kann die folgende Sprache über die native WPM-Zeitsteuerung auf 150 eingestellt werden. Ganzzahlen von 1 bis 6000 werden akzeptiert; `` `vs50 `` wechselt zurück zur normalen ECI-Geschwindigkeitsskala. Bei 1 bis 4 WPM werden die Steuerdaten während der Synthese zusätzlich verlangsamt, um Überläufe in den Sprachregeln zu vermeiden; die Tonhöhe bleibt erhalten. Der Hörwert hängt von Sprache, Text und Pausen ab; sehr große Werte können an Grenzen stoßen. Die Befehle ändern keine gespeicherten Regler.

Mit `` `vbhz150 `` lässt sich die Grundtonhöhe für den folgenden Text auf 150 Hertz setzen; möglich sind ganzzahlige Werte von 1 bis 24.000 Hertz. `` `vb65 `` wechselt zurück zur üblichen ECI-Skala. Für eine Messung kann zusätzlich `` `vf0 `` die Sprachmelodie ausschalten; in Tonsprachen können sprachliche Tonverläufe dennoch erhalten bleiben. Die Abtastrate muss höher als das Doppelte der gewünschten Frequenz sein; sehr hohe Werte können durch die Stimmfilter stark gedämpft werden. Bei unzureichender Abtastrate kann das Ergebnis verfälscht sein oder die Synthese abbrechen. Die Tags ändern nicht die gespeicherten Einstellungen.

Mit `` `vfg40 `` wird die F0-Gleitzeit auf 40 Millisekunden gesetzt. Ganzzahlen von 0 bis 500 sind möglich; `` `vfg0 `` schaltet das Gleiten aus. Der Wert bleibt für spätere Sprachausgaben und Sprachwechsel aktiv, bis ein neuer `` `vfg ``-Befehl ihn ersetzt; nach dem Neustart ist er 0. Die Glättung wirkt auf ausdrückliche Tonhöhenwechsel, etwa `` `vbhz `` oder NVDA-Tonhöhenmarken. Die gewöhnliche Sprachmelodie bleibt erhalten. Bei chinesischen Mischtexten mit lateinischen Wörtern und bei NVDA-Tonhöhenmarken innerhalb japanischer Texte wirkt sie noch nicht in jedem Fall. Ein Tonhöhen-Tag kann bei manchen kurzen japanischen Kana-Folgen eine zusätzliche Pause erzeugen.

**Satzmelodie mit ECI-Befehlen anpassen**

Mit `` `vfrange50 `` bewegt sich die Tonhöhe nur halb so weit um die Grundtonhöhe der Stimme. `` `vfrange150 `` verstärkt die Bewegung. Erlaubt sind 0 bis 200 Prozent. Bei 0 bleibt der Ton auf der jeweiligen Grundtonhöhe, bei 100 gilt die normale Satzmelodie. Ausdrückliche Tonhöhenwechsel bleiben möglich.

`` `vfmin90 `` setzt die Untergrenze auf 90 Hz, `` `vfmax160 `` die Obergrenze auf 160 Hz. Jede Grenze lässt sich einzeln auf 1 bis 24000 Hz setzen und mit 0 ausschalten. Die Grenzen gelten auch für ausdrücklich gesetzte Tonhöhen. Liegt die Obergrenze unter der Untergrenze, hat die Obergrenze Vorrang.

Bei aktivierten ECI-Befehlen gelten die Werte auch für weitere Äußerungen und Sprachwechsel bis zum Neustart. Zum Zurücksetzen aller drei Werte genügt `` `vfmin0 `vfmax0 `vfrange100 ``. Für Chinesisch, Japanisch und Koreanisch am besten alle drei Befehle vor den Text stellen. Innerhalb des Satzes kann ein Wechsel verspätet eintreffen.

Mit `` `vfc1 `` erhält ein deutscher Satz die Satzmelodie des amerikanischen Englisch. Zum Ausprobieren mit einer deutschen Stimme kannst du `` `vfc1 Wollen wir heute ins Kino gehen? `` eingeben. `` `vfc0 `` stellt die eigene Satzmelodie wieder her. Der Befehl gilt ab dem nächsten Wort und bleibt bis zur Änderung oder zum Neustart aktiv.

Die Nummern entsprechen den ECI-Sprachen. Zur Auswahl stehen 1 für US-Englisch, 1.1 für britisches Englisch, 2 für Spanisch aus Spanien, 2.1 für lateinamerikanisches Spanisch, 3 für Französisch aus Frankreich, 3.1 für kanadisches Französisch, 4 für Deutsch, 5 für Italienisch, 6 und 6.1 für englische Passagen der Mandarin-Stimmen aus China und Taiwan, 7 für brasilianisches Portugiesisch und 9 für Finnisch. Verwende für Varianten einen Punkt, etwa bei `` `vfc3.1 ``.

Mit `` `vfc6 The time is five. `` hörst du bei einer englischen Stimme die Melodie, die die chinesische Stimme für englische Wörter verwendet. Du kannst sie auch auf deutsche Sätze anwenden. Die Lesesprache bleibt gleich. Bei `` `vfc6 5 `` sagt die englische Stimme also weiterhin „five“.

Bei `` `vfc6 `` und `` `vfc6.1 `` bleibt die Melodie auch bei 0 Prozent Tonhöhenabsenkung vollständig erhalten. Sobald du mit `` `vfc0 `` zur eigenen Satzmelodie zurückkehrst, gilt wieder der eingestellte Wert.

Die Engine plant mit dem Silben- und Betonungsmuster des Textes eine neue Tonhöhenkurve. Aussprache, Wortgrenzen, Pausen und Lesemarken bleiben erhalten. Die Grenzen und der Umfang der Tonhöhenbewegung gelten weiter. Chinesisch, Japanisch und Koreanisch behalten ihre eigene Melodie. Kann die Engine die Silben einer Phrase nicht sicher zuordnen, verwendet sie für diese Phrase die ursprüngliche Kurve.

**Abkürzungswörterbuch verwenden** schaltet die native Abkürzungsauflösung und ist zunächst eingeschaltet. Haupt- und Stammwörterbücher für die Aussprache bleiben davon unabhängig aktiv. **Satzvorhersage** ist standardmäßig ausgeschaltet. Ist sie eingeschaltet, kann die Stimme auch ohne Satzzeichen eine Pause machen. Im englischen Satz „I think I'm confused why the program isn't handling this properly“ kann man das zwischen „confused“ und „why“ hören. Wenn dich solche zusätzlichen Pausen stören, schalte die Satzvorhersage aus. Pausen an Satzzeichen bleiben erhalten. Beide Einstellungen stehen auch unter Android zur Verfügung und gelten ab der nächsten Syntheseanfrage. Gleiche Geschwindigkeitswerte behalten das Dauermodell der jeweiligen Sprache bei; sie garantieren keine gleiche Anzahl Wörter oder Silben pro Minute.

Deutsch verwendet wie die übrigen Sprachen das eingebaute C-Wörterbuch. Die zusätzliche deutsche Lexikondatei früherer Versionen wird nicht mehr benötigt; die optionalen Aussprachewörterbücher bleiben verfügbar.

Emoji-Namen werden beim normalen Lesen und bei der Zeichennavigation in der gewählten Sprache gesprochen, einschließlich Hautfarben, Flaggen, Tastensymbolen und verbundenen Emojis. Das liegt im gemeinsamen Kern und funktioniert auch unter Android. Gewöhnliche Ziffern und Satzzeichen behalten ihre bisherige Behandlung; die Auswahl der Textdarstellung wird berücksichtigt. NVDA kann vor der Übergabe an die Sprachausgabe außerdem seine eigene Symbolaussprache anwenden.

Auf allen Plattformen kannst du die Zusammenfassung für Zeichen und Emojis getrennt einschalten. Bei einer Ausgabe aus zwei Kommas hörst du „zwei Komma“. Bei „Hallo,, Welt!!!“ bleiben die Pausen und die Satzmelodie erhalten. Die Engine zählt Wiederholungen im Satz nur dort, wo sie das Zeichen als Namen liest. Beim ausdrücklichen Buchstabieren bleibt jedes Zeichen erhalten.

Enthält eine Android-Anfrage lediglich einen Zeilenumbruch, bleibt sie stumm. Das gilt auch bei der Navigation. Ein einzeln übermitteltes Satzzeichen wird weiterhin angesagt. Wenn die automatische Sprachwahl eine längere Ausgabe aufteilt, behandelt ReLoq deren Teile als zusammenhängenden Text.

## Aussprachewörterbücher

Wähle zuerst ReLoq C als aktive Sprachausgabe. Öffne dann **NVDA-Einstellungen → ReLoq C**.

Mit **Gemeinschaftswörterbücher für die Aussprache verwenden** ergänzt du Deutsch und US-Englisch um Einträge aus [eigencrow/IBMTTSDictionaries](https://github.com/eigencrow/IBMTTSDictionaries). Die Option ist zunächst ausgeschaltet. Wenn du die Wörterbücher einschaltest oder die Quelle wechselst, prüft ReLoq mit **Übernehmen** oder **OK** die ausgewählte Quelle im Hintergrund auf Aktualisierungen. Mit **Wörterbücher jetzt aktualisieren** kannst du später erneut prüfen. Dafür ist eine Internetverbindung erforderlich.

Unter **Wörterbuchquelle** kannst du zusätzlich **Alternative IBM-TTS-Wörterbücher** auswählen. Diese Quelle enthält derzeit US-englische und kastilisch-spanische Einträge, aber kein deutsches Wörterbuch. Beim ersten Gebrauch wird sie im Hintergrund heruntergeladen; eigene Dateien behalten Vorrang. Die Quelle lässt sich nur auswählen, wenn die Gemeinschaftswörterbücher eingeschaltet sind.

Nach einer manuell gestarteten Aktualisierung zeigt ein Dialog die Zahl neuer, unterschiedlicher Einträge und neuer Wörterbuchdateien. Bei einer automatischen Aktualisierung sagt NVDA das Ergebnis an, ohne einen Dialog zu öffnen. Änderungen oder Entfernungen zählen nicht als Zugänge. Beim ersten Download werden die Gesamtzahlen genannt; falls der vorherige Stand nicht vergleichbar ist, weist die Meldung darauf hin. Online-Updates übernehmen derzeit einen festen Satz unterstützter Dateinamen; andere neu hinzugefügte Dateien werden nicht automatisch heruntergeladen.

Mit **Datei hinzufügen** wählst du ein NVDA- oder Eloquence-Wörterbuch und seine Sprache. Eine NVDA-Datei wird als eigene Kopie importiert, die du über die Liste bearbeiten kannst; die Originaldatei bleibt unverändert. Ein Eloquence-Wörterbuch bleibt an seinem bisherigen Ort. Bei mehreren Eloquence-Dateien haben spätere Dateien Vorrang; **OK** oder **Übernehmen** speichert ihre Auswahl.

Mit **Wörterbuchordner öffnen** erreichst du den vorhandenen Ordner `synthDrivers/reloqC/communityDictionaries` im Add-on. Dort liegen die mitgelieferten Dateien; dort werden auch Änderungen in einem Editor erkannt. Bei aktivierten Gemeinschaftswörterbüchern kannst du weitere Dateien mit dem Präfix aus der Sprachtabelle und einem dieser Namen ergänzen:

- `main.dic` für das Hauptwörterbuch, zum Beispiel `DEUmain.dic` oder `ENUmain.dic`.
- `Root.dic` für das Stammwörterbuch, zum Beispiel `DEURoot.dic`.
- `abbr.dic` für Abkürzungen, zum Beispiel `DEUabbr.dic`.

Die Dateien verwenden das native Dic-Format: Windows-1252, ein Eintrag pro Zeile und ein Tabulator zwischen Suchwort und Ersetzung. Main unterscheidet Groß- und Kleinschreibung; gewöhnliche Textersetzungen durchlaufen anschließend die normale Textanalyse. Stamm- und Ausspracheangaben werden an der jeweiligen Wörterbuchstelle verarbeitet.

Änderungen an eingebundenen Eloquence-Dateien und Dateien im Wörterbuchordner werden im Hintergrund erkannt. Das gilt auch für neu angelegte Dateien und für Editoren, die eine Datei beim Speichern ersetzen. Bei ungültigen Daten bleibt der letzte gültige Stand aktiv. Gemeinschaftswörterbuch-Updates aktualisieren die Dateien in diesem Add-on-Ordner. Eigene eingebundene Dateien und lokal bearbeitete oder entfernte Wörterbuchdateien werden dabei erhalten. Ein lokal bearbeitetes Volume hat Vorrang vor der heruntergeladenen Fassung.

Die erste Sprachausgabe wartet, bis die ausgewählten Wörterbücher vollständig geladen sind. Wenn beim Start kein gültiger Stand verfügbar ist, erscheint eine Fehlermeldung. Prüfe dann die Wörterbucheinstellungen oder wähle vorübergehend eine andere Sprachausgabe.

Unter **Add-on-Updates** prüft **Nach Add-on-Updates suchen** die veröffentlichten GitHub-Releases. Ist ein neueres Paket verfügbar, zeigt ein Dialog die verfügbaren Versionshinweise und setzt den Fokus auf **Update herunterladen und installieren**. Damit wird der Download geprüft und NVDAs normaler Installations- und Bestätigungsdialog geöffnet. Mit Abbrechen verschiebst du das Update. Standardmäßig wird zusätzlich beim NVDA-Start und danach regelmäßig automatisch geprüft; bei einem automatischen Angebot erscheint derselbe Dialog. Die automatische Suche lässt sich hier ausschalten. Wenn noch kein Paket veröffentlicht wurde, zeigt der Bereich dies an. **Wörterbücher jetzt aktualisieren** bleibt davon unabhängig.

## Fehler melden

NVDA kann Symbole verarbeiten, bevor der Text die Sprachausgabe erreicht; seine Symbolaussprache beeinflusst daher, welche Zeichen bei ReLoq ankommen. Technische Details stehen im [Arbeitsstand](https://github.com/hozosch/Reloq-C/blob/main/docs/CURRENT-WORK.md).

Für eine [Fehlermeldung](https://github.com/hozosch/Reloq-C/issues) helfen ein kurzer Beispieltext, Sprache, Stimme, Version, Abtastrate und die Angabe, ob Wörterbücher eingeschaltet sind. Beschreibe auch, ob die Ausgabe abbricht, ein Wort falsch klingt oder NVDA selbst beendet wird.

## SAPI5 für x64 und x86

Die gemeinsame `setup.exe` installiert auf kompatiblem 64-Bit-Windows beide
Architekturen, auf 32-Bit-Windows die x86-Stimmen. Der Inno-Setup-Dialog bietet
die unterstützten Oberflächensprachen zur Auswahl und wählt zunächst die
Windows-Anzeigesprache. Nach der Installation bereits geöffnete
Sprachanwendungen neu starten und eine **ReLoq C**-Sprachstimme auswählen.
Updates erfolgen mit demselben Installer. Über Windows „Installierte Apps“
oder die Verknüpfung im Startmenü werden beide Architekturen deinstalliert;
eigene Wörterbücher und Benutzereinstellungen bleiben erhalten.

`ReLoqSettings.exe` oder die Stimmeigenschaften öffnen die sofort wirksamen
Sprachparameter. Das Kontrollfeld für gemeinsame Einstellungen übernimmt die
Parameter für alle Sprachen; beim Ausschalten kehren die getrennten Werte
zurück. Im Dialog „Equalizer“ stehen Tiefen, Mitten und Höhen sowie fünf frei einstellbare Filter zur Verfügung. Die Einstellungen folgen der gewählten Sprache oder der gemeinsamen Einstellung. Die Eloquence-Abtastrate gilt immer sprachübergreifend. SAPI oder die
Anwendung wandelt das Signal in ihre Ausgabe-Abtastrate um. Die angeforderte
Ausgaberate verändert weder Eloquences Syntheserate noch deren Klangprofil.
Standardmäßig steuert die SAPI-Anwendung Geschwindigkeit, Tonhöhe und Lautstärke. Im Dialog
„Anwendungswerte überschreiben“ lassen sich Geschwindigkeit, Tonhöhe und Lautstärke
für ReLoq C unabhängig davon festlegen. Ohne Überschreibung oder Geschwindigkeitsschub
entspricht die SAPI-Geschwindigkeit 0 dem ECI-Wert 60, jeder Schritt zehn ECI-Einheiten.
Alle Profile starten bei Lautstärke 100.

Bei NVDA mit dem SAPI5-Treiber entspricht Tonhöhe 50 der gespeicherten
Grundtonhöhe. Bei Reed ist das standardmäßig ECI 65, bei Bobby ECI 93.
Im ECI-Modus reichen die beiden Reglerhälften von ECI 0 bis zur Grundtonhöhe
und von dort bis ECI 100. NVDA überträgt 51 verschiedene Werte. Für einen
exakten Zwischenwert stelle die Grundtonhöhe in den ReLoq-Stimmeinstellungen
ein und lasse den NVDA-Regler auf 50. Im Hertz-Modus entsprechen 24 SAPI-Schritte
einer Oktave. Weitere Hinweise stehen im [SAPI-Leitfaden](../sapi/README.txt).
