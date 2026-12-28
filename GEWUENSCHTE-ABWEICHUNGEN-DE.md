# Gewünschte Abweichungen und Erhaltungsvertrag

Stand 0.2.183: Der eigene deutsche Akustikplaner bleibt auf ausdrücklichen Wunsch erhalten. Die weitere Originalangleichung betrifft Satzanalyse, Zeichenverarbeitung und ECI-Steuerung. Eine vollständige Ablösung des Akustikplaners ist nicht mehr das aktuelle Ziel. Die folgenden Klang- und Ausspracheentscheidungen bleiben verbindlich.

Die Festlegungen wurden aus dem aktuellen Code, den Versionshinweisen und den früheren Prüffällen zusammengeführt. Später ersetzte Klangabstimmungen werden nicht wieder aktiviert. Die Liste unterscheidet die gewünschten Abweichungen und die zusätzlich zu erhaltenden Funktionskorrekturen.

| Bereich | Zu erhaltendes Verhalten | Beispiele |
| --- | --- | --- |
| consonantal_r | Konsonantisches r mit bisherigem Anregungs- und Resonanzcharakter | Raten, Rot, Richtig |
| final_a | Helleres unbetontes finales a am Äußerungsende und vor einer Pausengrenze, mit mittlerer Dauer; bei unmittelbar folgendem Wort bleibt die ursprüngliche Variante | Amerika., Amerika ist weit., Amerika, Europa und Asien., Amerika: ein Kontinent. |
| nasal_a | Angenommener Restaurant-Nasal: F1/F2/F3 624/960/2880, B1 180, FNP/FNZ 280/350 | Restaurant, Restaurants, Chance |
| long_oe_r | Vokalisches r nach langem ö: angenommene Färbung, ohne zusätzliche Quellenabsenkung (ab 0.2.199) | hören, Hörbücher |
| ier_colour | i.e.r wie Barriere/Karriere behält frühere eigene Färbung; vorherig folgt Original | Barriere, Karriere, vorherig |
| post_e_j | Homepage-j: ein Drittel vom Original in Richtung unbetontes Germanistik-i, ohne schmalere Bandbreiten | Homepage, Germanistik |
| s_before_m_n | Normales s statt lispelnder Originalvariante vor m/n | Smile, Snob |
| s_z_balance | s/z erhalten 4 dB mehr AF, periodische Anregung unverändert | Sonne, Wasser, Reise, Zeit |
| medial_ts | Wortinneres ts in beiden Komponenten 1 dB unter angenommenem An-/Auslaut | Zeit, Katze, Satz |
| other_consonants | Übrige Konsonanten +1 dB, s/z/ts und vokalisches r ausgenommen | Paket, Raten, Faden, Laden |
| labiodental_gain | f/v/w-Pfad behält angenommene Anhebung bei hohen Raten | Faden, Wasser, Vase |
| wideband | Präsenz 3,5–4 kHz ca. 2,5 dB, Bass, s-Bandbreite und alle sieben Raten behalten | Stimme bei 8 bis 48 kHz |
| question_contour | Alle deutschen Fragen steigen spät an; frühere Wortakzente bleiben erhalten | Wie geht es dir?, Wer?, Kommst du morgen? |
| german_symbol_names | Grad-Zeichen als Grad und Unterstrich als Unterstrich, direkt in der Zeichennamenregel; Ringakzente bleiben Ringel | °, _, Å, å |
| short_u_plus | plus und Pluszeichen mit kurzem U | plus, +, ± |
| voiced_samt | samt mit stimmhaftem s | samt, Samt |
| nominal_prefix | Gewünschte Unter-/Über-Substantivbetonung, keine pauschale Verbänderung | Unterricht, Überschrift, Übersicht, Übergabe, Übernehmen, überzeugt |
| konzentrier_stem | Korrigierter konzentrier-Stamm mit Beugungen und Zusammensetzungen | konzentrieren, konzentriert, unkonzentriert |
| unicode | Unicode-Namen und Akzente nur im passenden Modus; vorhandene native Zeichentabellen werden erweitert | ā, α, 😀, Frankfurt/Main, Frankfurt/Oder |
| pause_queue | Pausen intern verkürzen, keine p1-Tags; Warteschlange und Abbruch/Index-Reihenfolge erhalten | Hallo Welt., Hallo, Welt. |
| models | Weibliche Impulsphase, kleine Kopfgrößen, Behauchtheit und hohe Tonhöhen erhalten | Kopfgrößen 22/29, Tonhöhe 98/100, alle Raten |
| decimal_digits | Gewöhnliche Nachkommastellen ziffernweise lesen; Euro-/Cent-Beträge behalten ihre eigenen Mengenregeln | 3,14, 0,05, 3,14 Euro |
| os_adjective | Vorhandene Klasse famos/rigoros einschließlich Beugung mit Endbetonung erhalten; Infos bleibt unverändert | famos, famose, rigoros, rigorosen, Infos |
| compound_readings | Vollständiger Stamm und zugelassener Substantivkopf in Sprach-/Such-Komposita; stammabschließendes ch erhalten | Sprachauswahl, Suchauswahl, Sprachauswahlen, Suchauswahlen |
| continuation_melody | Abgestimmte Konturen für Nachträge, Auslassungspunkte und z. B. nach Komma erhalten | Das denke ich, denke ich., Das ..., z. B. hier. |
| eci_tags | Vorhandene Tag-Modi und Steuerbefehle erhalten; bei deaktivierten ECI-Tags wird der Backtick als Zeichen gelesen | `ts1 abc, `ts2 abc, `0 bis `9, `v1 bis `v9, `l4, `l1.1, `vb80, `p250, Gravis bei ausgeschalteten Tags |
| eightk_sibilants | Die Korrektur des s/z-Ausfalls im dreipoligen 8-kHz-Profil und die abgestimmten kleinen/weiblichen Modelle erhalten | s und z bei 8 kHz und kleinen Kopfgrößen |

