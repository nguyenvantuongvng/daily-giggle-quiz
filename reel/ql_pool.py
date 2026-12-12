"""Kho dãy "Quy luật nào đây": 5 mức, mỗi mức nhiều họ quy luật khác nhau, đáp án tự tính.
Mỗi phần tử: (dãy hiển thị, đáp án, mô tả quy luật, mức). Trong một mức, các họ xen kẽ nhau (liên tiếp không cùng họ).
Số không lớn (<= 800), quy luật có ý nghĩa, đáp án duy nhất theo quy luật được mô tả."""
import random

PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]
EN = [chr(65 + i) for i in range(26)]
VN = EN  # (English alphabet)
MAXV = 800


def _ok(vals): return all(isinstance(v, str) or 0 <= v <= MAXV for v in vals)


def _mk(full, n_show, rule, lv):
    """full = toàn bộ dãy, hiển thị n_show số đầu, đáp án là số tiếp theo."""
    if len(full) <= n_show or not _ok(full[:n_show + 1]): return None
    return (full[:n_show], full[n_show], rule, lv)


def _dsum(n): return sum(int(c) for c in str(n))


def _level1():
    F = {k: [] for k in 'abcde'}
    for m in range(3, 10):
        for st in range(1, 7):
            F['a'].append(_mk([m * (st + i) for i in range(6)], 5, f'multiples of {m}: add {m} each time', 1))
    for a in range(40, 100, 7):
        for d in (4, 6, 7, 8, 9):
            F['b'].append(_mk([a - d * i for i in range(6)], 5, f'subtract {d} each time', 1))
    for a in (1, 2, 3, 4, 5):
        for q in (2, 3):
            F['c'].append(_mk([a * q ** i for i in range(7)], 5, f'multiply by {q} each time', 1))
    for st in range(0, 10):
        for d in (2, 3):
            F['d'].append(_mk([EN[st + d * i] for i in range(6) if st + d * i < 26], 4, f'letters of the alphabet, skipping {d - 1} each time', 1))
    for a in range(5, 40, 6):
        F['e'].append(_mk([a, a + 1, a + 3, a + 6, a + 10, a + 15], 5, 'add 1, then 2, then 3, then 4, then 5…', 1))
    return F


