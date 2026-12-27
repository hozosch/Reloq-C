"""Build a Linux ECI trial with freshly generated Japanese lexical tables.

Keep the generator inputs, native objects and resulting library separate
from the ordinary build. This substitutes only the three lexical tables.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / 'vendor/openevv61'
JP = PROVIDER / 'rom/jajp'
TABLES = ('japanese_words.inc', 'reloq_japanese_naist.inc', 'reloq_japanese_extensions.inc')


def stage_generator(work):
    """Provide only the encoder, Unicode readings and generation tools."""
    inputs = {
        ROOT / 'tools': ('generate_japanese_base.py', 'generate_japanese_naist.py',
                         'generate_japanese_native.py', 'generate_japanese_extensions.py',
                         'japanese_native_index.py', 'japanese_naist_components.py',
                         'japanese_naist_variants.py', 'japanese_naist_probe.c',
                         'japanese_unidic.py', 'japanese_postal.py', 'japanese_areas.py',
                         'japanese_compound_verbs.py', 'japanese_compound_nouns.py'),
        ROOT / 'data/unicode': ('kJapanese.txt', 'kJapaneseOn.txt'),
        JP: ('reloq_japanese_mora.h', 'reloq_japanese_encoding.c',
             'reloq_japanese_encoding.h', 'reloq_jis0208.inc'),
    }
    for source, files in inputs.items():
        dest = work / source.relative_to(ROOT)
        dest.mkdir(parents=True)
        for name in files:
            shutil.copyfile(source / name, dest / name)


def stage_native(work):
    """Add the native sources only after generation has finished."""
    # Use a fresh make tree. The normal include search, object names,
    # dependencies and archive can then be used without any fallback.
    for source in (ROOT / 'include', ROOT / 'src', PROVIDER / 'include',
                   PROVIDER / 'lang', PROVIDER / 'src', PROVIDER / 'rom'):
        for path in source.rglob('*'):
            if path.suffix not in ('.h', '.c', '.inc') or path.name in TABLES:
                continue
            dest = work / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    (work / 'eci').mkdir()
    shutil.copyfile(ROOT / 'eci/Makefile', work / 'eci/Makefile')
    shutil.copyfile(PROVIDER / 'Makefile.native', work / PROVIDER.relative_to(ROOT) / 'Makefile.native')
    for name in TABLES:
        shutil.copyfile(work / 'generated' / name, work / JP.relative_to(ROOT) / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path, help='NAIST-JDIC CSV')
    parser.add_argument('--unidic', type=Path, help='Optional UniDic 2.1.2 sys.dic')
    parser.add_argument('--postal', type=Path, help='Optional Japan Post KEN_ALL.CSV')
    parser.add_argument('--areas', type=Path, help='Optional e-Stat StandardAreaCode.ttl')
    parser.add_argument('--output-dir', type=Path, required=True, help='New directory for the library and tables')
    parser.add_argument('-j', '--jobs', type=int, default=2, help='Parallel make jobs')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('Use at least one build job')
    if args.areas and not args.postal:
        parser.error('--areas requires --postal')
    if args.output_dir.exists():
        parser.error('Use a new output directory')

    with tempfile.TemporaryDirectory(prefix='reloq-jp-') as tmp:
        work = Path(tmp)
        stage_generator(work)
        # Ignore PYTHONPATH and user site packages. Run the staged script
        # directly so its imports come from the isolated tools directory.
        cmd = [sys.executable, '-B', '-E', '-s', 'tools/generate_japanese_base.py',
               args.csv.resolve(), '--output-dir', 'generated']
        for name in ('unidic', 'postal', 'areas'):
            source = getattr(args, name)
            if source:
                cmd.extend(['--' + name, source.resolve()])
        subprocess.run(cmd, cwd=work, check=True)
        stage_native(work)
        library = 'libreloq_eci.so'
        subprocess.run(['make', '-C', 'eci', '-j', str(args.jobs), library], cwd=work, check=True)
        args.output_dir.mkdir(parents=True)
        for name in TABLES:
            shutil.copyfile(work / 'generated' / name, args.output_dir / name)
        shutil.copy(work / 'eci' / library, args.output_dir / library)
    print(f'Japanese trial built in {args.output_dir}')


if __name__ == '__main__':
    main()