## Stand 3.0.0-dev21

Die deutsche Wortzerlegung erkennt die Grenze zwischen „Download“ und „Verlauf“ direkt im Wort. Auch innerhalb von Anführungszeichen trägt „Down“ den Hauptakzent und „lauf“ den Nebenakzent. „Webbrowser“, „Systemupdate“ und „Handyapp“ bleiben jeweils ein Wort. Die interne Lautschrift soll in keiner dieser Ansagen hörbar sein.

Der Planer prüft zuerst den Eintrag für das ganze Wort. Bei einer passenden Zusammensetzung kann jeder Teil einen eigenen Wörterbucheintrag nutzen. „Benutzerapp“ behält die unbetonte erste Silbe von „Benutzer“. Für „Downloadverlauf2“ und „Test_Downloadverlauf“ gelten weiter die bisherigen Regeln für Bezeichner.

## Stand 3.0.0-dev20

„Downloadverlauf“ klingt wie „Download-Verlauf“, mit dem Hauptakzent auf „Down“ und einem Nebenakzent auf „lauf“. Das gilt mit und ohne Gemeinschaftswörterbuch. Auch „Chatanfrage“, „Webbrowser“, „Updateprüfung“ und „Systemupdate“ behalten die Aussprache der Computerbegriffe. In „Outputdatei“ hat „Output“ jetzt wie im Einzelwort ein kurzes u.

„Handy“ und „Handys“ verwenden auch ohne Gemeinschaftswörterbuch die dort hinterlegte Aussprache mit kurzem ä. Das gilt auch für „Handyapp“ und „Handyupdate“. Bei „Downloadwarteschlange“ bleibt „Warteschlange“ zusammen. In „Downloadeinträge“ bleibt das ä lang, in „Downloadverlaufsordner“ bleibt das Fugen-s stimmlos.

Für eine zusätzliche Wortgrenze müssen beide Teile bekannt sein. Bei „Appetit“, „Schatten“, „Filet“ und dem mehrdeutigen „Downloadende“ bleibt die bisherige Analyse erhalten. Eigene Einträge für das ganze Wort haben Vorrang. Die Wortgrenze dient nur der Aussprache. Lesepositionen innerhalb des Wortes bleiben erhalten.

## Stand 3.0.0-dev19

„Pirmasens“ behält den Hauptakzent auf „Pir“ und bekommt einen Nebenakzent auf „sens“. Das kurze offene e bleibt erhalten. „Duisburg“ klingt auch ohne Gemeinschaftswörterbuch wie „Düsburg“. Der Stamm behält sein g für „Duisburger“, am Wortende greift die normale Auslautverhärtung. „Soest“ wird einsilbig mit langem o wie „Sohst“ gelesen, auch „Soester“ behält das lange o.

