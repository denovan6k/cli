"""Check that the refactored legacy modules behave exactly like the originals.

Run from /mnt/project-files/refactor:
    python3 tests/test_legacy_equivalence.py <dir holding the original httpie/legacy/*.py>

Both versions get the same inputs (fresh deep copies each). The test compares
return values, the in-place mutation of the inputs, and every warning sent to
the session, across random and hand-picked cases.
"""
import copy
import importlib.util
import random
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def load(pkg_name, legacy_dir):
    pkg = types.ModuleType(pkg_name)
    pkg.__path__ = [str(legacy_dir)]
    sys.modules[pkg_name] = pkg
    mods = {}
    for name in ('v3_1_0_session_cookie_format', 'v3_2_0_session_header_format'):
        spec = importlib.util.spec_from_file_location(f'{pkg_name}.{name}', legacy_dir / f'{name}.py')
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        mods[name] = mod
    return mods


class FakeSession:
    def __init__(self, is_anonymous, bound_host='pie.dev:8080', session_id='my-session'):
        self.is_anonymous = is_anonymous
        self.bound_host = bound_host
        self.session_id = session_id
        self.warnings = []

    def warn_legacy_usage(self, warning):
        self.warnings.append(warning)


def rand_cookies(rng):
    def cookie_body():
        body = {'value': rng.choice(['a', 'b', ''])}
        if rng.random() < 0.6:
            body['domain'] = rng.choice(['', 'pie.dev', None])
        if rng.random() < 0.3:
            body['path'] = '/'
        return body
    names = [rng.choice(['sid', 'csrf', 'x', 'y']) for _ in range(rng.randint(0, 5))]
    if rng.random() < 0.5:  # old dict layout
        return {n: cookie_body() for n in names}
    return [{'name': n, **cookie_body()} for n in names]


def rand_headers(rng):
    names = [rng.choice(['Accept', 'X-Foo', 'accept', 'User-Agent']) for _ in range(rng.randint(0, 5))]
    if rng.random() < 0.5:
        return {n: rng.choice(['1', '2', '']) for n in names}
    return [{'name': n, 'value': rng.choice(['1', '2', ''])} for n in names]


def run(fn, *args, **kwargs):
    """Call fn and return its result, or the exception's type and message."""
    try:
        return ('ok', fn(*args, **kwargs))
    except Exception as e:
        return ('raise', type(e).__name__, str(e))


def compare_pre(orig, new, value, anonymous):
    s1, s2 = FakeSession(anonymous), FakeSession(anonymous)
    v1, v2 = copy.deepcopy(value), copy.deepcopy(value)
    r1, r2 = run(orig.pre_process, s1, v1), run(new.pre_process, s2, v2)
    assert r1 == r2, (r1, r2)
    assert v1 == v2, (v1, v2)
    assert s1.warnings == s2.warnings, (s1.warnings, s2.warnings)
    return r1, s1.warnings


def compare_post(orig, new, items, original_type):
    i1, i2 = copy.deepcopy(items), copy.deepcopy(items)
    r1 = run(orig.post_process, i1, original_type=original_type)
    r2 = run(new.post_process, i2, original_type=original_type)
    assert r1 == r2, (r1, r2)
    assert i1 == i2, (i1, i2)
    if r1[0] == 'ok':
        assert type(r1[1]) is type(r2[1])
        assert (r1[1] is i1) == (r2[1] is i2)  # list layout returned as-is (same object)
        if isinstance(r1[1], dict):
            assert list(r1[1]) == list(r2[1])  # key order too


def main(original_dir):
    orig = load('orig_legacy', Path(original_dir))
    new = load('new_legacy', HERE / 'httpie' / 'legacy')
    rng = random.Random(6431)
    checks = 0
    warned = 0
    for name, gen in (('v3_1_0_session_cookie_format', rand_cookies),
                      ('v3_2_0_session_header_format', rand_headers)):
        o, n = orig[name], new[name]
        # Public constants are unchanged.
        for attr in dir(o):
            if attr.isupper():
                assert getattr(o, attr) == getattr(n, attr), attr
        cases = [gen(rng) for _ in range(3000)] + [{}, []]
        for value in cases:
            for anonymous in (True, False):
                result, warnings = compare_pre(o, n, value, anonymous)
                warned += bool(warnings)
                checks += 1
                if result[0] == 'ok':
                    for t in (dict, list, type(None), str):
                        compare_post(o, n, result[1], t)
                        checks += 1
        # Duplicate names: last value wins in both.
        dup = [{'name': 'A', 'value': '1'}, {'name': 'A', 'value': '2'}] if 'header' in name else \
              [{'name': 'A', 'value': '1'}, {'name': 'A', 'value': '2'}]
        compare_post(o, n, dup, dict)
        checks += 1
    print(f'OK: {checks} comparisons, {warned} of them issued a warning; outputs, mutations and warnings identical.')


if __name__ == '__main__':
    main(sys.argv[1])
