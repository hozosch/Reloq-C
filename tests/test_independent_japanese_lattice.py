#!/usr/bin/env python3
"""Compare independent native lattice search with exhaustive small graphs."""
import argparse
import ctypes
from functools import lru_cache
from pathlib import Path
import random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OK, NO_PATH, SMALL, INVALID = range(4)
BAD_CONNECTION = 5
CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
                            ctypes.c_uint32, ctypes.POINTER(ctypes.c_int32))


class Candidate(ctypes.Structure):
    _fields_ = [('start', ctypes.c_uint32), ('end', ctypes.c_uint32),
                ('left', ctypes.c_uint32), ('right', ctypes.c_uint32),
                ('word_cost', ctypes.c_int32), ('payload', ctypes.c_uint32)]


class Workspace(ctypes.Structure):
    _fields_ = [('by_start', ctypes.c_void_p), ('by_end', ctypes.c_void_p),
                ('next_start', ctypes.c_void_p), ('next_end', ctypes.c_void_p),
                ('previous', ctypes.c_void_p), ('score', ctypes.c_void_p),
                ('positions_capacity', ctypes.c_size_t),
                ('candidates_capacity', ctypes.c_size_t)]


def open_library(folder, provided=None):
    target = provided.resolve() if provided else folder / 'independent-japanese-lattice.so'
    if provided is None:
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-pedantic', '-shared', '-fPIC',
                        str(ROOT / 'experiments/independent_japanese_lattice.c'),
                        '-o', str(target)], check=True)
    lib = ctypes.CDLL(str(target))
    lib.reloq_jp_lattice_solve.argtypes = [ctypes.POINTER(Workspace), ctypes.c_size_t,
        ctypes.POINTER(Candidate), ctypes.c_size_t, CALLBACK, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_size_t), ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_int64)]
    lib.reloq_jp_lattice_solve.restype = ctypes.c_int
    lib.reloq_jp_lattice_dispose.argtypes = [ctypes.POINTER(Workspace)]
    return lib


def oracle(text_length, candidates, matrix):
    @lru_cache(None)
    def search(position, previous_right):
        if position == text_length:
            return matrix[previous_right][0]
        options = []
        for node in candidates:
            if node.start == position:
                suffix = search(node.end, node.right)
                if suffix is not None:
                    options.append(matrix[previous_right][node.left] + node.word_cost + suffix)
        return min(options) if options else None
    return search(0, 0)


def test(lib):
    workspace = Workspace()
    checks = 0
    rng = random.Random(81072026)
    try:
        for iteration in range(5000):
            length = rng.randrange(1, 7)
            matrix = [[rng.randrange(-40, 41) for _ in range(4)] for _ in range(4)]
            nodes = []
            for i in range(rng.randrange(0, 13)):
                start = rng.randrange(length)
                end = rng.randrange(start + 1, length + 1)
                nodes.append(Candidate(start, end, rng.randrange(4), rng.randrange(4),
                                       rng.randrange(-100, 101), i))
            array = (Candidate * len(nodes))(*nodes)
            @CALLBACK
            def connection(_context, right, left, out):
                if right >= 4 or left >= 4:
                    return 0
                out[0] = matrix[right][left]
                return 1
            expected = oracle(length, nodes, matrix)
            path = (ctypes.c_size_t * (len(nodes) or 1))()
            needed, total = ctypes.c_size_t(), ctypes.c_int64()
            result = lib.reloq_jp_lattice_solve(ctypes.byref(workspace), length, array,
                len(nodes), connection, None, path, len(nodes), ctypes.byref(needed),
                ctypes.byref(total))
            if expected is None:
                assert result == NO_PATH, (iteration, result)
            else:
                assert result == OK and total.value == expected, (iteration, result, total.value, expected)
                position, previous, score = 0, 0, 0
                chosen = list(path[:needed.value])
                for index in chosen:
                    assert index < len(nodes)
                    node = nodes[index]
                    assert node.start == position
                    score += matrix[previous][node.left] + node.word_cost
                    position, previous = node.end, node.right
                assert position == length and score + matrix[previous][0] == expected
                again = (ctypes.c_size_t * len(nodes))()
                assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), length, array,
                    len(nodes), connection, None, again, len(nodes), ctypes.byref(needed),
                    ctypes.byref(total)) == OK
                assert list(again[:needed.value]) == chosen, 'ties must be deterministic'
                assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), length, array,
                    len(nodes), connection, None, None, 0, ctypes.byref(needed),
                    ctypes.byref(total)) == SMALL
                assert needed.value == len(chosen) and total.value == expected
            checks += 1

        @CALLBACK
        def fixed(_context, right, left, out):
            if right > 2 or left > 2:
                return 0
            out[0] = 100 if (right, left) == (2, 2) else 0
            return 1
        # A greedy choice of the first cheap word is not the cheapest path.
        nodes = (Candidate * 3)(Candidate(0, 2, 1, 1, 5, 0),
                                Candidate(0, 1, 1, 2, 0, 1),
                                Candidate(1, 2, 2, 1, 0, 2))
        path = (ctypes.c_size_t * 3)()
        needed, total = ctypes.c_size_t(), ctypes.c_int64()
        assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), 2, nodes, 3,
            fixed, None, path, 3, ctypes.byref(needed), ctypes.byref(total)) == OK
        assert needed.value == 1 and path[0] == 0 and total.value == 5
        bad = (Candidate * 1)(Candidate(0, 0, 1, 1, 0, 0))
        assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), 1, bad, 1,
            fixed, None, path, 3, ctypes.byref(needed), ctypes.byref(total)) == INVALID
        bad = (Candidate * 1)(Candidate(0, 1, 3, 1, 0, 0))
        assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), 1, bad, 1,
            fixed, None, path, 3, ctypes.byref(needed), ctypes.byref(total)) == BAD_CONNECTION
        assert lib.reloq_jp_lattice_solve(ctypes.byref(workspace), 0, None, 0,
            fixed, None, None, 0, ctypes.byref(needed), ctypes.byref(total)) == OK
        assert needed.value == 0 and total.value == 0
        assert workspace.positions_capacity and workspace.candidates_capacity
    finally:
        lib.reloq_jp_lattice_dispose(ctypes.byref(workspace))
    assert not workspace.positions_capacity and not workspace.candidates_capacity
    print(f'Independent Japanese lattice: {checks} random graphs, global paths, buffer handling and reuse passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        test(open_library(Path(directory), args.library))


if __name__ == '__main__':
    main()
