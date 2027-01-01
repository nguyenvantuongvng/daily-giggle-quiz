# -*- coding: utf-8 -*-
"""Nhạc nền tự tổng hợp và tiếng đếm giờ dồn dập cho "Tìm emoji khác biệt" (không dùng tệp ngoài, không bản quyền)."""
import numpy as np

SR = 44100


def _t(sec): return np.arange(int(sec * SR)) / SR


def _hz(m): return 440.0 * 2 ** ((m - 69) / 12)


def _add(out, x, at):
    s = int(at * SR)
    if s < 0 or s >= len(out): return
    out[s:s + len(x)] += x[:len(out) - s]


def _pluck(f, dur=0.28, g=0.30):
    tt = _t(dur)
    x = np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(4 * np.pi * f * tt) + 0.18 * np.sin(6 * np.pi * f * tt)
    return x * np.minimum(1, tt / 0.004) * np.exp(-tt * 9) * g


def _bass(f, dur=0.45, g=0.42):
    tt = _t(dur)
    x = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt)
    return x * np.minimum(1, tt / 0.012) * np.exp(-tt * 3.2) * g


def _kick(g=0.55):
    tt = _t(0.2); f = 45 + 110 * np.exp(-tt * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 20) * g


def _hat(rng, g=0.10, dur=0.05):
    tt = _t(dur); n = rng.standard_normal(len(tt)); n = np.diff(n, prepend=0)
    return n * np.exp(-tt * 85) * g


def _clap(rng, g=0.20):
    tt = _t(0.14); n = rng.standard_normal(len(tt)); n = n - np.convolve(n, np.ones(8) / 8, 'same')
    return n * np.exp(-tt * 36) * g


def _pad(notes, dur, g=0.05):
    tt = _t(dur); x = sum(np.sin(2 * np.pi * _hz(m) * tt) + np.sin(2 * np.pi * _hz(m) * 1.004 * tt) for m in notes)
    a = np.minimum(1, tt / 0.25) * np.minimum(1, (dur - tt) / 0.25)
    return x * a * g


STYLE = 0  # số "phong cách" của video (show.build đặt theo loạt + số thứ tự) -> mỗi video một cách phối khác nhau

PROGS_MAJ = [[(0, 'M'), (9, 'm'), (5, 'M'), (7, 'M')], [(0, 'M'), (5, 'M'), (9, 'm'), (7, 'M')], [(0, 'M'), (4, 'm'), (5, 'M'), (7, 'M')],
             [(5, 'M'), (0, 'M'), (7, 'M'), (0, 'M')], [(9, 'm'), (5, 'M'), (0, 'M'), (7, 'M')], [(0, 'M'), (5, 'M'), (0, 'M'), (7, 'M')], [(0, 'M'), (7, 'M'), (9, 'm'), (5, 'M')]]
PROGS_MIN = [[(9, 'm'), (5, 'M'), (0, 'M'), (4, 'M')], [(9, 'm'), (7, 'M'), (5, 'M'), (4, 'M')], [(9, 'm'), (2, 'm'), (4, 'M'), (9, 'm')], [(9, 'm'), (0, 'M'), (7, 'M'), (5, 'M')]]
ARPS = [[0, 1, 2, 3], [0, 2, 1, 3], [3, 2, 1, 0], [0, 2, 3, 2], [0, 1, 2, 1], [0, 3, 2, 1]]


def _bell(f, dur=0.5, g=0.26):
    tt = _t(dur); x = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt) + 0.25 * np.sin(2 * np.pi * f * 5.4 * tt)
    return x * np.minimum(1, tt / 0.003) * np.exp(-tt * 6) * g


def _marimba(f, dur=0.3, g=0.34):
    tt = _t(dur); x = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 4 * tt) * np.exp(-tt * 40)
    return x * np.minimum(1, tt / 0.002) * np.exp(-tt * 14) * g


def _soft(f, dur=0.3, g=0.20):
    tt = _t(dur); x = np.sin(2 * np.pi * f * tt) + np.sin(6 * np.pi * f * tt) / 3 + np.sin(10 * np.pi * f * tt) / 5
    return x * np.minimum(1, tt / 0.01) * np.exp(-tt * 7) * g


