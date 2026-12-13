"""Optional batched phoneme capture from a separately built OpenEVV probe.

This is a research comparison helper, not a model or runtime dependency.
The engine is reused between utterances; validate its results against fresh
single-utterance probes for the corpus and contexts under investigation.
"""
import subprocess

from compare_japanese_openevv import extract


def openevv_batch_phonemes(probe, requests, timeout=300):
    """Capture [(mode, text), ...], where mode is 'p' or 'pa'."""
    rows = []
    for mode, value in requests:
        if mode not in ('p', 'pa') or not isinstance(value, str):
            raise ValueError('Invalid batch mode or text')
        raw = value.encode('shift_jis')
        if not raw or len(raw) > 16382 or any(c in raw for c in (0, 9, 10, 13)):
            raise ValueError('Invalid batch input bytes')
        rows.append((b'a' if mode == 'pa' else b'p') + b'\t' + raw + b'\n')
    if not rows:
        return []
    process = subprocess.run([str(probe.resolve())], input=b''.join(rows),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             timeout=timeout, check=True)
    lines = process.stdout.decode('ascii').splitlines()
    if len(lines) != len(rows):
        raise ValueError('Batch probe returned an unexpected number of replies')
    result = [extract(line) for line in lines]
    if any(not value for value in result):
        raise ValueError('Batch probe returned empty phonemes')
    return result
