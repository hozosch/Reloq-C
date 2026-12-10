#!/usr/bin/env python3
"""Compare portable C model inference with the pinned text model specification."""
import argparse
import ctypes
from pathlib import Path
import random
import string
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_latin_oov import LEVELS, MODEL, compile_model


class Model(ctypes.Structure):
    _fields_ = [('bytes', ctypes.c_void_p), ('size', ctypes.c_size_t),
                ('rules', ctypes.c_uint32), ('labels', ctypes.c_uint32),
                ('phones', ctypes.c_uint32), ('rule_at', ctypes.c_uint32),
                ('label_at', ctypes.c_uint32), ('phone_at', ctypes.c_uint32)]


def reference_rules():
    rules = {}
    for line in MODEL.read_text(encoding='ascii').splitlines():
        if not line or line.startswith('#'):
            continue
        level, key, value = line.split('\t')
        rules[(int(level), key)] = () if value == '-' else tuple(value.split('+'))
    return rules


def reference(word, rules):
    padded = '####' + word.lower() + '####'
    result = []
    for i in range(4, len(word) + 4):
        for level, (left, right) in enumerate(LEVELS):
            value = rules.get((level, padded[i - left:i + right + 1]))
            if value is not None:
                result.extend(value)
                break
        else:
            raise ValueError('Pinned model lacks a fallback context')
    primary = False
    for i, phone in enumerate(result):
        if phone.endswith('1'):
            if primary:
                result[i] = phone[:-1] + '2'
            primary = True
    if not primary:
        first = next((i for i, p in enumerate(result) if p.endswith('2')), None)
        if first is None:
            first = next((i for i, p in enumerate(result) if p[-1:] in '012'), None)
        if first is not None:
            result[first] = result[first][:-1] + '1'
    return ' '.join(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    args = p.parse_args()
    data = args.model.read_bytes()
    expected, _ = compile_model()
    assert data == expected
    lib = ctypes.CDLL(str(args.library.resolve()))
    lib.rjp_oov_init.argtypes = [ctypes.POINTER(Model), ctypes.c_void_p, ctypes.c_size_t]
    lib.rjp_oov_init.restype = ctypes.c_int
    lib.rjp_oov_predict.argtypes = [ctypes.POINTER(Model), ctypes.c_char_p, ctypes.c_size_t,
                                    ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    lib.rjp_oov_predict.restype = ctypes.c_int
    storage = ctypes.create_string_buffer(data)
    model = Model()
    assert lib.rjp_oov_init(ctypes.byref(model), storage, len(data)) == 1
    assert model.rules == 39055 and model.labels == 141 and model.phones == 69
    for size in (0, 1, 7, 71, len(data) - 1):
        trial = Model()
        assert lib.rjp_oov_init(ctypes.byref(trial), storage, size) == 0
    for offset in (0, 8, 12, 16, 20, 24, 28, 32, 36, 40):
        corrupt = bytearray(data)
        corrupt[offset] ^= 0xff
        raw = ctypes.create_string_buffer(bytes(corrupt))
        trial = Model()
        assert lib.rjp_oov_init(ctypes.byref(trial), raw, len(corrupt)) == 0, offset
    corrupt = bytearray(data)
    corrupt[model.rule_at + 8] = 255
    raw = ctypes.create_string_buffer(bytes(corrupt))
    assert lib.rjp_oov_init(ctypes.byref(Model()), raw, len(corrupt)) == 0

    rules = reference_rules()
    rng = random.Random(81261211)
    words = ['he', 'windows', 'Window', 'NVDA', 'computer', 'potato',
             'bromiscar', "o'clock", 'kodexique', 'platabonga']
    with args.cmudict.open(encoding='utf8') as stream:
        available = [line.split()[0] for line in stream if line and line[0].islower()
                     and line.split()[0].isalpha() and line.split()[0].isascii()]
    words.extend(rng.sample(available, 5000))
    for _ in range(10000):
        word = ''.join(rng.choices(string.ascii_lowercase, k=rng.randrange(1, 33)))
        if rng.randrange(3) == 0:
            word = word.upper()
        words.append(word)
    output = ctypes.create_string_buffer(1024)
    written = ctypes.c_size_t()
    nonempty = 0
    for word in words:
        raw = word.encode('ascii')
        output.value = b'untouched'
        written.value = 123
        status = lib.rjp_oov_predict(ctypes.byref(model), raw, len(raw), output,
                                     len(output), ctypes.byref(written))
        wanted = reference(word, rules)
        if wanted:
            assert status == 1 and output.value.decode('ascii') == wanted, word
            assert written.value == len(wanted), word
            nonempty += 1
        else:
            assert status == 0 and written.value == 0 and output.value == b'untouched', word
    for word in ('he', 'windows', 'computer', 'bromiscar'):
        raw = word.encode('ascii')
        wanted = reference(word, rules)
        for capacity in range(len(wanted) + 1):
            output.value = b'untouched'
            written.value = 123
            status = lib.rjp_oov_predict(ctypes.byref(model), raw, len(raw), output,
                                         capacity, ctypes.byref(written))
            assert status == -1 and written.value == len(wanted) and output.value == b'untouched'
        assert lib.rjp_oov_predict(ctypes.byref(model), raw, len(raw), output,
                                   len(wanted) + 1, ctypes.byref(written)) == 1
        assert output.value.decode('ascii') == wanted
    for raw in (b'', b"'word", b"word'", b'bad-thing', b'abc\x00def', b'\xffa', b'a' * 4097):
        output.value = b'untouched'
        written.value = 123
        status = lib.rjp_oov_predict(ctypes.byref(model), raw, len(raw), output,
                                     len(output), ctypes.byref(written))
        assert status == 0 and written.value == 0 and output.value == b'untouched', raw[:20]
    print(f'Independent word model: {len(words)} C/text-model comparisons, '
          f'{nonempty} nonempty; corrupted data and buffer checks passed')


if __name__ == '__main__':
    main()