def section(sec, bpm, minor=False, key=0, dens=1, clap=False, seed=0):
    """Một đoạn nhạc dài `sec` giây: bass + hợp âm nền + arpeggio (+ giai điệu) + trống.
    dens: 1 = móc đơn, 2 = móc kép (dồn dập). Chuỗi hợp âm, kiểu rải, âm sắc, tông, nhịp, trống và giai điệu đổi theo STYLE nên ít lặp giữa các video."""
    import random as _r
    rs = _r.Random(STYLE * 7919 + seed * 104729 + 13); rng = np.random.default_rng(STYLE * 31 + seed)
    n = int(sec * SR); out = np.zeros(n + SR)
    bpm = bpm * rs.uniform(0.93, 1.07); key = key + rs.choice([-5, -3, -1, 0, 2, 3, 5, 6]); beat = 60.0 / bpm
    prog = rs.choice(PROGS_MIN if minor else PROGS_MAJ); arp = rs.choice(ARPS); voice = rs.choice([_pluck, _bell, _marimba, _soft])
    bass_mode = rs.randrange(3); kick_all = rs.random() < 0.6; swing = rs.choice([0.0, 0.0, 0.10]); lead = rs.random() < 0.55
    pent = [0, 2, 4, 7, 9] if not minor else [0, 3, 5, 7, 10]; motif = [rs.choice(pent) for _ in range(4)]
    b = 0
    while b * beat < sec:
        bar = b // 4; off, q = prog[bar % 4]; root = 60 + key + off; third = root + (3 if q == 'm' else 4); fifth = root + 7
        tones = [root, third, fifth, root + 12]; t = b * beat
        if b % 4 == 0: _add(out, _pad([root - 12, third - 12, fifth - 12], min(4 * beat, sec - t + 0.3)), t)
        bn = (root - 24 if b % 2 == 0 else fifth - 24) if bass_mode == 0 else (root - 24 if b % 2 == 0 else root - 12) if bass_mode == 1 else root - 24
        _add(out, _bass(_hz(bn)), t)
        if bass_mode == 2 and b % 4 == 3: _add(out, _bass(_hz(fifth - 24), 0.25), t + beat / 2)
        steps = 4 if dens == 2 else 2
        for h in range(steps):
            note = tones[arp[(b * steps + h) % 4]] + (12 if (b % 8 >= 4 and dens == 2) else 0)
            _add(out, voice(_hz(note)), t + h * beat / steps + (swing * beat / steps if h % 2 else 0))
        if lead and bar % 2 == 1 and b % 4 in (0, 1, 2, 3):
            nn = root + 12 + motif[b % 4]; _add(out, _bell(_hz(nn + 12), 0.45, 0.16), t + beat / 2)
        if kick_all or b % 2 == 0: _add(out, _kick(), t)
        _add(out, _hat(rng), t + beat / 2 + swing * beat / 2)
        if dens == 2: _add(out, _hat(rng, 0.07), t + beat / 4); _add(out, _hat(rng, 0.07), t + 3 * beat / 4)
        if clap and b % 2 == 1: _add(out, _clap(rng), t)
        b += 1
    out = out[:n]; mx = np.max(np.abs(out)) or 1.0
    fade = int(0.03 * SR); out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return out / mx * 0.9


def odd_bgm(levels, t_end, total, speak, gain=0.20):
    """Nhạc nền theo màn: nhịp nhanh dần, đến màn cuối chuyển sang giọng thứ căng thẳng. Hạ nhỏ khi Mèo/Robot đang nói."""
    out = np.zeros(int(total * SR) + SR)
    plan = [(levels[0]['t0'], levels[1]['t0'], 104, False, 0, 1, False), (levels[1]['t0'], levels[2]['t0'], 112, False, 2, 1, False),
            (levels[2]['t0'], levels[3]['t0'], 122, False, 4, 1, True), (levels[3]['t0'], t_end, 132, True, 0, 2, True),
            (t_end, total, 108, False, 0, 1, False)]
    for k, (a, b, bpm, minor, key, dens, clap) in enumerate(plan):
        x = section(b - a, bpm, minor, key, dens, clap, seed=k)
        if k == len(plan) - 1: x = x * np.linspace(1, 0.2, len(x))
        _add(out, x, a)
    mask = np.zeros(len(out))
    for who in speak:
        for a, b in speak[who]: mask[int(a * SR):int(b * SR)] = 1
    k = int(0.08 * SR); mask = np.convolve(mask, np.ones(k) / k, 'same')
    return (out * (1 - 0.55 * mask) * gain)[:int(total * SR)]


def tuan_bgm(total, speak, gain=0.22):
    """Nhạc nền vui vẻ, thoải mái (giọng trưởng, nhịp vừa) cho Câu hỏi của tuần; hạ nhỏ khi có người nói, vào/ra êm."""
    out = section(total, 114, False, 5, 2, True, seed=7)[:int(total * SR)]
    out = np.concatenate([out, np.zeros(max(0, int(total * SR) - len(out)))])
    n = len(out); fi, fo = int(0.8 * SR), int(1.6 * SR)
    out[:fi] *= np.linspace(0, 1, fi); out[-fo:] *= np.linspace(1, 0, fo)
    mask = np.zeros(n)
    for who in speak:
        for a, b in speak[who]: mask[int(a * SR):int(b * SR)] = 1
    k = int(0.08 * SR); mask = np.convolve(mask, np.ones(k) / k, 'same')
    return out * (1 - 0.55 * mask) * gain


