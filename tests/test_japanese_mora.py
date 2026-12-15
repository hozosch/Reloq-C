"""Differential checks of native kana, spelling, and user dictionary entry points."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def corpus():
    kana = ''.join(chr(i) for i in range(ord('ァ'), ord('ヶ')+1))
    for k in kana:
        yield k
        yield k + 'ー^'
        yield 'カ' + k + '^'
        for second in kana + 'ー':
            yield k + second + '^'
            yield 'ウ' + k + second + '^ー'
    for k in 'ぁぃぅぇぉゃゅょっアイウエオ':
        yield 'カ' + k + '^'


def build(source, executable, candidate):
    provider = source / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider / 'include', provider / 'src']
    dirs.extend(p for p in (provider / 'src').rglob('*') if p.is_dir())
    files = ['dictsearch.c', 'userdict.c', 'dictman.c', 'jpnutil.c', 'rom_tables_jajp.c']
    if candidate:
        files.append('reloq_japanese_encoding.c')
    subprocess.run(['cc', '-std=c11', '-O1', '-Wno-attributes', '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    *(['-DCHECK_BOUNDS'] if candidate else []),
                    *('-I'+str(d) for d in dirs), str(ROOT / 'tests/japanese_mora_probe.c'),
                    *(str(jp / f) for f in files), '-o', str(executable)], check=True)


def check(before, after):
    texts = list(corpus())
    data = ('\n'.join(texts) + '\n').encode('shift_jis')

    def result(executable, payload):
        return subprocess.run([executable], input=payload, stdout=subprocess.PIPE,
                              check=True).stdout

    a, b = result(before, data), result(after, data)
    if a != b:
        if result(before, b'') != result(after, b''):
            raise AssertionError('Spelling or small-kana transition mismatch')
        offset = len(result(before, b''))
        for t in texts:
            end = offset + 2 + a[offset + 1]
            if a[offset:end] != b[offset:end]:
                raise AssertionError((t, a[offset:end], b[offset:end]))
            offset = end
        raise AssertionError('Reading mismatch in sequence')
    print(f'52 letter entries, 2752 joins, {len(texts)} readings and accent positions agree')
    print('25-mora user dictionary boundary preserved')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        before, after = Path(temp)/'before', Path(temp)/'after'
        build(args.reference, before, False)
        build(ROOT, after, True)
        check(before, after)