Das deutsche Grundwörterbuch enthält 51 Einträge für gängige Computerbegriffe einschließlich einiger Beugungsformen. „App“, „Browser“, „Chat“, „Download“, „File“ und „Update“ behalten so auch bei abgeschaltetem Gemeinschaftswörterbuch dessen Aussprache. „App-Store“ und „AppStore“ werden als zusammengehörig erkannt. Eigene Einträge haben Vorrang. „live“ und „read“ bleiben wegen ihrer unterschiedlichen Lesarten unverändert.

Nach einem Bindestrich prüft ReLoq den vollständigen Wortteil vor der Zerlegung möglicher Endungen. So bleiben „Web-Browser“, „Windows-Update“ und „Instant-Messenger“ auch ohne Gemeinschaftswörterbuch verständlich. Bei „App-Store-Update“ gilt die englische Lesung für „Store“ nur in der Verbindung mit „App“.

## Stand 3.0.0-dev18

„Eberhart“ und „Eberharts“ klingen wie „Eberhard“ und „Eberhards“. In „Pir-ma-sens“ liegt die Betonung auf „Pir“, das letzte e bleibt offen und kurz. Die Einträge im Grundwörterbuch greifen auch ohne Gemeinschaftswörterbuch. Eigene Ausspracheeinträge haben Vorrang. Die allgemeine Zerlegung von Wörtern mit „hart“ oder „sens“ bleibt erhalten.

## Stand 3.0.0-dev17

Die deutschen Regeln für einzelne Ziffern und die Zahlen von 10 bis 19 stehen jetzt mit den übrigen zweistelligen Zahlen im gemeinsamen deutschen Zahlenmodul. Einzelne Ziffern verwenden weiterhin die hinterlegten Zeichennamen. Bei Ordnungszahlen bleiben unter anderem „erste“, „dritte“, „siebte“ und „achte“ erhalten. Von 10 bis 19 steht die Endung „te“ vor der Grenze zum Punkt. Die bisherige Kontexterkennung entscheidet weiterhin, ob es sich um eine Ordnungszahl handelt.

Für alle drei Zahlenmodi prüfen wir die Lautfolgen, die Audioausgabe und die Lesemarken gegen 2.7.0. Zu den Beispielen gehören „16 von 20“, „Der 17. Tag“ und „Am 18. Mai“.

## Stand 3.0.0-dev16

Bei 8 kHz bleibt das Reibegeräusch des stimmlosen und des stimmhaften s auch bei weiblichen Stimmen mit Kopfgröße 30 bis 40 erhalten. Das gilt auch für das s im deutschen z wie in „Zeit“. Unter 30 behält das Kindermodell seine eigene Abstimmung. Bei männlichen Stimmen greift die bisherige Korrektur bis einschließlich 30.

Bei einem Wechsel der Stimme oder Kopfgröße innerhalb der Äußerung prüft die gemeinsame Ausgabe bei 8 und 11,025 kHz, ob das Reibegeräusch verloren ginge. Nur dann übernimmt der höchste verfügbare Kanal den Pegel des nächsthöheren belegten Kanals. Die Lautdauer und die Position der Lesemarken bleiben erhalten.

## Stand 3.0.0-dev15

Die deutschen Einträge für „samt“ und „Touch“ enthalten direkt das stimmhafte s und das kurze a. Die nachträglichen Lautkorrekturen entfallen. „Tatsch“ behält sein langes a. Die Grundlesung von „plus“, „+“ und „±“ verwendet auch ohne Gemeinschaftswörterbuch das kurze u. Eigene Aussprachen und ausdrücklich eingegebene Lautschrift haben Vorrang.

Die Prüfungen in `tests/test_eci_pronunciation_compat.py` vergleichen unter anderem „Touchscreen“ und „Touch-Screen“ mit einer Lesemarke vor „Screen“. Sie prüfen die tatsächliche Audioausgabe und den Zeitpunkt der Marke bei allen sieben Abtastraten. `tests/test_eci_decimal_ranges.py` prüft die ziffernweise Nachkommalesung und die Ausnahmen für Geldbeträge in allen drei Zahlenmodi.

