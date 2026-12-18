"""Conformance of the pre-dictionary C and NVDA filters, plus optional ECI audio checks."""
import argparse
import ctypes as c
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'addon'), str(ROOT / 'nvda')]
from test_speech_tags import tags

# Reconstructed example, not a capture of a Google Phone request.
CALL = 'Incoming voice call from Rahul Tomar'
MARKED = 'Incoming voice call from <say-as interpret-as="telephone">Rahul Tomar</say-as>'


def cases():
    yield MARKED, CALL
    yield '<speak xml:lang="en-US">' + MARKED + '</speak>', CALL
    yield MARKED.replace('"', "'"), CALL
    yield '<ssml:speak><ssml:voice name="a > b">李 😀</ssml:voice></ssml:speak>', '李 😀'
    yield 'a<break time = "2s"/>b', 'a b'
    yield 'a <break/>b', 'a b'
    yield 'a<break/> b', 'a b'
    yield '<speak><s>one</s><s>two</s></speak>', 'one two'
    yield '<speak><p>one</p><p>two</p></speak>', 'one two'
    yield 'you<emphasis>tube</emphasis>', 'youtube'
    yield '<speak><sub alias="another">original</sub><mark name="x"/></speak>', 'original'
    yield '<speak><audio src="unused">fallback</audio></speak>', 'fallback'
    yield '<prosody rate="fast">`vs50 text</prosody>', '`vs50 text'
    yield '<lang xml:lang="ja"><phoneme ph="a">あ</phoneme></lang>', 'あ'
    yield '<speak><T> &amp; a < b && c > d</speak>', '<T> &amp; a < b && c > d'
    yield '<break/>', ''
    yield '<speak>' * 64 + 'word' + '</speak>' * 64, 'word'
    for text in ('', 'ordinary text', 'a < b && c > d', 'std::vector<T>', '<p>text</p>',
                 '<sub>2</sub>', '<audio>code</audio>', '<abbr title="a">b</abbr>',
                 '<speak', '<speak>unclosed', 'orphan</say-as>', '<break time=2s/>',
                 '<say-as a="unterminated>word</say-as>', '<voice/> <say-as>word</prosody>',
                 '<speak></ssml:speak>', '<voice2>a</voice2>', '<x:speak>text</x:speak>',
                 '<speak><voice>word</speak></voice>', '<!-- <speak>example</speak> -->',
                 '<!DOCTYPE x><speak>test</speak>', '&lt;speak&gt;', '<speak>' * 65 + 'x' + '</speak>' * 65,
                 'say as equals telephone greater than Rahul Tomar slash say as'):
        yield text, text


def parity():
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / 'filter.so'
        subprocess.run(['cc', '-shared', '-fPIC', '-std=c11', '-Wall', '-Wextra', '-Werror',
                        '-I', ROOT / 'include', '-x', 'c', '-', '-o', path], check=True,
                       input=b'#include "reloq_ssml.h"\nsize_t run(unsigned char *s,size_t n)'
                             b'{return reloq_filter_ssml(s,n,NULL);}\n')
        native = c.CDLL(str(path)).run
        native.argtypes = [c.c_void_p, c.c_size_t]
        native.restype = c.c_size_t
        for count, (text, expected) in enumerate(cases(), 1):
            data = text.encode('utf-8')
            buf = c.create_string_buffer(data)
            n = native(buf, len(data))
            result = buf.raw[:n].decode('utf-8')
            assert result == tags.filter_ssml(text) == expected, (text, result, expected)
        print(count, 'literal SSML cases passed in C and NVDA')


def audio(path):
    from _reloq_eci_direct import DirectEciEngine, EciText, EciIndex
    ignore = 0x1037
    for encoding in ('utf8', 'cp1252'):
        engine = DirectEciEngine(path.resolve(), dialect=0x10000, encoding=encoding, native_voice=True)

        def render(text):
            pcm, indices = bytearray(), []
            assert engine.speak([EciIndex(1), text, EciIndex(2)], pcm.extend,
                                lambda index: indices.append((index, len(pcm))))
            assert pcm and [i for i, _ in indices] == [1, 2]
            return pcm, indices

        try:
            set_param = engine._dll.eciSetParam
            handle = engine._handle
            assert engine._dll.eciGetParam(handle, ignore) == 0
            raw, reference = render(MARKED), render(CALL)
            assert raw != reference
            if encoding == 'utf8':
                spelled = EciText('<break/>', character_mode=True)
                literal = render(spelled)
            assert set_param(handle, ignore, 1) == 0
            assert render(MARKED) == reference
            if encoding == 'utf8':
                assert render(spelled) == literal
            assert set_param(handle, ignore, 0) == 1
            assert render(MARKED) == raw
            print(encoding, 'literal SSML option and source indices passed')
        finally:
            engine.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path)
    args = parser.parse_args()
    parity()
    if args.library:
        audio(args.library)