def _level2():
    F = {k: [] for k in 'abcdef'}
    for a in range(1, 10):
        for d in (1, 2, 3):
            s = [a]
            for i in range(6): s.append(s[-1] + d + i)
            F['a'].append(_mk(s, 5, f'add {d}, then {d + 1}, then {d + 2}, then {d + 3}… (the amount grows by 1 each time)', 2))
    for a, m, c in [(1, 2, 1), (2, 2, 1), (1, 2, -1), (3, 2, -1), (1, 3, 1), (2, 3, -1), (1, 3, -1), (4, 2, -2), (2, 3, 1), (1, 4, 1)]:
        s = [a]
        for i in range(6): s.append(s[-1] * m + c)
        F['b'].append(_mk(s, 5, f'multiply by {m}, then {"add" if c > 0 else "subtract"} {abs(c)}', 2))
    for i0 in range(0, 12):
        F['c'].append(_mk(PRIMES[i0:i0 + 7], 5, 'consecutive prime numbers', 2))
    for a in range(1, 8): F['d'].append(_mk([(a + i) ** 2 for i in range(7)], 5, 'consecutive square numbers', 2))
    for a in range(1, 4): F['d'].append(_mk([(a + i) ** 3 for i in range(7)], 4, 'consecutive cube numbers', 2))
    for a in range(1, 8): F['d'].append(_mk([(a + i) * (a + i + 1) // 2 for i in range(7)], 5, 'triangular numbers (1, 3, 6, 10…)', 2))
    for c in (1, 2, 3, -1, -2, 0):
        for a in range(1, 4): F['e'].append(_mk([(a + i) ** 2 + c for i in range(7)], 5, f'the nth number is n² {"+" if c > 0 else "−"} {abs(c)} (starting at n = {a})' if c else f'n² (starting at n = {a})', 2))
    for a in range(1, 6): F['f'].append(_mk([(a + i) * (a + i + 1) for i in range(7)], 5, 'product of two consecutive numbers: 1×2, 2×3, 3×4…', 2))
    return F


def _level3():
    F = {k: [] for k in 'abcde'}
    for x in range(1, 5):
        for y in range(2, 9):
            if x != y:
                s = [x, y]
                while len(s) < 8: s.append(s[-1] + s[-2])
                F['a'].append(_mk(s, 6, 'each number is the sum of the two before it', 3))
    for a in (1, 2, 3, 4, 5, 6):
        for d1 in (2, 3, 4):
            for b, d2 in ((30, -3), (25, -2), (40, -4), (12, 3), (50, -5)):
                s = []
                for i in range(4): s += [a + d1 * i, b + d2 * i]
                F['b'].append(_mk(s, 6, f'two interleaved sequences: odd positions go up by {d1}, even positions {"go down" if d2 < 0 else "go up"} by {abs(d2)}', 3))
    for a, o1, o2 in [(1, ('x', 2), ('+', 1)), (2, ('x', 2), ('-', 1)), (1, ('x', 3), ('+', 2)), (3, ('+', 2), ('x', 2)), (2, ('+', 3), ('x', 2)), (1, ('+', 2), ('x', 3)),
                      (4, ('-', 1), ('x', 2)), (2, ('x', 2), ('+', 3)), (1, ('x', 2), ('+', 2)), (5, ('+', 1), ('x', 3))]:
        s = [a]
        for i in range(7):
            op, v = o1 if i % 2 == 0 else o2
            s.append(s[-1] * v if op == 'x' else s[-1] + v if op == '+' else s[-1] - v)
        nm = lambda o: f'multiply by {o[1]}' if o[0] == 'x' else f'add {o[1]}' if o[0] == '+' else f'subtract {o[1]}'
        F['c'].append(_mk(s, 6, f'{nm(o1)}, then {nm(o2)}, and repeat', 3))
    for a in range(1, 30, 2):
        s = [a]
        for i in range(7): s.append(s[-1] + _dsum(s[-1]))
        F['d'].append(_mk(s, 6, 'add the sum of the digits of the previous number', 3))
    for st in range(0, 18, 2):
        for d in (2, 3):
            L = [VN[st + d * i] for i in range(6) if st + d * i < len(VN)]
            F['e'].append(_mk(L, 4, f'letters of the alphabet, skipping {d - 1} each time', 3))
    return F


def _level4():
    F = {k: [] for k in 'abcdef'}
    for a in range(2, 7):
        s = [a]; d = 1
        for i in range(7): s.append(s[-1] + d); d *= 2
        F['a'].append(_mk(s, 6, 'add 1, then 2, then 4, then 8… (the amount doubles each time)', 4))
    for st in [(1, 1, 1), (0, 1, 1), (1, 1, 2), (1, 2, 3), (2, 1, 1), (1, 0, 1), (0, 0, 1), (1, 2, 2), (2, 2, 1), (0, 1, 2), (1, 3, 2)]:
        s = list(st)
        while len(s) < 9: s.append(s[-1] + s[-2] + s[-3])
        F['b'].append(_mk(s, 6, 'each number is the sum of the three before it', 4))
    for a in range(1, 6):
        for q in (2, 3):
            for b, d in ((40, -3), (30, -2), (60, -5), (9, 4)):
                s = []
                for i in range(4): s += [a * q ** i, b + d * i]
                F['c'].append(_mk(s, 6, f'two interleaved sequences: odd positions multiply by {q}, even positions {"go down" if d < 0 else "go up"} by {abs(d)}', 4))
    for a in (2, 3, 4, 5, 6, 7):
        s = [a]
        for i in range(1, 7): s.append(s[-1] * 2 - i)
        F['d'].append(_mk(s, 5, 'double, then subtract 1, then 2, then 3…', 4))
    for a in range(1, 7):
        F['e'].append(_mk([(a + i) ** 3 - (a + i) for i in range(7)], 5, 'the nth number is n³ − n (starting at n = ' + str(a) + ')', 4))
        F['e'].append(_mk([(a + i) ** 3 + 1 for i in range(7)], 5, 'the nth number is n³ + 1 (starting at n = ' + str(a) + ')', 4))
    for st in range(0, 12):
        a = PRIMES[st]
        F['f'].append(_mk([x for i in range(5) for x in (PRIMES[st + i], PRIMES[st + i] * 2)][:7], 6, 'alternating: a prime number, then double it', 4))
    return F


def _level5():
    F = {k: [] for k in 'abcdefg'}
    F['a'].append(_mk([1, 1, 2, 6, 24, 120, 720], 5, 'multiply by 1, then 2, then 3, then 4, then 5… (factorials)', 5))
    F['a'].append(_mk([1, 2, 6, 24, 120, 720], 4, 'multiply by 2, then 3, then 4, then 5… (factorials)', 5))
    F['a'].append(_mk([2, 2, 4, 12, 48, 240], 5, 'multiply by 1, then 2, then 3, then 4, then 5…', 5))
    F['a'].append(_mk([3, 3, 6, 18, 72, 360], 5, 'multiply by 1, then 2, then 3, then 4, then 5…', 5))
    for a in range(1, 5):
        F['b'].append(_mk([sum((a + j) ** 2 for j in range(i + 1)) for i in range(7)], 5, f'running total of consecutive squares starting from {a}²', 5))
    F['b'].append(_mk([sum((1 + j) ** 3 for j in range(i + 1)) for i in range(6)], 4, 'running total of cubes 1³, 2³, 3³…', 5))
    F['b'].append(_mk([sum((j + 1) * (j + 2) // 2 for j in range(i + 1)) for i in range(7)], 5, 'running total of triangular numbers 1, 3, 6, 10…', 5))
    for c in (1, 2, 3):
        F['c'].append(_mk([2 ** i - c * i for i in range(1, 9)] if c < 3 else [2 ** i - c * i for i in range(4, 12)], 5, f'the nth number is 2ⁿ − {c}n' if c < 3 else 'the nth number is 2ⁿ − 3n (starting at n = 4)', 5))
        F['c'].append(_mk([2 ** i + c * i for i in range(1, 9)], 5, f'the nth number is 2ⁿ + {c}n', 5))
    for k in range(1, 7):
        F['d'].append(_mk([f'{(k + i)}{EN[k - 1 + i]}' for i in range(6)], 4, 'the number goes up by 1 and the letter moves to the next one (A, B, C…)', 5))
        F['d'].append(_mk([f'{EN[k - 1 + 2 * i]}{2 * (k + i)}' for i in range(6) if k - 1 + 2 * i < 26], 4, 'the letter skips one each time and the number goes up by 2', 5))
    for s0 in range(1, 7):
        for a, b, c in ((2, 3, 1), (3, 2, 1), (1, 2, 1), (4, 2, 3)):
            s = [s0]
            for i in range(8):
                s.append(s[-1] + a if i % 3 == 0 else s[-1] * b if i % 3 == 1 else s[-1] - c)
            F['e'].append(_mk(s, 7, f'add {a}, multiply by {b}, subtract {c}, then repeat', 5))
    for a in range(1, 6):
        for d in (1, 2):
            s = [a]
            for i in range(7): s.append(s[-1] + (i + 1) ** 2 * d)
            F['f'].append(_mk(s, 6, 'add ' + ', then '.join(str((i + 1) ** 2 * d) for i in range(4)) + '… (square numbers' + (' doubled)' if d == 2 else ')'), 5))
    for st in range(0, 6):
        F['g'].append(_mk([PRIMES[st + i] + (i + 1) for i in range(7)], 5, 'consecutive prime numbers, plus 1, then 2, then 3, then 4…', 5))
    return F


_BUILD = {0: _level1, 1: _level2, 2: _level3, 3: _level4, 4: _level5}


_CACHE = {}
PATTERN = [2, 3, 1, 4, 3, 5, 4, 2]  # mức hiển thị theo lượt (1..5): mức 1 ít nhất, mức 3-4 nhiều


def pool(k):
    if not _CACHE:
        seen = set()
        for kk in range(5): _CACHE[kk] = _pool(kk, seen)
    return _CACHE[k]


def _pool(k, gseen):
    """Kho mức k (0..4): các họ xen kẽ nhau, mỗi họ xáo cố định; không trùng (dãy, đáp án)."""
    F = _BUILD[k]()
    rnd = random.Random(7000 + k)
    fam = []
    for name in sorted(F):
        L = [x for x in F[name] if x]; seen = set(); U = []
        for x in L:
            key = (str(x[0][0]), str(x[1]))
            k2 = ('L', str(x[0][-1]), str(x[1]))
            if key not in seen and key not in gseen and k2 not in gseen: seen.add(key); seen.add(k2); U.append(x)
        rnd.shuffle(U); fam.append(U)
    for U in fam:
        for x in U: gseen.add((str(x[0][0]), str(x[1]))); gseen.add(('L', str(x[0][-1]), str(x[1])))
    out = []
    while any(fam):
        for U in sorted([u for u in fam if u], key=lambda u: -len(u)):
            out.append(U.pop())
    # tránh hai dãy liền nhau cùng số đầu
    for i in range(1, len(out)):
        if str(out[i][0][0]) == str(out[i - 1][0][0]):
            for j in range(i + 1, len(out)):
                if str(out[j][0][0]) != str(out[i - 1][0][0]): out[i], out[j] = out[j], out[i]; break
    return out