Die deutsche Zahlenregel bildet die zweistelligen Zahlen jetzt direkt aus Einer und Zehner. Die verlängerte Lautfolge in „zweiund“ und „dreiund“ wird vor der Anpassung an Betonung und Tempo in der Silbe berücksichtigt. Die Prüfungen umfassen alle Ziffernpaare von 00 bis 99, „eins von zwei“, das r in „vierund“, die Übergänge vor „achtzig“ und die Leseposition innerhalb der Zahl.

Beim Vorlesen der erzeugten Lautschrift von „49“ entfällt der zusätzliche Glottisschlag vor „und“. Die getrennte Wortfolge „neun und vierzig“ bleibt unverändert. Für 20 bis 99 vergleichen wir Ziffern, ausgeschriebene Zahlwörter und Lautschrift mit der Audioausgabe der Ziffern in 2.7.0.

Die gemeinsame Ausgabe der Reibelaute verwendet weiterhin die deutsche Abstimmung für s und z bei 8 kHz und kleinen Kopfgrößen. Für den Übergang von Kopfgröße 30 zu 31 prüfen wir die Audioausgabe in beiden Akustiktakten. Zusätzlich prüfen wir den Pegel des anlautenden s in den ersten 50 Millisekunden.

## Weitere Sprachen und Oberfläche

- Auch US-Englisch behält die gewünschte aufsteigende Endkontur bei allen erkannten Frageklassen, einschließlich W- und Alternativfragen; bei aktivierter Melodie setzt sie erst am Frageende ein. Belege und ursprüngliche Kontrollen: ARBEITSSTAND-0.2.111-DE.md und reference-apple/behavior-0.2.111.
- Chinesisch behält die kontextbezogene englische Lautanalyse, flüssige Wortgruppen, lokale Intonation 0 und die chinesische Tonhöhensteuerung. Pinyin und interne Fremdwortzuordnung bleiben im chinesischen Kern. Die beiden chinesischen Varianten haben eine gemeinsame NVDA-Auswahl.
- Japanisch verwendet für japanische Texte die ursprünglichen Eloquence-Regeln; die Behandlung lateinischer Zeichen folgt der vereinbarten OpenEVV-Art. Finnisches ü wird innerhalb der Regel als y behandelt.
- Griechisch behält seine Zeichennamen und das spanische Zeichenverhalten, die abgestimmten Chi-/J- und P-Pegel, die soy-artige Lautfarbe in voice sowie die korrekten Zahlenlesungen.
- Sprach- und Stimmennamen sowie Reihenfolge folgen Eloquence_64; Griechisch steht am Ende. Die vorhandene NVDA-Spracheinstellung wird verwendet.

## Technische Festlegungen

- Eigenständiges kompaktes C bleibt das Ziel. Kein Laufzeit-Bytecode, keine Original-SYN/DLLs oder Emulation im Add-on. Die vollständige manuelle Neufassung aller generierten C-Regeln ist weiterhin nicht abgeschlossen.
- Keine Wiederholungs-, Wortausgabe- oder PCM-Ergebniscaches. UTF-8 und die Zeichen-/Akzenttabellen liegen im C-Kern. Interne Pausenkürzung verwendet keine zusätzlich eingefügten p1-Tags.
- Warteschlange, Indizes und Abbruch behalten ihre bestehenden Regeln. Hochratenprofile, weibliche Impulsphase und Behauchtheit bleiben erhalten.
- Alle historischen Archivnamen und exakten unkomprimierten Inhalte bleiben im vollständigen Quellpaket erhalten; Größenlimit 512 MiB. Audio wird auch bei Prüfungen ausschließlich im RAM verarbeitet.

## Prüfstand

Der aktive deutsche Planer behält finales a samt Dauer, Präfix-/Wortbildungsregeln, ziffernweise Nachkommalesung und das späte Frageende. Die Tag-Behandlung wird an der Satzanalyse ergänzt: ausdrückliche Betonung bleibt erhalten; Stimmeneinstellungen unterbrechen die Satzanalyse nicht mehr. Der Arbeitsentwurf unter reference-apple/behavior-0.2.181/development/native-german-pending181 wird vom ausgelieferten Sprachpfad nicht verwendet. Die früheren 28 Aussprache-Prüffälle liegen unter reference-apple/behavior-0.2.104/check_user104.py.