def calm_bgm(total, speak, gain=0.14, seed=3):
    """Nhạc nền nhẹ nhàng, vui tai cho các loạt câu đố (nhỏ hơn để không át tiếng đếm giờ); hạ nhỏ khi có người nói, vào/ra êm."""
    x = section(total, 100, False, 0, 1, False, seed=seed)[:int(total * SR)]
    out = np.concatenate([x, np.zeros(max(0, int(total * SR) - len(x)))]); n = len(out); fi, fo = int(0.6 * SR), int(1.5 * SR)
    out[:fi] *= np.linspace(0, 1, fi); out[-fo:] *= np.linspace(1, 0, fo)
    mask = np.zeros(n)
    for who in speak:
        for a, b in speak[who]: mask[int(a * SR):int(b * SR)] = 1
    k = int(0.08 * SR); mask = np.convolve(mask, np.ones(k) / k, 'same')
    return out * (1 - 0.6 * mask) * gain


def acc_ticks(sec, final=False):
    """Tiếng đếm dồn dập: tích tắc nhanh dần, tiếng bíp cao dần ở 3 giây cuối. final=True (màn cuối): thêm tiếng tim đập và tiếng vút căng thẳng."""
    out = np.zeros(int(SR * sec)); t, k = 0.15, 0
    while t < sec - 0.08:
        p = t / sec; f = 2200 if k % 2 == 0 else 1500; tt = _t(0.035); g = 0.30 + 0.35 * p
        click = (np.sin(2 * np.pi * f * tt) * 0.7 + np.random.default_rng(k).standard_normal(len(tt)) * 0.3) * np.exp(-tt * 110) * g
        _add(out, click, t); t += 1.0 / (2.0 + 3.2 * p ** 1.6); k += 1
    for i, f in enumerate((880, 988, 1175)):  # 3 giây cuối: bíp mỗi giây, cao dần
        at = sec - 3 + i
        if at > 0.2:
            tt = _t(0.14); _add(out, np.sin(2 * np.pi * f * tt) * np.exp(-tt * 14) * 0.45, at)
    if final:
        at = 0.6
        while at < sec - 0.3:  # tim đập (thùm-thụp), nhanh dần
            for d, g in ((0, 0.55), (0.17, 0.4)):
                tt = _t(0.16); _add(out, np.sin(2 * np.pi * 58 * tt) * np.exp(-tt * 20) * g, at + d)
            at += 1.0 - 0.55 * (at / sec)
        L = min(sec, 4.5); tt = _t(L); f = 200 * (8 ** (tt / L))  # tiếng vút đi lên ở cuối
        riser = (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + np.random.default_rng(5).standard_normal(len(tt)) * 0.25) * (tt / L) ** 2 * 0.35
        _add(out, riser, sec - L)
    return out * (0.7 if final else 0.8)


def timeup(g=0.5):
    """Hết giờ ở màn cuối: tiếng trượt xuống 'ngao ngán' rồi im."""
    tt = _t(0.7); f = 700 * np.exp(-tt * 2.2)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 4) * g


def beat_loop(lead, n, b, lv=0):
    """Beat for "Say It On The Beat": lead warm-up beats + n reading beats, each b seconds long. Synthesised."""
    L = lead + n; out = np.zeros(int(SR * (L * b + 0.05))); rng = np.random.default_rng(11 + lv); key = 45 + 2 * lv
    riff = (0, 3, 7, 10, 7, 3, 5, 7)
    for k in range(L):
        at = k * b; go = k >= lead
        _add(out, _kick(0.6 if go else 0.4), at)
        if k % 2: _add(out, _clap(rng, 0.34), at)
        for h in range(2): _add(out, _hat(rng, 0.10), at + h * b / 2)
        _add(out, _bass(_hz(key + (0, 0, 5, 7)[(k // 2) % 4]), min(0.4, b), 0.30), at)
        _add(out, _marimba(_hz(key + 24 + riff[k % 8]), 0.25, 0.20), at); _add(out, _marimba(_hz(key + 24 + riff[(k + 3) % 8]), 0.2, 0.12), at + b / 2)
        if not go and k >= lead - 4: tt = _t(0.07); _add(out, np.sin(2 * np.pi * (1320 if k == lead - 1 else 880) * tt) * np.exp(-tt * 30) * 0.35, at)
    return out * 0.62
