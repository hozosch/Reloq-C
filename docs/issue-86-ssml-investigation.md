# Issue 86: SSML tag skipping

The issue requests an option to skip SSML or XML-like tags before dictionary
processing, similar to Code Factory. An earlier release note on the official
[Code Factory Android Play listing](https://play.google.com/store/apps/details?id=com.codefactoryglobal.eloquencetts)
described a skip-SSML-tags option enabled by default; the listing can change
as new versions are released. It did not specify the parsing order, how tag content is treated, how broken
markup is handled, or whether ordinary HTML tags are included. No more detailed
official description of this particular option was located. Do not equate
every angle-bracket expression with an SSML tag, and do not infer Windows
product behavior from the Android release note.

The W3C [SSML specification](https://www.w3.org/TR/speech-synthesis11/)
describes directives for a processor that *interprets* SSML. For example,
`<sub alias="doctor">Dr.</sub>` can replace the content with the alias, while
`<break time="1s"/>` requests a pause. Simply removing markup and keeping
text would instead retain `Dr.` and would not execute that pause; neither
choice is established as Code Factory's behavior by the release note. HTML
and SSML are different languages, despite sharing XML-like notation.

The distinction between dictionaries matters. Stock NVDA's `speech.processText`
applies `speechDictHandler.processText` and symbol processing before queuing
speech for the synth driver (`addon/testdata/nvda/speech/speech.py`). A filter
inside ReLoq's driver or ECI core would therefore run after NVDA's global
speech dictionary, not before it. It could precede ReLoq's own dictionary;
whether a host has already changed the text depends on the platform and
caller. Android's service obtains a `CharSequence` from the synthesis request;
SAPI supplies speech fragments and also has a separate dictionary path.

An optional ReLoq feature needs explicit tests and product semantics for text
inside tags, nested elements, self-closing tags, quoted `>` inside attributes,
fragments, malformed markup, entities, ordinary comparisons such as `a < b`,
indexes, and toggling the setting off for people reading source code. It must
also define how it interacts with the caller's own symbol processing and
dictionaries. These are implementation questions; the release note is not
enough evidence to claim a specific answer.
