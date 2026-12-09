#!/usr/bin/env python3
"""Check the exploratory nucleus alignment, including epenthetic vowels."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_japanese_stress_projection import japanese_vowels, project

assert japanese_vowels("`[.0u.0iN.1dO.0zu]") == [(0, 'u'), (1, 'i'), (2, 'o'), (3, 'u')]
assert project([('i', 1), ('o', 0)], [(0, 'u'), (1, 'i'), (2, 'o'), (3, 'u')]) == 1
assert project([('a', 0), ('u', 1), ('aue', 0)], [(0, 'o'), (1, 'u'), (2, 'a')]) == 1
assert project([('i', 1)], []) is None
assert project([], [(0, 'u')]) is None
print('Japanese stress projection: epenthesis, primary stress and empty input passed')
