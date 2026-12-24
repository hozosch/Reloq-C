"""Compare Japanese readers, word classes and prosody with the release."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / 'vendor/openevv61'
JP = PROVIDER / 'rom/jajp'


def run(reference, sanitize):
    flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
             '-fno-sanitize-recover=all'] if sanitize else ['-O2']
    includes = [PROVIDER / 'include', PROVIDER / 'src']
    includes.extend(p for p in (PROVIDER/'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory() as folder:
        def lines(tree):
            binary = Path(folder) / 'probe'
            subprocess.run(['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                            '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                            *([] if tree == JP else ['-DREFERENCE', tree/'dictman.c', tree/'dictsearch.c']),
                            '-Wno-attributes', '-I'+str(tree), *('-I'+str(p) for p in includes),
                            ROOT/'tests/japanese_mora_input_probe.c', tree/'makereadable.c',
                            ROOT/'tests/japanese_token_probe.c', tree/'textnormalizer.c',
                            tree/'prosctrl.c', tree/'userdict.c',
                            tree/'rom_tables_jajp.c', JP/'jpnutil.c', JP/'reloq_japanese_encoding.c',
                            PROVIDER/'src/port/port_ral.c', '-o', binary], check=True)
            return subprocess.check_output([binary]).splitlines()
        expected = lines(reference / JP.relative_to(ROOT))
        actual = lines(JP)
        assert len(expected) == len(actual) == 575750
        for i, (before, after) in enumerate(zip(expected, actual)):
            assert before == after, (i, before, after)
        print(f'{len(actual)} Japanese annotations, tokens, user entries and prosody results matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    run(args.reference_source, args.sanitize)
