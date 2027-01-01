"""Brain Snack: English-language gameshow Reels for a Western audience.
Hosts: Mimi the Cat and Bolt the Robot. Series (internal kind -> public name):
  odd = Odd Emoji Out | emoji = Emoji Charades | meo = Cat's Riddles | quyluat = Pattern Pop
  dungsai = Fact or Fib | vuatv = Word Scramble | tienganh = Would You Rather
Builds the video only; make.py posts it (Facebook Reel + Story, YouTube Short)."""
import re
import subprocess, os, sys, json, math, random, subprocess, asyncio, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make as M
import music

W, H, FPS, SR, WORK = 1080, 1920, 30, M.SR, M.WORK
KIND = os.environ.get('KIND', 'meo')
C = int(os.environ.get('COUNTER', '0'))
KC = C  # number of posts already made in THIS series (picks content in order, no repeats)
CAT_VOICES = ['en-US-AriaNeural', 'en-US-JennyNeural', 'en-GB-SoniaNeural']
BOT_VOICES = ['en-US-GuyNeural', 'en-US-AndrewNeural', 'en-GB-RyanNeural']
CAT_PITCH, CAT_RATE = '+6Hz', '+6%'
BOT_FONT = 'ChakraPetch-Bold.ttf'
BOT_FILL, BOT_FG, BOT_SUB = '#10243E', '#E6FBFF', '#7FE9FF'
CAT_NAME, BOT_NAME = 'Mimi the Cat', 'Bolt the Robot'
PAGE_NAME = 'Brain Snack'

THINK = 8.0  # seconds for viewers to think (Apps Script can send data.think)

# Weekly schedule, 21 posts (3 a day; weak series paused: trivia, link, dungsai, vuatv, tienganh, cups). Slot times are Vietnam time (the Apps Script clock) chosen for US/UK prime time:
# 00:00 = 12pm ET / 9am PT / 5pm UK (lunch break), 04:00 = 4pm ET / 1pm PT / 9pm UK (after school/work), 08:00 = 8pm ET / 5pm PT (US evening peak).
# MUST match CFG in appscript/Code.gs.
WEEK_PLAN = [
    ['odd', 'emoji', 'contest'],    # Mon
    ['emoji', 'beat', 'odd'],       # Tue
    ['contest', 'matht', 'odd'],    # Wed
    ['odd', 'meo', 'emoji'],        # Thu
    ['contest', 'matht', 'beat'],   # Fri
    ['emoji', 'contest', 'beat'],   # Sat
    ['matht', 'meo', 'odd'],        # Sun
]
WEEK_EPOCH = '2026-12-14'  # a Monday
DAY_TIMES = [[(0, 0), (4, 0), (8, 0)]] * 7
KIND_VI = {'odd': 'Odd Emoji Out', 'meo': "Cat's Riddles", 'emoji': 'Emoji Charades', 'quyluat': 'Pattern Pop', 'dungsai': 'Fact or Fib?',
           'vuatv': 'Word Scramble', 'tienganh': 'Would You Rather?', 'matht': 'Math Trap', 'link': 'Word Link', 'trivia': 'Trivia Time', 'contest': 'The Big Contest', 'cups': 'Cup Shuffle', 'beat': 'Say It On The Beat'}
GUESS_DEFAULT = ('Hmm... is it a banana?', 'Hmm... is it a banana?')


def slot_kind(day, idx):
    return WEEK_PLAN[day % 7][idx]


def _epoch_day():
    import calendar
    return calendar.timegm(time.strptime(WEEK_EPOCH, '%Y-%m-%d')) // 86400


def teaser():
    """Next scheduled post as (label, series name). Times are shown as a relative hint so they work for every timezone."""
    t = time.gmtime(time.time() + 7 * 3600); now = t.tm_hour * 60 + t.tm_min
    day = int((time.time() + 7 * 3600) // 86400) - _epoch_day()
    for i, (h, m) in enumerate(DAY_TIMES[day % 7]):
        if h * 60 + m > now + 20: return 'Up next', KIND_VI[slot_kind(day, i)]
    return 'Tomorrow', KIND_VI[slot_kind(day + 1, 0)]


_DATA = {}


def load_en():
    if not _DATA:
        _DATA.update(json.load(open(os.path.join(M.ROOT, 'data', 'en_content.json'), encoding='utf8')))
        try:
            mo = json.load(open(os.path.join(M.ROOT, 'data', 'en_more.json'), encoding='utf8'))
            for k in ('riddles', 'emoji', 'facts', 'wyr', 'words'): _DATA[k] = list(_DATA.get(k, [])) + mo.get(k, [])
        except Exception as ex: print('en_more.json skipped:', ex)
    return _DATA


def truthy(v): return str(v).strip().lower() in ('1', 'true', 'yes', 'x')


# ------------------------------------------------------------------ âm thanh
def norm(x, peak=0.85):
    m = float(np.max(np.abs(x))) if len(x) else 0
    return x / m * peak if m > 1e-6 else x


def trim(x, thr=0.012):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0: return x
    return x[max(0, idx[0] - 400):min(len(x), idx[-1] + 2500)]


def say(text, voices, tag, rate='+0%', pitch='+0Hz', robot=False):
    """Đọc bằng edge-tts; lỗi thì thử giọng dự phòng (không bỏ tin)."""
    text = ' '.join(text.replace('…', '...').split())
    if M.DRY_TTS:
        return np.zeros(int(SR * max(0.9, len(text) / 15.0)))
    import edge_tts
    mp3, wav, last = f'{WORK}/{tag}.mp3', f'{WORK}/{tag}.wav', None
    for k in range(6):
        v = voices[(k // 2) % len(voices)]
        try:
            asyncio.run(edge_tts.Communicate(text, v, rate=rate, pitch=pitch).save(mp3))
            if os.path.getsize(mp3) > 1000:
                M.to_wav(mp3, wav); x = trim(M.read_wav(wav)); break
        except Exception as e:
            last = e; print('TTS lỗi', tag, v, e); time.sleep(2 + k)
    else:
        raise RuntimeError(f'TTS thất bại ({tag}): {last}')
    if robot:  # giọng hơi "máy"
        t = np.arange(len(x)) / SR
        x = 0.62 * x + 0.38 * x * np.sin(2 * np.pi * 72 * t)
    return norm(x)


def _t(d): return np.arange(int(SR * d)) / SR


def sfx_pop():
    t = _t(0.09); f = 420 + 5200 * t
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 38) * 0.5


def sfx_ting():
    t = _t(1.0)
    return sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, .5), (1975.5, .3), (2637, .2))) * np.exp(-t * 5) * 0.55


def sfx_win():
    out = np.zeros(int(SR * 0.9))
    for i, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        t = _t(0.5); n = np.sin(2 * np.pi * f * t) * np.exp(-t * 7) * 0.32
        s = int(SR * 0.085 * i); out[s:s + len(n)] += n[:len(out) - s]
    return out


def sfx_buzz():
    t = _t(0.42)
    x = sum(np.sin(2 * np.pi * 138 * k * t) / k for k in (1, 3, 5, 7))
    return x * np.minimum(1, (0.42 - t) * 30) * np.minimum(1, t * 60) * 0.22


def sfx_whoosh():
    t = _t(0.3); n = np.random.default_rng(3).standard_normal(len(t))
    n = np.convolve(n, np.ones(24) / 24, 'same')
    return n * np.sin(np.pi * t / 0.3) ** 2 * 0.9


def get_laugh(k, maxsec):
    d = os.path.join(M.ROOT, 'assets', 'laugh'); M.fetch_laughs(d)
    fs = [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(('.mp3', '.wav', '.m4a', '.ogg'))] if os.path.isdir(d) else []
    if fs:
        M.to_wav(fs[k % len(fs)], f'{WORK}/laugh.wav'); lg = M.read_wav(f'{WORK}/laugh.wav')[:int(SR * maxsec)].copy()
        n = min(len(lg), int(SR * 0.2)); lg[-n:] *= np.linspace(1, 0, n)
        print('Tiếng cười: tệp thật', os.path.basename(fs[k % len(fs)])); return norm(lg, 0.75)
    print('Tiếng cười: tổng hợp (không tải được tệp thật)')
    return M.synth_laugh(k + 5)[:int(SR * maxsec)]


class Track:
    def __init__(self): self.items, self.speak = [], {'cat': [], 'bot': []}
    def put(self, x, at, who=None):
        self.items.append((at, x, who))
        if who: self.speak[who].append((at, at + len(x) / SR))
        return at + len(x) / SR
    def mix(self, total):
        out = np.zeros(int(SR * total) + SR); env = {}
        for who in ('cat', 'bot'):
            tr = np.zeros_like(out)
            for at, x, w in self.items:
                if w == who: s = int(at * SR); tr[s:s + len(x)] += x[:len(tr) - s]
            n = int(total * FPS) + 2; step = SR // FPS
            e = np.array([np.sqrt(np.mean(tr[i * step:(i + 1) * step] ** 2) + 1e-12) for i in range(n)])
            e = e / e.max() if e.max() > 1e-4 else None
            env[who] = e
        for at, x, w in self.items:
            s = int(at * SR); out[s:s + len(x)] += x[:len(out) - s]
        return np.clip(out[:int(SR * total)], -1, 1), env


# ------------------------------------------------------------------ hình
def ease_back(p):
    p = min(1, max(0, p)); return 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2


def ease(p): p = min(1, max(0, p)); return 1 - (1 - p) ** 3


def gradient(c1, c2):
    a, b = np.array(M.hexrgb(c1), float), np.array(M.hexrgb(c2), float)
    t = np.linspace(0, 1, H)[:, None]
    col = (a * (1 - t) + b * t).astype(np.uint8)
    arr = np.repeat(col[:, None, :], W, axis=1)
    return Image.fromarray(np.dstack([arr, np.full((H, W), 255, np.uint8)]), 'RGBA')


def paste_c(canvas, im, cx, cy, scale=1.0, alpha=1.0):
    if scale <= 0.02 or alpha <= 0.02: return
    if abs(scale - 1) > 0.004:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if alpha < 0.995:
        im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)),
                           ) if 0 <= cx - im.width / 2 and cx + im.width / 2 <= W and 0 <= cy - im.height / 2 and cy + im.height / 2 <= H else _paste_clip(canvas, im, cx, cy)


def _paste_clip(canvas, im, cx, cy):
    x, y = int(cx - im.width / 2), int(cy - im.height / 2)
    tmp = Image.new('RGBA', canvas.size, (0, 0, 0, 0)); tmp.paste(im, (x, y)); canvas.alpha_composite(tmp)


def card(main, sub, fname, weight, fill, fg, subfg, w=940, maxh=620, tail=None, header=None, accent='#D6336C', top=None, max_size=88, sub_ratio=0.6):
    """Thẻ chữ bo góc (có bóng, có 'đuôi' chỉ về nhân vật đang nói). Trả về ảnh RGBA, tâm thẻ = tâm ảnh."""
    pad = 52; inner = w - 2 * pad
    hh = 70 if header else 0
    ft = M.font(M.TAGFONT, 34) if top else None
    lt = M.wrap(top, ft, inner) if top else []
    th_ = len(lt) * M.lh(ft) + 18 if top else 0
    for s in range(max_size, 30, -3):
        fm, fs = M.font(fname, s, weight), M.font(fname, max(26, int(s * sub_ratio)), weight)
        lm = M.wrap(main, fm, inner); ls = M.wrap(sub, fs, inner) if sub else []
        body = len(lm) * M.lh(fm) + ((20 + len(ls) * M.lh(fs)) if ls else 0)
        if body + hh + th_ + 2 * pad <= maxh and max(fm.getlength(x) for x in lm) <= inner: break
    h = body + hh + th_ + 2 * pad
    m, tl = 40, 56
    im = Image.new('RGBA', (w + 2 * m, h + 2 * (m + tl)), (0, 0, 0, 0))
    x0, y0 = m, m + tl
    def shape(d, dx, dy, col):
        d.rounded_rectangle((x0 + dx, y0 + dy, x0 + w + dx, y0 + h + dy), 54, fill=col)
        if tail:
            tx = x0 + (170 if tail == 'left' else w - 170) + dx
            d.polygon([(tx - 44, y0 + h + dy - 2), (tx + 44, y0 + h + dy - 2), (tx + (-60 if tail == 'left' else 60), y0 + h + tl + dy)], fill=col)
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); shape(ImageDraw.Draw(sh), 0, 14, (0, 0, 0, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im); shape(d, 0, 0, fill)
    y = y0 + pad
    if header:
        fh = M.font(M.TAGFONT, 36); tw = fh.getlength(header)
        d.rounded_rectangle((x0 + w / 2 - tw / 2 - 30, y - 8, x0 + w / 2 + tw / 2 + 30, y + 50), 29, fill=accent)
        d.text((x0 + w / 2 - tw / 2, y - 2), header, font=fh, fill='#FFFFFF'); y += hh
    if top:
        y = M.draw_lines(d, lt, ft, x0 + w / 2, y, subfg) + 18
    y = M.draw_lines(d, lm, fm, x0 + w / 2, y, fg)
    if ls: M.draw_lines(d, ls, fs, x0 + w / 2, y + 20, subfg)
    return im


def pill(text, size, fill, fg, emoji=None, fname=None, weight=None):
    f = M.font(fname or M.TAGFONT, size, weight); tw = int(f.getlength(text)); e = int(size * 1.25) if emoji else 0
    w, h = tw + e + (16 if emoji else 0) + 2 * int(size * 0.8), int(size * 1.9)
    im = Image.new('RGBA', (w + 24, h + 28), (0, 0, 0, 0))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((12, 16, 12 + w, 16 + h), h // 2, fill=(0, 0, 0, 80))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im); d.rounded_rectangle((12, 8, 12 + w, 8 + h), h // 2, fill=fill)
    x = 12 + int(size * 0.8)
    if emoji: M.paste_emoji(im, emoji, x + e / 2, 8 + h / 2, e); x += e + 16
    a, dsc = f.getmetrics(); d.text((x, 8 + (h - a - dsc) / 2), text, font=f, fill=fg)
    return im


def ring(p, num, fg, bg, r=108):
    """Vòng đếm ngược: p = phần còn lại (1→0), num = số đang hiện."""
    S = 2; R = r * S; size = (R + 16 * S) * 2
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = size // 2
    d.ellipse((c - R, c - R, c + R, c + R), fill=bg)
    d.arc((c - R, c - R, c + R, c + R), -90, -90 + 360 * p, fill=fg, width=22 * S)
    im = im.resize((size // S, size // S), Image.LANCZOS)
    f = M.font(M.TAGFONT, 120); d = ImageDraw.Draw(im); t = str(num); tw = f.getlength(t); a, ds = f.getmetrics()
    d.text((im.width / 2 - tw / 2, im.height / 2 - (a + ds) / 2 - 4), t, font=f, fill=fg)
    return im


_MC = {}


def outfit_of(who):
    """Bộ đồ theo ngày (giờ Việt Nam): Mèo và Robot mỗi ngày một kiểu, hai bạn không bao giờ trùng nhau."""
    import mascot
    n = len(mascot.OUTFITS)
    ov = os.environ.get('OUTFIT')
    day = int(ov) if ov not in (None, '') else _vn_days()
    return day % n if who == 'cat' else (day * 5 + 7) % n


def _mascot(who, ch, k, size):
    """Linh vật vẽ riêng (reel/mascot.py), lưu đệm theo cảm xúc, độ mở miệng và bộ đồ."""
    import mascot
    of = outfit_of(who)
    key = (who, ch, int(min(1.0, k) * 6), size, of)
    if key not in _MC: _MC[key] = mascot.draw(who, ch, int(min(1.0, k) * 6) / 6.0, size, of)
    return _MC[key]


# ------------------------------------------------------------------ Brain Snack look: own palettes, patterned backgrounds, show effects
BS_THEMES = [  # (font, weight, top, bottom, card fill, card text, accent, background emoji)
    ('Baloo2.ttf', 700, '#2E1065', '#C026D3', '#FFF5FF', '#3B0764', '#F59F00', '🌟🎮🎵'),
    ('Nunito.ttf', 800, '#0B1F4B', '#1D9BF0', '#F2F9FF', '#0B2A55', '#FF6B6B', '🚀🌙⭐'),
    ('Grandstander.ttf', 800, '#064E3B', '#34D399', '#F2FFF8', '#053B2E', '#FF9F1C', '🌿🦎🍀'),
    ('ChakraPetch-Bold.ttf', None, '#111827', '#7C3AED', '#F7F3FF', '#1E1B4B', '#22D3EE', '🤖⚡🔮'),
    ('Comfortaa.ttf', 700, '#FF512F', '#DD2476', '#FFF4F6', '#4A0D22', '#FFD43B', '🔥🍓🎯'),
    ('Itim.ttf', None, '#0EA5E9', '#6366F1', '#F5F8FF', '#1E2A78', '#FBBF24', '💎🧊🌀'),
    ('Lemonada.ttf', 700, '#F59E0B', '#EF4444', '#FFFAF0', '#4A1D0B', '#2563EB', '🍊🍕🎪'),
    ('Oswald.ttf', 600, '#134E4A', '#2DD4BF', '#F0FFFC', '#042F2E', '#F472B6', '🐠🐚🌊'),
    ('BeVietnamPro-ExtraBold.ttf', None, '#312E81', '#EC4899', '#FFF5FB', '#2E1065', '#FACC15', '🎡🎠🍭'),
    ('PlaypenSans.ttf', 700, '#365314', '#A3E635', '#FBFFE9', '#1A2E05', '#9333EA', '🥝🐸🏀'),
    ('Mali-Bold.ttf', None, '#0F172A', '#0EA5A4', '#EFFFFE', '#042F2E', '#F97316', '🛸👽🌌'),
    ('Baloo2.ttf', 700, '#9D174D', '#FB923C', '#FFF7F2', '#500724', '#0EA5E9', '🍉🍦🌴'),
]
PATTERN_OF = {'beat': 'dots', 'contest': 'rays', 'cups': 'rays', 'odd': 'checker', 'meo': 'stars', 'emoji': 'dots', 'dungsai': 'stripes', 'tienganh': 'split', 'vuatv': 'letters',
              'matht': 'symbols', 'link': 'rings', 'trivia': 'spot', 'quyluat': 'symbols'}
FLOAT_OF = {'beat': '🥁🎵🎶👄🗣️', 'contest': '🏆🥇🎤🏅📣', 'cups': '🥤🎯✨🎪🎲', 'odd': '🔍👀🧐💡🔦', 'meo': '🐟🧶🐾🐱🥛', 'emoji': '😎🎬🎭🎨🎤', 'dungsai': '🤔❓💭🧐📰', 'tienganh': '🤷🤯👍👎🗳',
            'vuatv': '🔤📚🧩🎓', 'matht': '➕➖➗🧮🔢', 'link': '🔗🧩🎯💡', 'trivia': '🧠🏆🎓💡🌍', 'quyluat': '🔢🧮💡🔮'}
BS_EXTRA = '🎉✨🌈🎈🥳💥'
_KIND_NOW = KIND
_ACTS, _BUBS, _FLASH = [], [], []  # character actions, speech bubbles, white flashes (filled by the series builders)


_SHC = {}


def soft_shadow(im, cx, cy, w, h, a=70):
    """Real translucent shadow (ImageDraw on RGBA would write opaque black once the frame is converted to RGB)."""
    k = (int(w), int(h), a)
    if k not in _SHC:
        t = Image.new('RGBA', (int(w) + 40, int(h) + 40), (0, 0, 0, 0)); ImageDraw.Draw(t).ellipse((20, 20, 20 + int(w), 20 + int(h)), fill=(0, 0, 0, a))
        _SHC[k] = t.filter(ImageFilter.GaussianBlur(7))
    paste_c(im, _SHC[k], cx, cy)


def act(who, t0, kind, dur=0.8): _ACTS.append((who, t0, kind, dur))
def bubble(who, t0, t1, text): _BUBS.append((who, t0, t1, text))
def flash(t0): _FLASH.append(t0)


def fin(im, t):
    """Frame-wide finishing touches (white flash on the big moments)."""
    for t0 in _FLASH:
        if t0 <= t < t0 + 0.32:
            a = int(160 * (1 - (t - t0) / 0.32)); im.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, a)))
    return im


def _spark(d, x, y, r, a):
    q = r * 0.28
    d.polygon([(x, y - r), (x + q, y - q), (x + r, y), (x + q, y + q), (x, y + r), (x - q, y + q), (x - r, y), (x - q, y - q)], fill=(255, 255, 255, a))


def deco_bg(kind, th):
    """Gradient + a pattern that is unique to each series (so every series has its own look)."""
    base = gradient(th[2], th[3]); ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    rg = random.Random(sum(map(ord, kind)) * 17 + C); pat = PATTERN_OF.get(kind, 'stars')
    if pat == 'rays':
        cx, cy, n = W / 2, 700, 20
        for i in range(0, n, 2):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            d.polygon([(cx, cy), (cx + 2600 * math.cos(a0), cy + 2600 * math.sin(a0)), (cx + 2600 * math.cos(a1), cy + 2600 * math.sin(a1))], fill=(255, 255, 255, 30))
    elif pat == 'checker':
        s_ = 135
        for r in range(H // s_ + 1):
            for c in range(W // s_ + 1):
                if (r + c) % 2 == 0: d.rectangle((c * s_, r * s_, (c + 1) * s_, (r + 1) * s_), fill=(255, 255, 255, 22))
    elif pat == 'stars':
        for _ in range(46): _spark(d, rg.uniform(0, W), rg.uniform(0, H), rg.uniform(10, 34), rg.randint(70, 140))
    elif pat == 'dots':
        for r in range(H // 64 + 1):
            for c in range(W // 64 + 2):
                rad = 4 + 14 * r / (H / 64); x, y = c * 64 + (32 if r % 2 else 0), r * 64
                d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 255, 255, 34))
    elif pat == 'stripes':
        for x in range(0, W + int(H * 0.6), 220): d.polygon([(x, 0), (x + 100, 0), (x + 100 - H * 0.6, H), (x - H * 0.6, H)], fill=(255, 255, 255, 24))
    elif pat == 'split':
        d.rectangle((0, 0, W // 2, H), fill=(25, 113, 194, 80)); d.rectangle((W // 2, 0, W, H), fill=(224, 49, 49, 80)); d.rectangle((W // 2 - 4, 0, W // 2 + 4, H), fill=(255, 255, 255, 130))
    elif pat in ('letters', 'symbols'):
        chars = 'ABCDEGHKLMNOPRSTUWY' if pat == 'letters' else '+-x/=%0123456789'; f = M.font(M.TAGFONT, 120)
        for _ in range(26): d.text((rg.uniform(-20, W - 60), rg.uniform(0, H - 120)), rg.choice(chars), font=f, fill=(255, 255, 255, 36))
    elif pat == 'rings':
        for k in range(1, 12): r = k * 150; d.ellipse((W / 2 - r, 700 - r, W / 2 + r, 700 + r), outline=(255, 255, 255, 34), width=16)
    else:  # spot: two stage-light beams
        d.polygon([(120, -20), (330, -20), (W / 2 + 160, 1250), (W / 2 - 360, 1250)], fill=(255, 255, 255, 28))
        d.polygon([(W - 120, -20), (W - 330, -20), (W / 2 - 160, 1250), (W / 2 + 360, 1250)], fill=(255, 255, 255, 28))
    base.alpha_composite(ov)
    return base


_BUBC = {}


def bubble_img(text, who, off=0):
    key = (text, who, int(off // 20))
    if key in _BUBC: return _BUBC[key]
    f = M.font(M.TAGFONT, 32); lines = M.wrap(text, f, 520); lw = max(f.getlength(x) for x in lines); h = len(lines) * M.lh(f) + 40; w = int(lw) + 64
    fill, fg, edge = ('#FFFFFF', '#3B0764', '#8E7CF8') if who == 'cat' else (BOT_FILL, BOT_FG, '#FFD84D')
    im = Image.new('RGBA', (w + 40, h + 84), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    tx = max(40, min(w - 40, w / 2 + off)) + 20
    d.rounded_rectangle((20, 14, 20 + w, 14 + h), 36, fill=fill, outline=edge, width=5)
    d.polygon([(tx - 22, 14 + h - 2), (tx + 22, 14 + h - 2), (tx + 4, 14 + h + 42)], fill=fill, outline=edge)
    d.line([(tx - 18, 14 + h), (tx + 18, 14 + h)], fill=fill, width=7)
    M.draw_lines(d, lines, f, 20 + w / 2, 14 + 20, fg)
    _BUBC[key] = im
    return im


def sfx_drumroll(dur=1.3):
    t = _t(dur); rate = 12 + 30 * (t / dur); ph = np.cumsum(rate) / SR
    hit = np.exp(-9 * np.mod(ph, 1)); n = np.random.default_rng(11).standard_normal(len(t))
    n = n - np.convolve(n, np.ones(40) / 40, 'same')
    return (0.55 * n * hit + 0.5 * np.sin(2 * np.pi * 120 * t) * hit) * (0.25 + 0.75 * (t / dur)) * 0.55


def sfx_boom():
    t = _t(0.7); return (np.sin(2 * np.pi * (70 - 25 * t) * t) * np.exp(-t * 6) * 0.7 + np.random.default_rng(5).standard_normal(len(t)) * np.exp(-t * 18) * 0.25)


BANTER_PRE = [
    ('Ooh, ooh! I know this one! ...Nope, it slipped away.', 'Bolt, the timer has not even started!'),
    ('My answer is... banana! Beep!', 'Bolt, bananas are never the answer!'),
    ('Too easy! I will only use ten percent of my brain.', 'Which ten percent, the one that works?'),
    ('Hold on, my battery needs a snack first.', 'Robots do not snack, Bolt!'),
    ('I calculated the answer! It is... buffering...', 'Please do not freeze again, Bolt!'),
    ('I am so sure, I will bet my antenna!', 'Careful, I will hold you to that!'),
    ('I bet you cannot beat me this time, Mimi!', 'Oh really? Let everyone vote!'),
    ('My sensors say it is a trick question!', 'Everything is a trick question to you!'),
    ('Can I phone a friend? My toaster knows things.', 'Bolt, your toaster only knows toast!'),
    ('I am ready! My circuits are tingling!', 'That is just static, Bolt.'),
    ('Calculating... carry the one... uh oh.', 'Nobody asked you to carry anything!'),
    ('Mimi, race you to the answer!', 'You are on, metal head!'),
]
POST_TEASE = ['Bolt, you owe me a fish snack!', 'Told you it was easy, Bolt!', 'Nice try, metal head!', 'Next time, listen first!', 'Even my whiskers knew that one!',
              'High paw, Bolt!', 'See? Cats are smarter than toasters!', 'Do not worry Bolt, we will get the next one!']
REACTS = [('hop', '🎉'), ('shake', '💥'), ('spin', '🥴'), ('wobble', '🤯')]


# ------------------------------------------------------------------ Noel / Tet specials (auto by date, FESTIVE=noel|tet|none to force)
def festive(now=None):
    f = os.environ.get('FESTIVE', '').strip().lower()
    if f: return None if f in ('none', 'off', '0') else f
    t = time.gmtime((now or time.time()) + 7 * 3600); md = '%02d-%02d' % (t.tm_mon, t.tm_mday)
    if '12-10' <= md <= '12-26': return 'noel'
    if md >= '12-27' or md <= '01-03': return 'newyear'
    if '01-20' <= md <= '02-14': return 'tet'
    return None


FEST_THEMES = {
    'noel': [('Baloo2.ttf', 700, '#7F1D1D', '#DC2626', '#FFF7F5', '#450A0A', '#F59E0B', '🎄🎁⭐'), ('Nunito.ttf', 800, '#064E3B', '#16A34A', '#F2FFF6', '#052E16', '#E8590C', '❄️🎅🔔'),
             ('Baloo2.ttf', 700, '#0B1F4B', '#2563EB', '#F2F7FF', '#0B2A55', '#EAB308', '⛄❄️🌟'), ('Grandstander.ttf', 800, '#14532D', '#B91C1C', '#FFF8F5', '#3F0D0D', '#F59E0B', '🦌🍪🎄'),
             ('Baloo2.ttf', 700, '#3B0764', '#BE185D', '#FFF5FB', '#2E0A4F', '#B45309', '🎄✨🎁'), ('Nunito.ttf', 800, '#134E4A', '#0D9488', '#F0FFFC', '#042F2E', '#B91C1C', '🧦🍬❄️'),
             ('Grandstander.ttf', 800, '#78350F', '#D97706', '#FFFBEB', '#451A03', '#B91C1C', '🔔🕯️🌟'), ('Baloo2.ttf', 700, '#0C4A6E', '#0891B2', '#F0FBFF', '#082F49', '#DC2626', '🛷🦌❄️')],
    'tet': [('Baloo2.ttf', 700, '#991B1B', '#EF4444', '#FFF8EB', '#4A0D0D', '#F59E0B', '🧧🌸🏮'), ('Nunito.ttf', 800, '#7F1D1D', '#F59E0B', '#FFFBEB', '#450A0A', '#B45309', '🎆🧨🍊'),
            ('Grandstander.ttf', 800, '#B91C1C', '#FB923C', '#FFF7ED', '#431407', '#D97706', '🌸🐉🏮')],
}
FEST_THEMES['newyear'] = [('Baloo2.ttf', 700, '#0F172A', '#4C1D95', '#F8F5FF', '#1E1B4B', '#F59E0B', '🎆🥂🎉'), ('Nunito.ttf', 800, '#1E1B4B', '#0EA5E9', '#F2F9FF', '#0B2A55', '#EAB308', '🎇🕛✨'),
                          ('Grandstander.ttf', 800, '#831843', '#7C3AED', '#FFF5FB', '#3B0764', '#F59E0B', '🍾🎊🌟')]
FEST_FLOAT = {'noel': '🎄🎁❄️🎅⭐🔔🍪', 'tet': '🧧🌸🏮🎆🍊🧨🌼', 'newyear': '🎆🥂🎉🎊✨🕛🍾'}


_NV = 0  # Noel look 0..5 (set per video in build; env NOEL_V forces one)
_BC = [(239, 68, 68), (250, 204, 21), (34, 197, 94), (59, 130, 246), (236, 72, 153), (249, 115, 22)]


def _star4(d, x, y, r, fill):
    k = r * 0.28; d.polygon([(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k), (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)], fill=fill)


def _noel_extra(ov, d, t, rg, v):
    """Five more Noel looks so the festive videos do not all look the same."""
    if v == 1:  # pine garland on top + little trees and snowy ground at the bottom
        d.rectangle((0, 0, W, 14), fill=(22, 101, 52, 245))
        for i in range(0, W + 60, 54):
            y = 10 + 8 * math.sin(i / 54 * 1.4); d.polygon([(i - 36, y), (i + 36, y), (i, y + 62)], fill=(22, 120, 60, 240))
        for i in range(0, W, 108):
            c = _BC[(i // 108) % 6]; on = (int(t * 2) + i // 108) % 2 == 0
            d.ellipse((i + 40, 58, i + 66, 88), fill=c + ((255 if on else 140),))
        for k in range(8):
            bx = 62 + k * 136; hh = 150 + 36 * (k % 3); base = H - 36
            for j in range(3):
                w_ = 78 - j * 18; top = base - hh * (1 - j * 0.28) - 6; d.polygon([(bx - w_, base - j * hh * 0.28), (bx + w_, base - j * hh * 0.28), (bx, top)], fill=(15, 118, 62, 245))
            d.rectangle((bx - 9, base, bx + 9, base + 22), fill=(120, 72, 30, 255))
            for j in range(7):
                lx = bx + (j - 3) * 15; ly = base - 24 - j * (hh / 8) % hh; on = (int(t * 3) + j + k) % 3 != 0
                d.ellipse((lx - 6, ly - 6, lx + 6, ly + 6), fill=_BC[(j + k) % 6] + ((255 if on else 90),))
            _star4(d, bx, base - hh - 14, 20 + 5 * math.sin(t * 4 + k), (255, 224, 80, 255))
        d.rounded_rectangle((-20, H - 40, W + 20, H + 30), 30, fill=(255, 255, 255, 240))
        for i in range(26):
            x0, sp, r, ph = rg.uniform(0, W), rg.uniform(60, 150), rg.uniform(3, 7), rg.uniform(0, 6.28)
            x = x0 + 30 * math.sin(t + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 200))
    elif v == 2:  # candy-cane frame, bows, falling gifts and sweets (emoji added after)
        for side in (0, 1):
            x0 = 0 if side == 0 else W - 30
            for k in range(-1, H // 56 + 2):
                y0 = k * 56 + (t * 40) % 56; d.polygon([(x0, y0), (x0 + 30, y0 - 22), (x0 + 30, y0 + 6), (x0, y0 + 28)], fill=(220, 38, 38, 235))
            d.rectangle((x0 + (28 if side == 0 else 0), 0, x0 + (30 if side == 0 else 2), H), fill=(255, 255, 255, 120))
        for cx in (70, W - 70):
            for sx in (-1, 1): d.ellipse((cx + sx * 36 - 30, 40, cx + sx * 36 + 30, 96), fill=(220, 38, 38, 255), outline=(255, 255, 255, 255), width=4)
            d.ellipse((cx - 16, 52, cx + 16, 84), fill=(185, 28, 28, 255), outline=(255, 255, 255, 255), width=4)
        for i in range(16):
            x0, sp, r, ph = rg.uniform(40, W - 40), rg.uniform(50, 120), rg.uniform(3, 6), rg.uniform(0, 6.28)
            x = x0 + 24 * math.sin(t * 0.8 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 190))
    elif v == 3:  # aurora, moon, twinkling stars
        a = Image.new('RGBA', (270, 110), (0, 0, 0, 0)); ad = ImageDraw.Draw(a)
        for k, c in enumerate(((80, 255, 170), (110, 160, 255), (210, 120, 255))):
            pts = [(x, 28 + 16 * k + 13 * math.sin(x / 26 + t * 0.9 + k * 1.7) + 7 * math.sin(x / 11 - t * 1.3)) for x in range(0, 271, 6)]
            ad.line(pts, fill=c + (150,), width=22)
        a = a.filter(ImageFilter.GaussianBlur(7)).resize((W, 440), Image.BILINEAR); ov.alpha_composite(a, (0, 0))
        for i in range(34):
            x, y = rg.uniform(20, W - 20), rg.uniform(10, 420); tw = 0.5 + 0.5 * math.sin(t * 3 + i * 1.9)
            _star4(d, x, y, 5 + 8 * tw * (i % 3 == 0), (255, 255, 235, int(90 + 160 * tw)))
        d.ellipse((W - 190, 60, W - 100, 150), fill=(255, 244, 200, 255)); d.ellipse((W - 168, 50, W - 80, 140), fill=(24, 16, 64, 255))
        for i in range(20):
            x0, sp, r, ph = rg.uniform(0, W), rg.uniform(40, 100), rg.uniform(2, 5), rg.uniform(0, 6.28)
            x = x0 + 30 * math.sin(t * 0.7 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 190))
    elif v == 4:  # hanging baubles that swing + slow snowflakes
        for i, (x, ln) in enumerate(((90, 150), (250, 270), (430, 190), (640, 310), (820, 210), (990, 130))):
            sw = 0.16 * math.sin(t * 1.5 + i * 1.1); bx = x + ln * math.sin(sw); by = ln * math.cos(sw); c = _BC[i % 6]
            d.line([(x, 0), (bx, by)], fill=(235, 235, 235, 220), width=3)
            d.rectangle((bx - 10, by - 8, bx + 10, by + 4), fill=(255, 214, 10, 255)); d.ellipse((bx - 34, by, bx + 34, by + 68), fill=c + (255,), outline=(255, 255, 255, 200), width=3)
            d.ellipse((bx - 18, by + 12, bx - 6, by + 26), fill=(255, 255, 255, 190))
            d.arc((bx - 34, by + 22, bx + 34, by + 54), 0, 180, fill=(255, 255, 255, 170), width=4)
        for i in range(16):
            x0, sp, r, ph = rg.uniform(0, W), rg.uniform(50, 110), rg.uniform(9, 17), rg.uniform(0, 6.28)
            x = x0 + 40 * math.sin(t * 0.6 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 60) - 30
            for a_ in range(3):
                an = a_ * math.pi / 3 + t * 0.4 + ph; d.line([(x - r * math.cos(an), y - r * math.sin(an)), (x + r * math.cos(an), y + r * math.sin(an))], fill=(255, 255, 255, 215), width=3)
    elif v == 5:  # holly corners, glitter stars, shooting star
        for sx in (0, 1):
            cx = 70 if sx == 0 else W - 70; d2 = 1 if sx == 0 else -1
            for k in range(3): d.ellipse((cx + d2 * k * 38 - 18, 22 + k * 10 - 36, cx + d2 * k * 38 + 62, 22 + k * 10 + 36), fill=(21, 128, 61, 245), outline=(10, 80, 40, 255))
            for k in range(3): d.ellipse((cx + d2 * (k * 14 - 14) - 12, 30 + k * 4 - 12, cx + d2 * (k * 14 - 14) + 12, 30 + k * 4 + 12), fill=(220, 38, 38, 255))
        for i in range(28):
            x, y = rg.uniform(30, W - 30), rg.uniform(120, H - 60); tw = max(0, math.sin(t * 2.6 + i * 2.3)); _star4(d, x, y, 4 + 15 * tw, (255, 226, 120, int(60 + 190 * tw)))
        ph = (t / 3.2) % 1.0
        if ph < 0.4:
            q = ph / 0.4; x1, y1 = W * (0.1 + 0.7 * q), 260 + 520 * q
            for k in range(14): d.ellipse((x1 - k * 24 - 7 + 8 * k * 0.0, y1 - k * 16 - 7, x1 - k * 24 + 7, y1 - k * 16 + 7), fill=(255, 245, 200, int(255 * (1 - k / 14))))
            _star4(d, x1, y1, 20, (255, 255, 255, 255))
        for i in range(22):
            x0, sp, r, ph2 = rg.uniform(0, W), rg.uniform(60, 130), rg.uniform(3, 6), rg.uniform(0, 6.28)
            x = x0 + 26 * math.sin(t * 0.8 + ph2); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 185))


def _noel_emoji(im, t, v):
    if v == 2:
        rg = random.Random(11)
        for i, ch in enumerate('🎁🍬🍭🎁🍪🍬🎁🍭'):
            x0, sp = rg.uniform(70, W - 70), rg.uniform(90, 170); x = x0 + 34 * math.sin(t * 0.9 + i * 1.7); y = (rg.uniform(0, H) + sp * t) % (H + 160) - 80
            M.paste_emoji(im, ch, x, y, int(rg.uniform(70, 110)), rot=int(24 * math.sin(t * 1.3 + i)), alpha=0.9)
    elif v == 3:
        x = (t * 150) % (W + 500) - 250; y = 120 + 22 * math.sin(t * 1.6)
        M.paste_emoji(im, '🦌', x - 80, y, 86); M.paste_emoji(im, '🦌', x - 160, y + 6, 78); M.paste_emoji(im, '🛷', x + 10, y + 6, 100)
    elif v == 5:
        for k, cx in enumerate((70, W - 70)):
            sw = 16 * math.sin(t * 2.2 + k * 1.2); M.paste_emoji(im, '🔔', cx + (30 if k == 0 else -30) + sw, 118, 92, rot=int(-sw * 1.5))


def festive_overlay(im, t, kind):
    """Falling snow + light garland (Noel) / petals, lanterns and sparkles (Tet). Cheap, drawn per frame."""
    if not kind: return
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); rg = random.Random(7)
    if kind == 'noel' and _NV:
        _noel_extra(ov, d, t, rg, _NV)
    elif kind == 'noel':
        for i in range(46):
            x0, sp, r, ph = rg.uniform(0, W), rg.uniform(90, 230), rg.uniform(4, 11), rg.uniform(0, 6.28)
            x = x0 + 40 * math.sin(t * 1.1 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 210 if r > 7 else 150))
        cols = [(255, 77, 77), (255, 214, 10), (69, 224, 120), (90, 170, 255)]
        pts = [(i * (W / 14), 28 + 30 * math.sin(i * math.pi / 7 * 1.0) ** 2) for i in range(15)]
        d.line(pts, fill=(40, 40, 40, 200), width=4)
        for i, (x, y) in enumerate(pts):
            on = (int(t * 2.5) + i) % 3 != 0; c = cols[i % 4]
            d.ellipse((x - 14, y - 6, x + 14, y + 26), fill=c + ((255 if on else 110),))
    elif kind == 'newyear':
        cols = [(255, 77, 109), (255, 214, 10), (69, 224, 120), (90, 170, 255), (190, 120, 255)]
        for i in range(70):  # confetti
            x0, sp, ph = rg.uniform(0, W), rg.uniform(120, 300), rg.uniform(0, 6.28); w_, h_ = rg.uniform(8, 16), rg.uniform(14, 26)
            x = x0 + 50 * math.sin(t * 1.4 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; a = t * 3 + ph
            d.polygon([(x - w_ * math.cos(a), y - h_ / 2), (x + w_ * math.cos(a), y - h_ / 2), (x + w_ * math.cos(a), y + h_ / 2), (x - w_ * math.cos(a), y + h_ / 2)], fill=cols[i % 5] + (220,))
        for i in range(7):  # fireworks
            ph = (t * 0.7 + i * 0.29) % 1.0; x, y = rg.uniform(140, W - 140), rg.uniform(280, 880); rr = 10 + 90 * ph; c = cols[i % 5]
            for a in range(14):
                an = a * math.pi / 7; d.ellipse((x + rr * math.cos(an) - 6, y + rr * math.sin(an) - 6, x + rr * math.cos(an) + 6, y + rr * math.sin(an) + 6), fill=c + (int(240 * (1 - ph)),))
        for k, x in enumerate(range(0, W + 1, 90)):  # gold streamers on top
            d.line([(x, 0), (x + 20 * math.sin(t * 2 + k), 40 + 16 * (k % 3))], fill=(255, 214, 10, 230), width=6)
    else:
        for i in range(30):
            x0, sp, r, ph = rg.uniform(0, W), rg.uniform(70, 170), rg.uniform(9, 18), rg.uniform(0, 6.28)
            x = x0 + 60 * math.sin(t * 0.9 + ph); y = (rg.uniform(0, H) + sp * t) % (H + 40) - 20; a = t * 2 + ph
            d.ellipse((x - r, y - r * 0.55, x + r, y + r * 0.55), fill=(255, 183, 197, 210)) if int(a) % 2 else d.ellipse((x - r * 0.55, y - r, x + r * 0.55, y + r), fill=(255, 214, 90, 210))
        for k, x in enumerate((90, W - 90)):  # lanterns swinging at the top
            sw = 14 * math.sin(t * 1.6 + k * 1.3); cx = x + sw
            d.line([(x, 0), (cx, 70)], fill=(255, 215, 0, 230), width=5)
            d.ellipse((cx - 38, 70, cx + 38, 150), fill=(220, 38, 38, 255), outline=(255, 215, 0, 255), width=5)
            d.rectangle((cx - 16, 62, cx + 16, 74), fill=(255, 215, 0, 255)); d.rectangle((cx - 16, 146, cx + 16, 156), fill=(255, 215, 0, 255))
            d.line([(cx, 156), (cx + sw * 0.3, 200)], fill=(255, 215, 0, 230), width=5)
        for i in range(8):  # firework twinkles
            ph = (t * 0.8 + i * 0.37) % 1.0; x, y = rg.uniform(120, W - 120), rg.uniform(300, 900); rr = 10 + 60 * ph
            for a in range(10):
                an = a * math.pi / 5; d.ellipse((x + rr * math.cos(an) - 5, y + rr * math.sin(an) - 5, x + rr * math.cos(an) + 5, y + rr * math.sin(an) + 5), fill=(255, 226, 120, int(230 * (1 - ph))))
    im.alpha_composite(ov)
    if kind == 'noel' and _NV: _noel_emoji(im, t, _NV)


def party_hat(im, x, y, size, rot=0):
    s_ = size / 400; w, h = int(120 * s_ * 2), int(150 * s_ * 2)
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.polygon([(w * 0.5, h * 0.05), (w * 0.9, h * 0.95), (w * 0.1, h * 0.95)], fill='#F59F00', outline='#B36B00')
    for k in range(3): d.line([(w * (0.34 + 0.12 * k), h * (0.7 - 0.2 * k)), (w * (0.66 - 0.12 * k + 0.0), h * (0.7 - 0.2 * k))], fill='#FFFFFF', width=max(2, int(w * 0.05)))
    d.ellipse((w * 0.4, 0, w * 0.6, h * 0.14), fill='#FF4D8D')
    if rot: t = t.rotate(rot, resample=Image.BILINEAR, expand=True)
    paste_c(im, t, x, y)


def santa_hat(im, x, y, size, rot=0):
    """Little red Santa hat sitting on top of a mascot head (drawn, no emoji)."""
    s_ = size / 400; w, h = int(150 * s_ * 2), int(110 * s_ * 2)
    t = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(t)
    d.polygon([(w * 0.15, h * 0.78), (w * 0.85, h * 0.78), (w * 0.8, h * 0.45), (w * 0.62, h * 0.18), (w * 0.3, h * 0.3)], fill='#E03131', outline='#A61E1E')
    d.rounded_rectangle((w * 0.08, h * 0.72, w * 0.92, h * 0.95), int(h * 0.12), fill='#FFFFFF', outline='#DDD')
    d.ellipse((w * 0.5, h * 0.02, w * 0.5 + h * 0.3, h * 0.02 + h * 0.3), fill='#FFFFFF', outline='#DDD')
    if rot: t = t.rotate(rot, resample=Image.BILINEAR, expand=True)
    paste_c(im, t, x, y)


class Stage:
    """Nền chuyển động + thanh tiến độ + tên loạt + hai nhân vật."""
    def __init__(self, th, title, title_emoji, total, env, speak, chars=True, char_y=1330, char_size=270):
        self.th, self.total, self.env, self.speak = th, total, env, speak
        self.bg = deco_bg(_KIND_NOW, th)
        rng = random.Random(C * 7 + 1)
        self.fest = festive()
        pool = list(FLOAT_OF.get(_KIND_NOW, '')) * 2 + list(th[7]) + list(BS_EXTRA)
        if self.fest: pool = list(FEST_FLOAT[self.fest]) * 4 + pool[:6]
        self.float = [(rng.choice(pool), rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 110), rng.uniform(70, 130), rng.uniform(0, 6.28)) for _ in range(16)]
        self.glow = None
        if chars:
            g = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            for gx in (250, 830): gd.ellipse((gx - char_size * 0.95, char_y - char_size * 0.8, gx + char_size * 0.95, char_y + char_size * 0.95), fill=(255, 255, 255, 80))
            self.glow = g.filter(ImageFilter.GaussianBlur(46))
        dark = M.lum(M.hexrgb(th[2])) < 110
        self.ink = '#FFFFFF' if dark else th[5]
        self.title = pill(title, 44, th[6], '#FFFFFF', title_emoji)
        self.chars, self.cy, self.cs = chars, char_y, char_size
        self.tag_cat = pill(CAT_NAME, 30, '#FFFFFF', th[5]); self.tag_bot = pill(BOT_NAME, 30, BOT_FILL, BOT_FG)

    def talk(self, who, t):
        e = self.env.get(who); f = int(t * FPS)
        if e is not None: return float(e[min(f, len(e) - 1)])
        return abs(math.sin(t * 11)) if any(s <= t <= x for s, x in self.speak[who]) else 0.0

    def base(self, t):
        im = self.bg.copy()
        if self.glow is not None: im.alpha_composite(self.glow)
        for ch, x, y, sp, sz, ph in self.float:  # emoji trôi nhẹ lên trên
            yy = (y - sp * t) % (H + 200) - 100; xx = x + 26 * math.sin(t * 0.9 + ph)
            M.paste_emoji(im, ch, xx, yy, int(sz), alpha=0.28)
        festive_overlay(im, t, self.fest)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((100, 150, W - 100, 164), 7, fill=(255, 255, 255, 110))
        d.rounded_rectangle((100, 150, 100 + (W - 200) * min(1, t / self.total), 164), 7, fill=self.th[6])
        paste_c(im, self.title, W / 2, 240, 0.7 + 0.3 * ease_back(t / 0.3))
        return im

    def char(self, im, who, ch, t, over=None, x=None, y=None, size=None, boost=1.0):
        x = x if x is not None else (250 if who == 'cat' else 830); y = y or self.cy; size = size or self.cs
        k = self.talk(who, t) * boost
        bob = 6 * math.sin(t * 2.2 + (0 if who == 'cat' else 1.7))
        dx = dy = rot = 0.0; sc = 1.0
        for w_, t0, kd, du in _ACTS:  # little stage actions: hop / shake / spin / zoom / wobble
            if w_ == who and t0 <= t < t0 + du:
                p = (t - t0) / du
                if kd == 'hop': dy -= 95 * abs(math.sin(p * math.pi * 2))
                elif kd == 'shake': dx += 18 * math.sin(p * 70) * (1 - p)
                elif kd == 'spin': rot += 360 * ease(p)
                elif kd == 'zoom': sc *= 1 + 0.3 * math.sin(p * math.pi)
                elif kd == 'wobble': rot += 14 * math.sin(p * 26) * (1 - p)
        x += dx; y += dy
        soft_shadow(im, x, y - dy + size * 0.52, size * 0.76, size * 0.1, 60)
        _hat = (x, y + bob - 10 * k - size * 0.47, size)
        e = _mascot(who, ch, k, size)
        if e is not None:
            sx, sy = (1 + 0.05 * k) * sc, (1 + 0.13 * k) * sc
            e2 = e.resize((int(e.width * sx), int(e.height * sy)), Image.BILINEAR) if (k > 0.03 or sc != 1.0) else e
            if rot:
                e2 = e2.rotate(rot, resample=Image.BILINEAR, expand=True)
                im.alpha_composite(e2, (max(0, int(x - e2.width / 2)), max(0, int(y + bob - 10 * k - e2.height / 2))))
            else:
                im.alpha_composite(e2, (int(x - e2.width / 2), int(y + e.height / 2 - e2.height + bob - 10 * k)))
        if over:
            M.paste_emoji(im, over, x + size * 0.36, y - size * 0.55 + 8 * math.sin(t * 5), int(size * 0.42), rot=10 * math.sin(t * 4))
        if self.fest == 'newyear': party_hat(im, _hat[0] + size * 0.04, _hat[1] - size * 0.05, size, rot=-8 + rot)
        if self.fest == 'noel': santa_hat(im, _hat[0] + (size * 0.06 if who == 'cat' else size * 0.02), _hat[1] - size * 0.03, size, rot=-10 + rot)
        paste_c(im, self.tag_cat if who == 'cat' else self.tag_bot, x, y + size * 0.72)
        for w_, t0, t1, text in _BUBS:  # speech bubble with the spoken line (also helps people watching muted)
            if w_ == who and t0 <= t < t1:
                bi = bubble_img(text, who, x - min(max(x, bubble_img(text, who, 0).width / 2 + 20), W - bubble_img(text, who, 0).width / 2 - 20))
                bx = min(max(x, bi.width / 2 + 20), W - bi.width / 2 - 20)
                paste_c(im, bi, bx, y - size * 0.5 - bi.height / 2 - 6 + 6 * math.sin(t * 4), 0.6 + 0.4 * ease_back((t - t0) / 0.2))


def confetti(im, t, seed=1, n=55):
    if t < 0 or t > 3: return
    rng = random.Random(seed); d = ImageDraw.Draw(im)
    cols = ['#FF5252', '#FFD740', '#40C4FF', '#69F0AE', '#E040FB', '#FF9100']
    for _ in range(n):
        x0 = rng.uniform(100, W - 100); vx = rng.uniform(-260, 260); vy = rng.uniform(-1300, -500); s = rng.uniform(12, 26); col = rng.choice(cols)
        x = x0 + vx * t; y = 760 + vy * t + 0.5 * 1900 * t * t
        if 0 < y < H:
            w = s * abs(math.cos(t * rng.uniform(5, 11))) + 3
            d.rectangle((x - w / 2, y - s / 2, x + w / 2, y + s / 2), fill=col)


def encode(draw, total, audio, out, shots=()):
    M.write_wav(f'{WORK}/a.wav', audio)
    if os.environ.get('SAVE_FRAMES'):
        os.makedirs(os.environ['SAVE_FRAMES'], exist_ok=True)
        for i, t in enumerate(shots): fin(draw(t), t).convert('RGB').save(os.path.join(os.environ['SAVE_FRAMES'], f'{KIND}_{i}.jpg'), quality=85)
        if os.environ.get('FRAMES_ONLY'): return
    tmp = f'{WORK}/v_tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for f in range(int(total * FPS)):
        p.stdin.write(fin(draw(f / FPS), f / FPS).convert('RGB').tobytes())
    p.stdin.close()
    if p.wait() != 0: sys.exit('ffmpeg lỗi')
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-i', f'{WORK}/a.wav', '-map', '0:v', '-map', '1:a',
                           '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out])
    print('Đã dựng', out, round(total, 1), 'giây', os.path.getsize(out) // 1024, 'KB')





# ------------------------------------------------------------------ Series: Cat's Riddles (Bolt guesses wrong)
def make_meo(th, out, D):
    if D.get('q'):
        r = dict(id=D.get('id', 'sheet'), q=str(D['q']).strip(), a=str(D.get('a', '')).strip(), g=str(D.get('g', '')).strip())
    else:
        data = load_en()['riddles']; rid = os.environ.get('RID')
        r = next((x for x in data if x['id'] == rid), None) or data[spread_idx('riddle', [(x['q'],) for x in data], int(rid) if rid and rid.isdigit() else KC)]
    guess = r.get('g') or GUESS_DEFAULT[0]
    ans = r['a'].rstrip('.')
    tr = Track()
    ask = say(hook('meo') + ' ' + r['q'], CAT_VOICES, 'ask', CAT_RATE, CAT_PITCH)
    gs = say(guess, BOT_VOICES, 'guess', '+0%', '-6Hz', robot=True)
    a1 = say('Nope! The answer is: ' + ans + '.', CAT_VOICES, 'a1', CAT_RATE, CAT_PITCH)
    a2 = say(random.Random(KC).choice(['Oh! Of course!', 'Ha! I was so close!', 'My circuits are blushing!', 'Beep boop, that was clever!']), BOT_VOICES, 'a2', '+0%', '-6Hz', robot=True)
    lg = get_laugh(C, 2.4)
    t_ask = 0.25; tr.put(sfx_pop(), 0.0); e = tr.put(ask, t_ask, 'cat')
    t_cd = e + 0.15; tr.put(M.synth_ticks(THINK), t_cd)
    t_g = t_cd + THINK; tr.put(sfx_drumroll(1.2) * 0.7, t_g - 1.25); tr.put(sfx_whoosh(), t_g - 0.05); e = tr.put(gs, t_g + 0.15, 'bot'); act('bot', t_g + 0.15, 'zoom', 0.9)
    t_bz = e + 0.05; tr.put(sfx_buzz(), t_bz); act('bot', t_bz, 'shake', 0.6); flash(t_bz)
    t_rv = t_bz + 0.5; tr.put(sfx_ting(), t_rv); tr.put(sfx_win(), t_rv + 0.05); tr.put(sfx_boom(), t_rv); flash(t_rv); act('cat', t_rv, 'hop', 0.9)
    e = tr.put(a1, t_rv - 0.35, 'cat'); e = tr.put(a2, max(e, t_rv + 0.6) + 0.1, 'bot')
    t_end = e + 0.1; tr.put(lg * 0.9, t_end, 'cat'); total = t_end + 2.5
    tr.put(music.calm_bgm(total, tr.speak, seed=4), 0.0)
    audio, env = tr.mix(total)
    st = Stage(th, f"CAT'S RIDDLES · #{KC + 1}", '😺', total, env, tr.speak)
    q_card = card(r['q'], '', th[0], th[1], th[4], th[5], th[6], tail='left')
    g_card = card(guess, 'Bolt guesses...', BOT_FONT, None, BOT_FILL, BOT_FG, BOT_SUB, tail='right', maxh=480)
    a_card = card(ans, '', th[0], th[1], '#FFFFFF', '#0B6B3A', '#1971C2', header='ANSWER', accent='#2BAE66', top=r['q'], maxh=600, max_size=110)
    nxt = teaser()
    end_p = pill('How fast did you guess?', 44, th[6], '#FFFFFF', '⏱️')
    end_e = pill(f'{nxt[0]} · {nxt[1]}', 32, '#FFFFFF', th[5], '⏰')
    cdl = pill('Type your answer in the comments!', 32, '#FFFFFF', th[5])
    CY = 660

    def draw(t):
        im = st.base(t)
        if t < t_g:
            paste_c(im, q_card, W / 2, CY, 0.93 + 0.07 * ease_back((t) / 0.32))
        elif t < t_rv:
            u = t - t_g; sh = 16 * math.sin((t - t_bz) * 55) * max(0, 1 - (t - t_bz) / 0.4) if t >= t_bz else 0
            paste_c(im, g_card, W / 2 + sh, CY, 0.55 + 0.45 * ease_back(u / 0.28))
            if t >= t_bz: M.paste_emoji(im, '❌', W / 2 + 350, CY - 120, int(210 * (1.6 - 0.6 * ease((t - t_bz) / 0.18))), rot=-10)
        else:
            u = t - t_rv
            paste_c(im, a_card, W / 2, CY, 0.5 + 0.5 * ease_back(u / 0.32))
            confetti(im, u, C + 3)
        if t_cd <= t < t_g:
            u = t - t_cd; n = max(1, int(math.ceil(THINK - u))); frac = u - int(u)
            rg = ring(1 - u / THINK, n, st.th[6], '#FFFFFF')
            paste_c(im, rg, W / 2, 1330, 1 + 0.16 * max(0, 1 - frac / 0.22))
            paste_c(im, cdl, W / 2, 1150)
        if t >= t_end:
            u = t - t_end
            paste_c(im, end_p, W / 2, 1050, ease_back(u / 0.3)); paste_c(im, end_e, W / 2, 1135, ease_back((u - 0.15) / 0.3))
        cat = '😺' if t < t_cd else '😼' if t < t_g else '🙀' if t < t_bz else '😸' if t < t_end else '😹'
        over = '🤔' if t_cd <= t < t_g else '💡' if t_g <= t < t_bz else '💦' if t_bz <= t < t_rv else '👏' if t >= t_rv else None
        st.char(im, 'cat', cat, t, boost=1.5 if t >= t_end else 1.0); st.char(im, 'bot', '🤖', t, over=over)
        return im

    encode(draw, total, audio, out, shots=(0.15, t_ask + 1.0, t_cd + 2.4, t_g + 0.8, t_bz + 0.25, t_rv + 0.5, t_end + 1.2))
    return (f"😺 Cat's Riddle: {r['q']}\n🤖 Bolt the Robot guessed wrong. Can YOU solve it?\n\n⏱️ Drop your answer in the comments before you watch the reveal!\n\n"
            "#BrainSnack #Riddles #BrainTeaser #CanYouGuess #FunForAll"), r['id']





# ------------------------------------------------------------------ Loạt 2: Tìm emoji khác biệt (4 màn, khó dần; màn 4 để khán giả tự tìm)
_ODD_N = (5, 6, 7, 8)  # kích thước lưới từng màn


def _odd_levels(kc):
    """4 cặp emoji (mỗi bậc khó một cặp), duyệt lần lượt từng bậc theo một thứ tự xáo riêng cho từng vòng nên không lặp cho tới khi hết kho;
    trong một video không có emoji nào xuất hiện ở hai màn."""
    from odd_pairs import TIERS
    used, out = set(), []
    for li, T in enumerate(TIERS):
        cyc, i = divmod(kc, len(T)); order = list(range(len(T))); random.Random(9100 + li * 17 + cyc).shuffle(order)
        if cyc and i == 0:  # đầu vòng mới: tránh trùng cặp cuối vòng trước
            prev = list(range(len(T))); random.Random(9100 + li * 17 + cyc - 1).shuffle(prev)
            if order[0] == prev[-1]: order[0], order[1] = order[1], order[0]
        for k in range(len(T)):
            a, b = T[order[(i + k) % len(T)]]
            if a not in used and b not in used: break
        used |= {a, b}
        r = random.Random(kc * 131 + li * 7 + 3)
        if r.random() < 0.5: a, b = b, a  # lúc nào cũng hoán đổi vai: emoji nào là "nền", emoji nào là "khác biệt"
        n = _ODD_N[li]; out.append({'n': n, 'a': a, 'b': b, 'pos': (r.randrange(n), r.randrange(n))})
    return out


def make_odd(th, out, D):
    levels = _odd_levels(int(os.environ.get('RID') or KC))
    for lv, d in zip(levels, (THINK - 3.0, THINK - 1.5, THINK, THINK + 3.0)): lv['dur'] = d
    tr = Track(); t = 0.0
    lines = [hook('odd') + ' Level one.', 'Level two!', 'Level three. Getting tricky!', 'Final level, super hard! Find it yourself, then comment the row and column!']
    for li, lv in enumerate(levels):
        v = say(lines[li], CAT_VOICES, f'l{li}', '+8%', CAT_PITCH)
        lv['t0'] = t; tr.put(sfx_whoosh(), t); e = tr.put(v, t + 0.1, 'cat')
        if li == 3: lv['t0'] = t; lv['cdstart'] = e + 0.1  # màn cuối: đồng hồ chạy sau khi Mèo nói xong
        else: lv['cdstart'] = t
        tr.put(music.acc_ticks(lv['dur'], final=(li == 3)), lv['cdstart'])
        lv['t1'] = lv['cdstart'] + lv['dur']
        if li < 3: tr.put(sfx_ting(), lv['t1']); flash(lv['t1']); act('cat', lv['t1'], 'hop', 0.8); t = lv['t1'] + 1.3
        else: tr.put(music.timeup(), lv['t1']); t = lv['t1'] + 0.3
    v = say('How many levels did you find?', CAT_VOICES, 'end', CAT_RATE, CAT_PITCH); b = say('Comment the row and column of the odd emoji!', BOT_VOICES, 'endb', '+0%', '-6Hz', robot=True)
    t_end = t; e = tr.put(v, t_end + 0.1, 'cat'); e = tr.put(b, e + 0.1, 'bot'); tr.put(get_laugh(C, 1.6) * 0.7, e, 'cat'); total = e + 1.7
    tr.put(music.odd_bgm(levels, t_end, total, tr.speak), 0.0)  # nhạc nền nhanh dần, hạ nhỏ khi có người nói
    audio, env = tr.mix(total)
    st = Stage(th, f'ODD EMOJI OUT · #{KC + 1}', '🔍', total, env, tr.speak, char_y=1460, char_size=190)
    sub = pill('Can you spot the odd one out?', 28, '#FFFFFF', th[5])
    GX, GY, GS = 70, 385, 940
    panel = Image.new('RGBA', (GS + 60, GS + 60), (0, 0, 0, 0)); ImageDraw.Draw(panel).rounded_rectangle((0, 0, GS + 59, GS + 59), 50, fill=(255, 255, 255, 215))
    lab = M.font(th[0], 26, th[1])
    for li, lv in enumerate(levels):
        n = lv['n']; cs = GS / n; sz = int(cs * 0.94)
        lv['cs'], lv['sz'] = cs, sz
        full = Image.new('RGBA', (GS, GS), (0, 0, 0, 0))
        for r in range(n):
            for c in range(n):
                M.paste_emoji(full, lv['b'] if (c, r) == lv['pos'] else lv['a'], c * cs + cs / 2, r * cs + cs / 2, sz)
        lv['full'] = full
        dim = full.copy(); dim.putalpha(dim.getchannel('A').point(lambda v: int(v * 0.25))); lv['dim'] = dim
        lv['tag'] = pill(f"LEVEL {li + 1}/4" + ('  ·  YOUR TURN' if li == 3 else ''), 40, th[6], '#FFFFFF')
    # màn cuối: số hàng, cột chạy dọc/ngang mép lưới để khán giả bình luận vị trí
    cs4 = levels[3]['cs']; lay = Image.new('RGBA', (GS + 60, GS + 60), (0, 0, 0, 0)); d4 = ImageDraw.Draw(lay)
    for k in range(levels[3]['n']):
        d4.text((30 + k * cs4 + cs4 / 2, 15), str(k + 1), font=lab, fill=th[6], anchor='mm')
        d4.text((15, 30 + k * cs4 + cs4 / 2), str(k + 1), font=lab, fill=th[6], anchor='mm')
    levels[3]['labels'] = lay
    endc = card('How many levels did you find?', 'Level 4: comment the row and column!', th[0], th[1], th[4], th[5], th[6], maxh=420)
    tz = pill(f'{teaser()[0]} · {teaser()[1]}', 32, '#FFFFFF', th[5], '⏰'); fz = pill(CTA_PILLS[C % len(CTA_PILLS)], 36, th[6], '#FFFFFF', '🔔')
    hint4 = pill('Comment the row and column!', 26, '#FFFFFF', th[5], '💬')

    def draw(t):
        im = st.base(t)
        paste_c(im, sub, W / 2, 322)
        if t < t_end:
            li = max(i for i, lv in enumerate(levels) if t >= lv['t0']); lv = levels[li]; u = t - lv['t0']
            im.alpha_composite(panel, (GX - 30, GY - 30))
            n, cs, sz = lv['n'], lv['cs'], lv['sz']; ox, oy = lv['pos']
            if u < 0.34 and li > 0:  # ô bật ra theo làn sóng (màn 1 hiện sẵn để khung đầu có hình)
                for r in range(n):
                    for c in range(n):
                        p = (u - (r + c) * 0.16 / (2 * n)) / 0.16
                        if p > 0: M.paste_emoji(im, lv['b'] if (c, r) == lv['pos'] else lv['a'], GX + c * cs + cs / 2, GY + r * cs + cs / 2, max(4, int(sz * ease_back(p))))
            elif t < lv['t1'] or li == 3:  # màn cuối không bao giờ lộ đáp án
                im.alpha_composite(lv['full'], (GX, GY))
                if li == 3: im.alpha_composite(lv['labels'], (GX - 30, GY - 30))
            else:
                v = t - lv['t1']; im.alpha_composite(lv['dim'], (GX, GY))
                cx, cy = GX + ox * cs + cs / 2, GY + oy * cs + cs / 2
                d = ImageDraw.Draw(im); rr = cs * (0.62 + 0.08 * math.sin(v * 12)); d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline='#FF3B30', width=10)
                M.paste_emoji(im, lv['b'], cx, cy, int(sz * (1 + 0.35 * ease_back(v / 0.25))))
            d = ImageDraw.Draw(im); left = max(0, 1 - max(0, t - lv['cdstart']) / lv['dur'])  # thanh thời gian
            d.rounded_rectangle((GX, 1337, GX + GS, 1359), 12, fill=(255, 255, 255, 150))
            if left > 0: d.rounded_rectangle((GX, 1337, GX + max(24, GS * left), 1359), 12, fill='#FF3B30' if left < 0.3 else th[6])
            paste_c(im, lv['tag'], W / 2, 1460 if li < 3 else 1385, 0.6 + 0.4 * ease_back(u / 0.3))
            if li == 3: paste_c(im, hint4, W / 2, 1460, ease_back((u - 0.5) / 0.3))
        else:
            paste_c(im, endc, W / 2, 800, 0.5 + 0.5 * ease_back((t - t_end) / 0.3))
            paste_c(im, tz, W / 2, 1090, ease_back((t - t_end - 0.4) / 0.3)); paste_c(im, fz, W / 2, 1175, ease_back((t - t_end - 0.6) / 0.3))
        rev = any(lv['t1'] <= t < lv['t1'] + 1.3 for lv in levels[:3])
        st.char(im, 'cat', '😹' if t >= t_end + 2 else '😸' if rev else '😺', t, x=200); st.char(im, 'bot', '🤖', t, over='👏' if rev else '🤔', x=880)
        return im

    L = levels
    encode(draw, total, audio, out, shots=(0.2, L[0]['t0'] + 2, L[0]['t1'] + 0.6, L[1]['t0'] + 2, L[2]['t0'] + 2, L[3]['t0'] + 3, L[3]['t1'] - 0.5, t_end + 1.5))
    bs = lambda x: x.split('|')[0]
    return (f"🔍 Odd Emoji Out: {' · '.join(bs(lv['a']) + bs(lv['b']) if bs(lv['a']) != bs(lv['b']) else bs(lv['a']) for lv in levels)} (4 levels, getting harder)\n"
            "Spot the odd emoji! 4 levels, the last one is all yours. Comment the row and column when you find it!\n\n#BrainSnack #OddOneOut #FindTheDifference #EmojiChallenge #BrainTeaser"), 'odd-' + '-'.join(lv['a'] + '+' + lv['b'] for lv in levels) + '@%d,%d,%d' % (levels[3]['pos'][1] + 1, levels[3]['pos'][0] + 1, levels[3]['n'])




# ------------------------------------------------------------------ shared: spread order, pattern pool
def _norm_txt(s):
    import re
    return re.sub(r'[^a-z0-9 ]', ' ', s.lower())


_SPREAD = {}


def spread_idx(name, items, kc, gap=12):
    """Posting order: shuffled each cycle; look-alike items stay at least `gap` posts apart. Returns the item index for post kc."""
    import difflib
    n = len(items); cyc, i = divmod(kc, n)
    if (name, cyc) not in _SPREAD:
        txt = [' '.join(_norm_txt(x[0]).split()) for x in items]
        order = list(range(n)); random.Random(97 * 1000003 + cyc).shuffle(order)
        out = []; left = order[:]
        if cyc > 0:
            out = [spread_idx(name, items, (cyc - 1) * n + j, gap) for j in range(max(0, n - gap), n)]
        base = len(out)
        while left:
            pick = None
            for c in left:
                if all(difflib.SequenceMatcher(None, txt[c], txt[o]).ratio() < 0.6 and o != c for o in out[-gap:]): pick = c; break
            if pick is None: pick = left[0]
            out.append(pick); left.remove(pick)
        _SPREAD[(name, cyc)] = out[base:]
    return _SPREAD[(name, cyc)][i]


def quyluat(seed):
    """Number/letter pattern with computed answer: (shown sequence, answer, rule text, level 1-5)."""
    import ql_pool
    k = ql_pool.PATTERN[seed % len(ql_pool.PATTERN)] - 1; P = ql_pool.pool(k)
    n_k = sum(1 for x in ql_pool.PATTERN if x - 1 == k)
    c = sum(1 for j in range(seed % len(ql_pool.PATTERN)) if ql_pool.PATTERN[j] - 1 == k)
    return P[((seed // len(ql_pool.PATTERN)) * n_k + c) % len(P)]


# ------------------------------------------------------------------ shared single-question template
def _single(th, out, title, emoji, ask_text, qmain, qsub, amain, asub, say_cat, say_bot, think, caption, cid, afg='#0B6B3A', header='ANSWER', top=None,
            end_title='Did you get it?', ask_bar='Type your answer in the comments!', qh=620, extra=None, bub=True):
    tr = Track(); rg = random.Random(KC * 5 + sum(map(ord, _HK)))
    pre_b, pre_m = BANTER_PRE[rg.randrange(len(BANTER_PRE))]; tease = POST_TEASE[rg.randrange(len(POST_TEASE))]; r_kind, r_emo = REACTS[(KC + rg.randrange(4)) % len(REACTS)]
    ask = say(hook(_HK) + ' ' + ask_text, CAT_VOICES, 'ask', CAT_RATE, CAT_PITCH)
    b1 = say(pre_b, BOT_VOICES, 'b1', '+0%', '-6Hz', robot=True); m1 = say(pre_m, CAT_VOICES, 'm1', CAT_RATE, CAT_PITCH)
    a1 = say(say_cat, CAT_VOICES, 'a1', CAT_RATE, CAT_PITCH)
    a2 = say(say_bot, BOT_VOICES, 'a2', '+0%', '-6Hz', robot=True)
    m2 = say(tease, CAT_VOICES, 'm2', CAT_RATE, CAT_PITCH)
    lg = get_laugh(C, 2.4)
    tr.put(sfx_pop(), 0.0); e = tr.put(ask, 0.25, 'cat')
    t_b0 = e + 0.3; e = tr.put(b1, t_b0, 'bot'); t_b1 = e; act('bot', t_b0, 'wobble', 0.9)
    t_m0 = e + 0.2; e = tr.put(m1, t_m0, 'cat'); t_m1 = e; act('cat', t_m0 + 0.2, 'hop', 0.8)
    if bub: bubble('bot', t_b0, t_b1 + 0.2, pre_b); bubble('cat', t_m0, t_m1 + 0.3, pre_m)
    t_cd = e + 0.25; tr.put(M.synth_ticks(think), t_cd)
    t_rv = t_cd + think; tr.put(sfx_drumroll(1.3), t_rv - 1.3); tr.put(sfx_boom(), t_rv); tr.put(sfx_ting(), t_rv); tr.put(sfx_win(), t_rv + 0.05); flash(t_rv)
    e = tr.put(a1, t_rv + 0.1, 'cat'); act('cat', t_rv + 0.1, 'hop', 0.9)
    t_a20 = e + 0.1; e = tr.put(a2, t_a20, 'bot'); t_a21 = e; act('bot', t_a20, r_kind, 1.0)
    t_m20 = e + 0.15; e = tr.put(m2, t_m20, 'cat'); t_m21 = e; act('cat', t_m20, 'wobble', 0.7)
    if bub: bubble('bot', t_a20, t_a21 + 0.2, say_bot); bubble('cat', t_m20, t_m21 + 0.3, tease)
    t_end = e + 0.1; tr.put(lg * 0.9, t_end, 'cat'); total = t_end + 2.5
    tr.put(music.calm_bgm(total, tr.speak, seed=3), 0.0)
    audio, env = tr.mix(total)
    st = Stage(th, f'{title} · #{KC + 1}', emoji, total, env, tr.speak)
    q_card = card(qmain, qsub, th[0], th[1], th[4], th[5], th[6], tail='left', maxh=qh)
    a_card = card(amain, asub, th[0], th[1], '#FFFFFF', afg, '#1971C2', header=header, accent='#2BAE66', top=top, maxh=600, max_size=110)
    nxt = teaser()
    end_p = pill(end_title, 44, th[6], '#FFFFFF', '⏱️')
    end_e = pill(f'{nxt[0]} · {nxt[1]}', 32, '#FFFFFF', th[5], '⏰')
    cdl = pill(ask_bar, 32, '#FFFFFF', th[5]); CY = 660

    def draw(t):
        im = st.base(t)
        if t < t_rv: paste_c(im, q_card, W / 2, CY, 0.93 + 0.07 * ease_back(t / 0.32))
        else:
            u = t - t_rv; paste_c(im, a_card, W / 2, CY, 0.5 + 0.5 * ease_back(u / 0.32)); confetti(im, u, C + 3)
        if t_cd <= t < t_rv:
            u = t - t_cd; frac = u - int(u)
            paste_c(im, ring(1 - u / think, max(1, int(math.ceil(think - u))), st.th[6], '#FFFFFF'), W / 2, 1330, 1 + 0.16 * max(0, 1 - frac / 0.22))
            paste_c(im, cdl, W / 2, 1150)
        if t >= t_end:
            u = t - t_end; paste_c(im, end_p, W / 2, 1050, ease_back(u / 0.3)); paste_c(im, end_e, W / 2, 1135, ease_back((u - 0.15) / 0.3))
        if extra: extra(im, t >= t_rv, t >= t_end)
        cat = '😺' if t < t_cd else '😼' if t < t_rv else '😸' if t < t_end else '😹'
        st.char(im, 'cat', cat, t, boost=1.5 if t >= t_end else 1.0)
        ov = '😏' if t_b0 <= t < t_b1 else '🤔' if t_cd <= t < t_rv else r_emo if t_a20 <= t < t_a21 + 0.4 else '👏' if t >= t_rv else None
        st.char(im, 'bot', '🤖', t, over=ov)
        return im

    encode(draw, total, audio, out, shots=(0.15, t_b0 + 0.6, t_m0 + 0.6, t_cd + 2.0, t_rv + 0.6, t_a20 + 0.5, t_end + 1.2))
    return caption, cid


HOOKS = {
    'odd': ['How sharp are your eyes? Let\'s find out!', 'One emoji is a troublemaker. Can you spot it?', 'Look closely, the culprit is hiding!', 'Four levels, getting harder. Ready?',
            "Don't blink or you'll miss it!", 'Eagle eyes only, please!', 'One second of distraction and it is gone!', 'The eagle-eye challenge starts now!'],
    'vuatv': ['Can you unscramble this word?', 'My brain says this one is tricky!', 'These letters are in a total mess!', 'Word wizards, assemble!',
              'Quick, fix this word before the timer ends!', 'Bet you can crack this one!', 'Someone shook the letters up!', 'Think fast, the letters are dancing!'],
    'meo': ['This riddle made Bolt scratch his head!', 'Can you beat the robot?', 'Sounds easy, until you think about it!', 'Here is a riddle for you!',
            'Bolt got it wrong, how about you?', 'Time to test your brain!', 'Mimi has a riddle. Do you dare?', 'If you get this, you are a genius!'],
    'dungsai': ['Do you really know this one?', 'Lots of people get this wrong!', 'True or false? Think fast!', 'A fact that sounds fake. Or is it?',
                'Trust your gut. Is it true?', "Don't believe everything you hear!", 'Everybody thinks they know this!', 'One quick fact. True or false?'],
    'quyluat': ['Can you spot the pattern?', 'This sequence hides a secret!', 'A brain workout in seconds!', 'Math lovers, this one is for you!',
                'What number comes next? Think fast!', 'Is your brain pattern-ready?', 'Look closely, the pattern is right there!', 'Try this one on for size!'],
    'tienganh': ['This one splits the room!', 'Choose wisely, you only get one!', 'Mimi and Bolt cannot agree on this one!', 'Pick a side, no fence-sitting!',
                 'Tough choice ahead!', 'What would you choose?', 'Here is a fun one!', 'Be honest, which one is it?'],
    'matht': ['Can you avoid the trap?', 'Calculator not allowed!', 'Order of operations, activate!', 'Quick math, big trap!', 'Your math teacher would be proud!', 'Looks easy. Is it?'],
    'link': ['One word fits all three!', 'Find the missing link!', 'Three words, one secret connection!', 'Can you crack the link?', 'Think word-detective!', 'Bolt is stuck on this one!'],
    'cups': ['Watch the cups!', 'Keep your eyes on the cup!', 'Can you follow it?', 'Do not blink!', 'Where did it go?', 'Eyes on the prize!'],
    'trivia': ['Quiz time! A, B, C or D?', 'Think you know this one?', 'Pick your answer fast!', 'Mimi says she knows. Do you?', 'Trivia challenge, go!', 'Lock in your answer!'],
    'emoji': ['Can you decode these emojis?', 'Look at the emojis. What do they say?', 'Most people cannot guess this one!', 'Time to test your emoji skills!',
              'Just a few emojis, but what do they mean?', 'Bet you can guess it!', 'Quick eyes, quick brain!', 'These emojis are hiding a secret!'],
}
_HK = 'dungsai'


# Seasonal lines for US/UK/CA/AU viewers: every 3rd post of a series wears the season (inside the date window).
SEASONS = [  # (from MM-DD, to MM-DD, hooks)
    ('12-01', '12-26', ['Christmas brain teaser incoming!', 'Santa checked this one twice!', 'Unwrap this puzzle before the holidays!', 'Cozy holiday brain break!']),
    ('12-27', '01-02', ['New Year, new puzzle!', 'Start the year with a smart move!', 'Resolution number one: solve this!']),
    ('01-20', '02-06', ['Happy Lunar New Year, puzzle edition!', 'Lucky red envelope puzzle!', 'Year of the Goat? Solve this to find out!', 'Lunar New Year brain snack!']),
    ('02-07', '02-14', ['Valentine puzzle, with love!', 'Share this one with your Valentine!']),
    ('03-10', '03-17', ["Lucky puzzle for St. Patrick's Day!", 'Feeling lucky? Solve this one!']),
    ('10-20', '10-31', ['Spooky season brain teaser!', 'Trick or treat? Solve it!']),
    ('11-20', '11-30', ['Thanksgiving break puzzle!', 'Too full to move? Solve this!']),
]


def season_hooks(now=None):
    t = time.gmtime(now or time.time()); md = '%02d-%02d' % (t.tm_mon, t.tm_mday)
    for a, b, hs in SEASONS:
        if (a <= md <= b) if a <= b else (md >= a or md <= b): return hs
    return []


def hook(kind):
    h = HOOKS.get(kind) or ['']; sh = season_hooks()
    r = random.Random(KC * 7 + len(kind))
    if sh and KC % 3 == 0: return sh[r.randrange(len(sh))]
    return h[r.randrange(len(h))]


def _vn_days():
    return int((time.time() + 7 * 3600) // 86400) - int(time.mktime(time.strptime('2026-11-18', '%Y-%m-%d')) // 86400)


def make_dungsai(th, out, D):
    facts = load_en()['facts']
    i = spread_idx('fact', [(f['s'],) for f in facts], int(os.environ.get('RID') or KC)) if not os.environ.get('RID') else int(os.environ['RID']) % len(facts)
    f = facts[i]; ok = f['t']
    ans, bot = ('TRUE', 'TRUE') if ok else ('FIB', 'FALSE')
    bot_line = random.Random(KC * 3 + 1).choice(['Whoa, really?', 'Mind blown!', 'Beep boop, I did not know that!', 'My circuits are spinning!', 'Fascinating!'])
    cap = (f"🤔 Fact or Fib? {f['s']}\n\n⏱️ Comment TRUE or FIB before the reveal!\n\n"
           "#BrainSnack #FactOrFib #TrueOrFalse #FunFacts #DidYouKnow")
    global _HK; _HK = 'dungsai'
    return _single(th, out, 'FACT OR FIB?', '🤔', 'True or false? ' + f['s'], f['s'], 'True or fib? You decide!', 'TRUE!' if ok else 'FIB!', f['e'],
                   ('That is true! ' if ok else 'That is a fib! ') + f['e'], bot_line, min(THINK, 7.0), cap, f'fact-{i}',
                   afg='#0B6B3A' if ok else '#C92A2A', header='TRUE OR FIB?', end_title='Did you guess right?', ask_bar='Comment TRUE or FIB!')


def make_quyluat(th, out, D):
    seq, ans, rule, lv = quyluat(int(os.environ.get('RID') or KC))
    isnum = all(isinstance(x, int) for x in seq); nd, nx = ('Number pattern', 'number') if isnum else ('Letter pattern', 'item')
    shown = ',  '.join(str(x) for x in seq) + ',  ?'
    spoken = ', '.join(str(x) for x in seq)
    cap = (f"🔢 Pattern Pop! {shown} (level {lv}/5)\n\n⏱️ What comes next? Type your answer in the comments!\n\n"
           "#BrainSnack #PatternPop #IQTest #BrainTeaser #MathPuzzle")
    global _HK; _HK = 'quyluat'
    return _single(th, out, 'PATTERN POP', '🔢', f'{nd}, level {lv} of 5. {spoken}. What comes next?', shown, f'Level {lv}/5 · What comes next?', str(ans), f'Rule: {rule}',
                   f'The next {nx} is {ans}. The rule: {rule}.', random.Random(KC).choice(['Beep! Pattern power!', 'Calculating... yes!', 'Numbers are my friends!']),
                   min(THINK + 2, 10.0), cap, f'ql-{seq[0]}-{ans}', header='ANSWER · THE RULE', top=f'What comes next?')


def make_tienganh(th, out, D):
    """Would You Rather: no right answer, built to start a comment war."""
    data = load_en()['wyr']
    i = spread_idx('wyr', [(x['a'] + ' ' + x['b'],) for x in data], int(os.environ.get('RID') or KC)) if not os.environ.get('RID') else int(os.environ['RID']) % len(data)
    x = data[i]; rg = random.Random(KC * 11 + 5)
    cap_a, cap_b = x['a'][0].upper() + x['a'][1:], x['b'][0].upper() + x['b'][1:]
    cat_pick = rg.choice('AB'); bot_pick = 'B' if cat_pick == 'A' else 'A'
    cap = (f"🤷 Would you rather...\n🅰️ {cap_a}\n🅱️ {cap_b}\n\n💬 Comment A or B, and tell us why!\n\n"
           "#BrainSnack #WouldYouRather #ThisOrThat #ChooseOne #FunQuestions")
    global _HK; _HK = 'tienganh'
    pick_txt = lambda p: cap_a if p == 'A' else cap_b
    return _single(th, out, 'WOULD YOU RATHER?', '🤷', f'Would you rather {x["a"]}, or {x["b"]}? Comment A or B!', f'A: {cap_a}', f'or  B: {cap_b}',
                   f'Mimi picks {cat_pick}!', f'Bolt picks {bot_pick}. What about you?', f'I pick {cat_pick}! {pick_txt(cat_pick)}!',
                   f'Bolt picks {bot_pick}. {pick_txt(bot_pick)}! Now you decide!', 6.0, cap, f'wyr-{i}', afg='#1971C2', header='OUR PICKS',
                   end_title='Comment A or B!', ask_bar='Comment A or B!')


# ------------------------------------------------------------------ Word Scramble
def _scramble(word, seed):
    rg = random.Random(seed); letters = list(word)
    for _ in range(50):
        rg.shuffle(letters)
        if ''.join(letters) != word: break
    return ' '.join(letters).upper()


def make_vuatv(th, out, D):
    words = load_en()['words']
    i = spread_idx('word', [(w['w'],) for w in words], int(os.environ.get('RID') or KC), gap=20) if not os.environ.get('RID') else int(os.environ['RID']) % len(words)
    w = words[i]; sc = _scramble(w['w'], i * 31 + KC)
    cap = (f"🔤 Word Scramble! Unscramble: {sc}\nHint: {w['c']} ({len(w['w'])} letters)\n\n⏱️ Comment your answer before the reveal!\n\n"
           "#BrainSnack #WordScramble #WordGame #Anagram #BrainTeaser")
    global _HK; _HK = 'vuatv'
    return _single(th, out, 'WORD SCRAMBLE', '🔤', f'Unscramble these letters. Hint: {w["c"]}, {len(w["w"])} letters. {sc.replace(" ", ", ")}.', sc, f'Hint: {w["c"]} · {len(w["w"])} letters',
                   w['w'].upper(), f'Category: {w["c"]}', f'The word is {w["w"]}!', random.Random(KC).choice(['Spelling bee champion!', 'Beep boop, I knew it!', 'Letters in order, perfect!']),
                   min(THINK + 2, 10.0), cap, f'word-{w["w"]}', header='THE WORD', top='Unscramble it!')





# ------------------------------------------------------------------ Emoji Charades
def make_emoji(th, out, D):
    if D.get('emoji'):
        q = dict(id=D.get('id', 'sheet'), emoji=str(D['emoji']), cat=str(D.get('cat', 'Idiom')), ans=str(D.get('ans', '')).strip(),
                 mean=str(D.get('mean', '')).strip(), g=str(D.get('g', '')).strip())
    else:
        data = load_en()['emoji']; eid = os.environ.get('EID')
        q = next((x for x in data if x['id'] == eid), None) or data[spread_idx('emoji', [(x['ans'],) for x in data], KC, gap=20)]
    ems = [e for e in q['emoji'].split() if M.emoji_img(e, 64) is not None][:5]
    words = q['ans'].split()
    guess = q.get('g') or GUESS_DEFAULT[0]
    tr = Track()
    ask = say(hook('emoji') + f" It is a {q['cat'].lower()}, {len(words)} word{'s' if len(words) > 1 else ''}.", CAT_VOICES, 'ask', CAT_RATE, CAT_PITCH)
    gs = say(guess, BOT_VOICES, 'guess', '+0%', '-6Hz', robot=True)
    a1 = say(q['ans'] + '!', CAT_VOICES, 'a1', '+0%', CAT_PITCH)
    a2 = say(q['mean'].rstrip('.') + '.' if q.get('mean') else 'Beep boop, nailed it!', BOT_VOICES, 'a2', '+6%', '-6Hz', robot=True)
    for i in range(len(ems)): tr.put(sfx_pop(), 0.05 + i * 0.3)
    e = tr.put(ask, 0.2, 'cat'); t_cd = e + 0.1; tr.put(M.synth_ticks(THINK), t_cd)
    t_gs = t_cd + 0.5; tr.put(gs, t_gs, 'bot'); t_hint = t_cd + THINK * 0.62; tr.put(sfx_pop(), t_hint)
    t_rv = t_cd + THINK; tr.put(sfx_drumroll(1.3), t_rv - 1.3); tr.put(sfx_boom(), t_rv); tr.put(sfx_ting(), t_rv); tr.put(sfx_win(), t_rv + 0.05); flash(t_rv)
    act('bot', t_gs, 'wobble', 0.9); act('cat', t_rv + 0.25, 'hop', 0.9)
    e = tr.put(a1, t_rv + 0.25, 'cat'); act('bot', e + 0.15, 'hop', 0.9); e = tr.put(a2, e + 0.15, 'bot')
    t_end = e; tr.put(get_laugh(C, 1.8) * 0.8, t_end, 'cat'); total = t_end + 1.9
    tr.put(music.calm_bgm(total, tr.speak, seed=1), 0.0)
    audio, env = tr.mix(total)
    st = Stage(th, f'EMOJI CHARADES · #{KC + 1}', '🧩', total, env, tr.speak)
    chip = pill(f"{q['cat']} · {len(words)} word{'s' if len(words) > 1 else ''}", 30, '#FFFFFF', th[5])
    PH = 290
    panel = Image.new('RGBA', (940, PH), (0, 0, 0, 0)); ImageDraw.Draw(panel).rounded_rectangle((0, 0, 939, PH - 1), 54, fill=(255, 255, 255, 225))
    n = max(1, len(ems)); gap = 940 / n; ES = int(min(200, gap * 0.86))
    for fs in (58, 50, 44, 38):
        fw = M.font(th[0], fs, th[1]); bh = int(fs * 1.85); padx = int(fs * 0.48); sp = 16
        bw = [max(int(fs * 1.7), int(fw.getlength(w)) + 2 * padx) for w in words]
        lines, cur, cw = [], [], 0
        for i, w_ in enumerate(bw):
            if cur and cw + sp + w_ > 920: lines.append(cur); cur, cw = [], 0
            cw += (sp if cur else 0) + w_; cur.append(i)
        lines.append(cur)
        if len(lines) <= 2: break
    BH = len(lines) * bh + (len(lines) - 1) * 14 + 26
    hint_n = 0 if len(words) <= 1 else max(1, len(words) // 4)  # one-word answers get no hint (it would give the answer away)

    def boxes(reveal):
        im = Image.new('RGBA', (960, BH), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = 8
        for ln in lines:
            lw = sum(bw[i] for i in ln) + sp * (len(ln) - 1); x = (960 - lw) / 2
            for i in ln:
                on = i < reveal
                d.rounded_rectangle((x, y + 7, x + bw[i], y + bh + 7), 26, fill=(0, 0, 0, 50))
                d.rounded_rectangle((x, y, x + bw[i], y + bh), 26, fill='#2BAE66' if on else '#FFFFFF', outline=th[6], width=5)
                if on:
                    a, ds = fw.getmetrics(); d.text((x + bw[i] / 2 - fw.getlength(words[i]) / 2, y + (bh - a - ds) / 2), words[i], font=fw, fill='#FFFFFF')
                else:
                    d.rounded_rectangle((x + 24, y + bh - 30, x + bw[i] - 24, y + bh - 23), 4, fill=th[6])
                x += bw[i] + sp
            y += bh + 14
        return im
    B0, B1, BA = boxes(0), boxes(hint_n), boxes(len(words))
    BY = 712 + BH / 2; top = 712 + BH + 4
    g_card = card(guess, '', BOT_FONT, None, BOT_FILL, BOT_FG, BOT_SUB, w=600, maxh=250, tail='right', max_size=48, sub_ratio=0.74)
    m_card = card(q['ans'], q.get('mean', ''), M.TAGFONT, None, '#FFFFFF', '#0B6B3A', '#1971C2', maxh=max(170, 1196 - top), max_size=46, sub_ratio=0.8)
    MY = top + (m_card.height - 192) / 2; GY2 = min(1090, top + 16 + (g_card.height - 192) / 2)
    end_p = pill('Follow for a new puzzle every day!', 29, th[6], '#FFFFFF', '🔔')

    def draw(t):
        im = st.base(t)
        paste_c(im, chip, W / 2, 335)
        im.alpha_composite(panel, (70, 400))
        for i, ch in enumerate(ems):
            p = (t + 1.5 - i * 0.3) / 0.25
            if p > 0: M.paste_emoji(im, ch, 70 + gap * i + gap / 2, 400 + PH / 2 + 8 * math.sin(t * 3 + i), max(4, int(ES * ease_back(p))))
        bx = BA if t >= t_rv else B1 if t >= t_hint else B0
        k = 1 + 0.10 * max(0, 1 - (t - t_rv) / 0.25) if t >= t_rv else 1 + 0.06 * max(0, 1 - (t - t_hint) / 0.2) if t >= t_hint else 1
        paste_c(im, bx, W / 2, BY, k)
        if t_cd <= t < t_rv:
            u = t - t_cd; frac = u - int(u)
            paste_c(im, ring(1 - u / THINK, max(1, int(math.ceil(THINK - u))), st.th[6], '#FFFFFF'), W / 2, 1330, 1 + 0.16 * max(0, 1 - frac / 0.22))
            if t_gs <= t < t_gs + len(gs) / SR + 0.9:
                paste_c(im, g_card, 640, GY2, 0.5 + 0.5 * ease_back((t - t_gs) / 0.25))
        if t >= t_rv:
            u = t - t_rv
            paste_c(im, m_card, W / 2, MY, 0.5 + 0.5 * ease_back((u - 0.2) / 0.3)); confetti(im, u, C + 9)
        if t >= t_end:
            paste_c(im, end_p, W / 2, 1330, ease_back((t - t_end) / 0.3))
        cat = '😺' if t < t_cd else '😼' if t < t_rv else '😸' if t < t_end else '😹'
        st.char(im, 'cat', cat, t, boost=1.5 if t >= t_end else 1); st.char(im, 'bot', '🤖', t, over='🤔' if t_cd <= t < t_rv else '👏' if t >= t_rv else None)
        return im

    encode(draw, total, audio, out, shots=(0.3, 1.5, t_gs + 1.0, t_hint + 0.5, t_rv + 0.6, t_rv + 2.5, t_end + 1.0))
    return (f"🧩 Emoji Charades: {' '.join(ems)}\n{q['cat']}, {len(words)} word{'s' if len(words) > 1 else ''}. Can you guess it?\n\n"
            f"👇 Drop your guess in the comments!\n\n#BrainSnack #EmojiChallenge #EmojiQuiz #GuessTheEmoji #BrainTeaser"), q['id']


# Follow / subscribe calls to action, rotated. Weekend posts only, once per series per week.
CTAS = [
    dict(say_cat="Had fun? Tap follow, and Bolt and I will cook up even better games for you, meow!",
         say_bot="Beep boop! Follow us for a daily dose of giggles!",
         title='Had fun? Follow us!', sub='Daily giggles, just for you', cap="😻 Had fun? Follow the page and Mimi and Bolt will keep the games coming every day!"),
    dict(say_cat="One tiny tap on follow, and this cat purrs all day long!",
         say_bot="My circuits are tingling already. Please follow!",
         title='One tap, one happy cat!', sub='Tap follow to make Mimi purr', cap="🐾 One tiny tap on Follow makes Mimi purr all day. Thank you!"),
    dict(say_cat="New puzzle tomorrow! Follow, or Bolt might hide the answer!",
         say_bot="Beep! I will hide it so well. Follow to find out!",
         title='New puzzle tomorrow!', sub='Follow so you never miss one', cap="🔔 New puzzle tomorrow! Follow the page so you never miss one 😼"),
    dict(say_cat="Right or wrong, your brain just got a workout! Follow for a daily brain boost!",
         say_bot="Brain muscles level up! Follow for more!",
         title='Your brain just got stronger!', sub='Follow for a daily workout', cap="🧠 Right or wrong, your brain just got a workout! Follow for a daily brain boost."),
    dict(say_cat="A little play every day keeps the brain happy. Follow to keep the habit going!",
         say_bot="Habit unlocked! Follow to keep the streak alive!",
         title='Play a little every day', sub='Follow to keep your streak', cap="🌟 A little play every day keeps the brain happy. Follow to keep the streak alive!"),
    dict(say_cat="Fun alone, funnier with friends! Follow and send this puzzle to a buddy!",
         say_bot="Share the puzzle, double the giggles!",
         title='Send it to a friend!', sub='Follow and share the fun', cap="💞 Fun alone, funnier with friends! Follow and send this puzzle to a buddy."),
]
CTA_PILLS = ['Follow Mimi and Bolt!', 'New puzzle tomorrow!', 'Follow for daily fun!']


def _cta_pick():
    return CTAS[(KC * 7 + C) % len(CTAS)]


def _append_cta(out, th):
    """Follow/subscribe end card, added to the end of one video per series per weekend."""
    tr = Track(); V = _cta_pick()
    a = say(V['say_cat'], CAT_VOICES, 'cta', CAT_RATE, CAT_PITCH)
    b = say(V['say_bot'], BOT_VOICES, 'ctab', '+0%', '-6Hz', robot=True)
    tr.put(sfx_pop(), 0.0); e = tr.put(a, 0.2, 'cat'); e = tr.put(b, e + 0.1, 'bot'); total = e + 1.3
    tr.put(music.calm_bgm(total, tr.speak, seed=2), 0.0)
    audio, env = tr.mix(total)
    st = Stage(th, PAGE_NAME.upper(), '🔔', total, env, tr.speak)
    c = card(V['title'], V['sub'], th[0], th[1], th[4], th[5], th[6], maxh=520)
    p1 = pill('Follow the page: Brain Snack', 34, th[6], '#FFFFFF', '🔔'); p2 = pill('Subscribe on YouTube: Brain Snack', 30, '#FFFFFF', th[5], '▶️')

    def draw(t):
        im = st.base(t)
        paste_c(im, c, W / 2, 700, 0.93 + 0.07 * ease_back(t / 0.32)); paste_c(im, p1, W / 2, 1010, ease_back((t - 0.3) / 0.3)); paste_c(im, p2, W / 2, 1100, ease_back((t - 0.5) / 0.3))
        st.char(im, 'cat', '😹', t, boost=1.5); st.char(im, 'bot', '🤖', t, over='👏')
        return im

    cp = f'{WORK}/cta.mp4'; encode(draw, total, audio, cp, shots=())
    j = f'{WORK}/joined.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-i', cp, '-filter_complex',
                    '[0:a]aresample=44100[a0];[1:a]aresample=44100[a1];[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]', '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', j], check=True)
    os.replace(j, out)
    return V


# ------------------------------------------------------------------ New retention games: Math Trap, Word Link, Trivia Time
_EXTRA = {}


def load_extra():
    if not _EXTRA:
        _EXTRA.update(json.load(open(os.path.join(M.ROOT, 'data', 'en_extra.json'), encoding='utf8')))
        try:
            mo = json.load(open(os.path.join(M.ROOT, 'data', 'en_more.json'), encoding='utf8'))
            for k in ('trivia', 'link'): _EXTRA[k] = list(_EXTRA.get(k, [])) + mo.get(k, [])
        except Exception as ex: print('en_more.json skipped:', ex)
    return _EXTRA


_OPW = {'+': 'plus', '-': 'minus', '×': 'times', '÷': 'divided by'}


def _mt_eval(tk):
    """Left-to-right (the common mistake); brackets are respected."""
    v = None; op = None
    for x in tk:
        if isinstance(x, str): op = x; continue
        n = _mt_eval(x) if isinstance(x, list) else x
        v = n if v is None else (v + n if op == '+' else v - n if op == '-' else v * n if op == '×' else v / n)
    return v


def _mt_str(tk):
    return ' '.join(('(' + _mt_str(x) + ')') if isinstance(x, list) else str(x) for x in tk)


def _mt_say(tk):
    return ' '.join(('open bracket ' + _mt_say(x) + ' close bracket') if isinstance(x, list) else _OPW.get(x, str(x)) for x in tk)


def math_trap(seed):
    rg = random.Random(seed * 7919 + 11)
    for _ in range(500):
        f = rg.randrange(6); a, b, c, d = (rg.randint(2, 12) for _ in range(4))
        if f == 0: tk = [a, '+', b, '×', c]
        elif f == 1: tk = [a + 8, '-', b, '×', c, '+', d]
        elif f == 2: tk = [a, '+', b * c, '÷', c]
        elif f == 3: tk = [a, '×', b, '+', c, '×', d]
        elif f == 4: tk = [a, '+', b, '×', [c + d, '-', d]]
        else: tk = [a, '×', b, '-', c * d, '÷', d]
        ans = eval(_mt_str(tk).replace('×', '*').replace('÷', '/'))
        naive = _mt_eval(tk)
        if ans != int(ans) or naive != int(naive) or ans == naive or not 1 <= ans <= 250: continue
        return tk, int(ans), int(naive), ('Brackets first, then multiply and divide, then add and subtract.' if any(isinstance(x, list) for x in tk)
                                          else 'Multiply and divide first, then add and subtract.')
    return [3, '+', 4, '×', 5], 23, 35, 'Multiply first, then add.'


def make_matht(th, out, D):
    tk, ans, naive, rule = math_trap(int(os.environ.get('RID') or KC))
    ex = _mt_str(tk)
    cap = (f"🧮 Math Trap! What is {ex} ?\n\n⏱️ No calculator! Can you avoid the trap? Comment your answer before the reveal!\n\n"
           "#BrainSnack #MathTrap #MathPuzzle #OrderOfOperations #BrainTeaser")
    global _HK; _HK = 'matht'
    return _single(th, out, 'MATH TRAP', '🧮', f'What is {_mt_say(tk)}? No calculator!', ex + ' = ?', 'Careful, there is a trap!', str(ans), f'Not {naive}! {rule}',
                   f'The answer is {ans}. {rule}', random.Random(KC).choice([f'Many people say {naive}. Beep, not this time!', f'The trap says {naive}. My circuits say {ans}!', 'Math power, activated!']),
                   min(THINK + 3, 10.0), cap, f'mt-{ex}', header='ANSWER', top='Solve it!', end_title='Did you fall for it?', ask_bar='Comment your answer!')


def make_link(th, out, D):
    data = load_extra()['link']
    i = spread_idx('link', [(' '.join(x['w']),) for x in data], int(os.environ.get('RID') or KC), gap=15) if not os.environ.get('RID') else int(os.environ['RID']) % len(data)
    x = data[i]; where = 'after' if x['p'] == 'a' else 'before'
    q = ' · '.join(w.upper() for w in x['w'])
    cap = (f"🔗 Word Link! Which one word goes {where} all three?\n{q}\n\n⏱️ Comment your answer before the reveal!\n\n"
           "#BrainSnack #WordLink #WordGame #BrainTeaser #WordPuzzle")
    global _HK; _HK = 'link'
    return _single(th, out, 'WORD LINK', '🔗', f'Which one word goes {where} all three? {", ".join(x["w"])}.', q, f'One word fits {where} all three. What is it?',
                   x['a'].upper(), ', '.join(x['f']), f'The word is {x["a"]}! {", ".join(x["f"])}.', random.Random(KC).choice(['Linked and loaded!', 'Beep boop, easy!', 'My brain just clicked!']),
                   min(THINK + 1, 9.0), cap, f'link-{x["a"]}-{x["w"][0]}', header='THE MISSING LINK', top='Find the link!')


def make_trivia(th, out, D):
    data = load_extra()['trivia']
    i = spread_idx('trivia', [(x['q'],) for x in data], int(os.environ.get('RID') or KC), gap=15) if not os.environ.get('RID') else int(os.environ['RID']) % len(data)
    x = data[i]; opts = [x['a']] + list(x['w']); random.Random(i * 31 + KC).shuffle(opts)
    L = 'ABCD'; ci = opts.index(x['a']); letter = L[ci]
    cap = (f"🧠 Trivia Time! {x['q']}\n" + '\n'.join(f'{L[k]}) {o}' for k, o in enumerate(opts)) +
           "\n\n⏱️ Comment A, B, C or D before the reveal!\n\n#BrainSnack #TriviaTime #QuizTime #GeneralKnowledge #TriviaQuestions")
    global _HK; _HK = 'trivia'
    pills = [pill(f'{L[k]}  {o}', 40, '#FFFFFF', th[5]) for k, o in enumerate(opts)]
    good = [pill(f'{L[k]}  {o}', 40, '#2BAE66' if k == ci else '#E9ECEF', '#FFFFFF' if k == ci else '#868E96') for k, o in enumerate(opts)]

    def extra(im, rev, ended):
        if ended: return
        for k in range(4):
            paste_c(im, (good if rev else pills)[k], W / 2 + (-262 if k % 2 == 0 else 262), 985 + 88 * (k // 2), 1.0)
    spoken = ' '.join(f'{L[k]}, {o}.' for k, o in enumerate(opts))
    return _single(th, out, 'TRIVIA TIME', '🧠', f'{x["q"]} {spoken}', x['q'], 'A, B, C or D?', f'{letter}: {x["a"]}', x['e'], f'The answer is {letter}, {x["a"]}! {x["e"]}',
                   random.Random(KC).choice(['I knew it! Well, I guessed!', 'Brain power!', 'Beep boop, I love trivia!']), min(THINK, 7.0), cap, f'trivia-{i}',
                   header='THE ANSWER', end_title='How many did you get?', ask_bar='Comment A, B, C or D!', qh=380, extra=extra, bub=False)


# ------------------------------------------------------------------ Cup Shuffle (5 rounds, faster each time, different hidden animals, Bolt's wrong guess + bubble hammer)
_CUPC = ['#E03131', '#1C7ED6', '#F59F00', '#2F9E44', '#AE3EC9', '#12B886']
_CUPS = {}
_ITEMS = [('cat', '😺'), ('puppy', '🐶'), ('bunny', '🐰'), ('panda', '🐼'), ('fox', '🦊'), ('chick', '🐥'), ('monkey', '🐵'), ('frog', '🐸'), ('penguin', '🐧'),
          ('unicorn', '🦄'), ('duck', '🦆'), ('hamster', '🐹'),
          ('octopus', '🐙'), ('lion', '🦁'), ('tiger', '🐯'), ('piggy', '🐷'), ('cow', '🐮'), ('owl', '🦉'), ('turtle', '🐢'), ('whale', '🐳'), ('koala', '🐨'), ('ghost', '👻'),
          ('pizza', '🍕'), ('donut', '🍩'), ('strawberry', '🍓'), ('star', '⭐'), ('diamond', '💎'), ('rocket', '🚀'), ('gift', '🎁'), ('ladybug', '🐞'), ('dino', '🦖'), ('alien', '👽')]
_TREASURE = [('gold coin', '🪙'), ('money bag', '💰'), ('golden key', '🔑'), ('crown', '👑'), ('ring', '💍'), ('trophy', '🏆'), ('cash', '💵'), ('gold medal', '🥇'),
             ('magic wand', '🪄'), ('birthday cake', '🎂'), ('balloon', '🎈'), ('red heart', '❤️'), ('lightbulb', '💡'), ('treasure map', '🗺️'), ('golden ticket', '🎫'), ('guitar', '🎸'),
             ('soccer ball', '⚽'), ('candy', '🍬'), ('rose', '🌹'), ('camera', '📸')]
_SAME = ['#1C7ED6', '#2F9E44', '#AE3EC9', '#E8590C', '#0CA678', '#D6336C', '#F59F00', '#E03131']


def _cup_img(w, col):
    if (w, col) in _CUPS: return _CUPS[(w, col)]
    h = int(w * 1.15); im = Image.new('RGBA', (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rgb = M.hexrgb(col); dark = tuple(int(c * 0.7) for c in rgb); light = tuple(min(255, int(c * 1.25) + 20) for c in rgb)
    x0, y0 = 10, 10
    d.polygon([(x0 + 0.13 * w, y0), (x0 + 0.87 * w, y0), (x0 + w, y0 + h), (x0, y0 + h)], fill=rgb)
    d.ellipse((x0 + 0.13 * w, y0 - 0.07 * w, x0 + 0.87 * w, y0 + 0.07 * w), fill=dark)
    d.polygon([(x0 + 0.26 * w, y0 + 0.12 * h), (x0 + 0.38 * w, y0 + 0.12 * h), (x0 + 0.30 * w, y0 + 0.85 * h), (x0 + 0.14 * w, y0 + 0.85 * h)], fill=light)
    d.rectangle((x0 + 0.02 * w, y0 + 0.88 * h, x0 + 0.98 * w, y0 + h), fill=dark)
    _CUPS[(w, col)] = im
    return im


def _hammer(phi, alpha=1.0):
    """Bubble hammer image + head position offset. phi = degrees above horizontal (0 = head level with pivot, pointing left)."""
    L = 360; a = math.radians(phi); hx, hy = -L * math.cos(a), -L * math.sin(a)
    S = 900; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S // 2
    d.line((c, c, c + hx, c + hy), fill='#A0612B', width=30)
    r = 95; cx, cy = c + hx, c + hy
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill='#74C0FC', outline='#1C7ED6', width=8)
    d.ellipse((cx - r * 0.55, cy - r * 0.6, cx - r * 0.15, cy - r * 0.2), fill=(255, 255, 255, 200))
    if alpha < 1: im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
    return im


def _head_hit(im, x, y, size, u):
    """Comic hit on the robot's head: starburst + shock ring + a lump that swells. u = seconds since the hit."""
    if u < 0: return
    hx, hy = x - 0.06 * size, y - 0.43 * size; ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    if u < 0.35:
        k = u / 0.35; al = int(255 * (1 - k)); R_ = size * (0.35 + 0.9 * k)
        pts = []
        for i in range(24):
            r_ = R_ if i % 2 == 0 else R_ * 0.45; a_ = i * math.pi / 12 + 0.2; pts.append((hx + r_ * math.cos(a_), hy + r_ * math.sin(a_)))
        d.polygon(pts, fill=(255, 235, 59, al), outline=(255, 255, 255, al))
        d.ellipse((hx - R_ * 1.3, hy - R_ * 1.3, hx + R_ * 1.3, hy + R_ * 1.3), outline=(255, 255, 255, al), width=10)
        for i in range(10):
            a_ = i * math.pi / 5 + 0.1; d.line([(hx + R_ * 1.35 * math.cos(a_), hy + R_ * 1.35 * math.sin(a_)), (hx + R_ * 1.8 * math.cos(a_), hy + R_ * 1.8 * math.sin(a_))], fill=(255, 255, 255, al), width=7)
    g = min(1.0, u / 0.25); lr = size * 0.13 * (0.4 + 0.6 * g) * (1 + 0.06 * math.sin(u * 14))
    lx, ly = x + 0.14 * size, y - 0.5 * size
    d.ellipse((lx - lr, ly - lr * 0.9, lx + lr, ly + lr * 0.9), fill=(255, 120, 130, 255), outline=(190, 40, 60, 255), width=5)
    d.ellipse((lx - lr * 0.55, ly - lr * 0.6, lx - lr * 0.05, ly - lr * 0.15), fill=(255, 215, 220, 220))
    for i in range(3): d.line([(lx - lr * 0.5 + i * lr * 0.5, ly - lr * 1.15), (lx - lr * 0.6 + i * lr * 0.6, ly - lr * 1.5)], fill=(190, 40, 60, 255), width=4)
    im.alpha_composite(ov)


def _shake(im, u, dur=0.5, amp=26, zoom=0.09):
    if not 0 <= u < dur: return
    k = 1 - u / dur; z = 1 + zoom * k; dx, dy = int(amp * k * math.sin(u * 90)), int(amp * k * math.cos(u * 70)); cw_, ch_ = int(W / z), int(H / z)
    im.paste(im.crop(((W - cw_) // 2 + dx, (H - ch_) // 2 + dy, (W + cw_) // 2 + dx, (H + ch_) // 2 + dy)).resize((W, H), Image.BILINEAR))


def make_cups(th, out, D):
    rg = random.Random(KC * 53 + 7)
    names = rg.sample(_TREASURE, 2) + rg.sample(_ITEMS, 3); rg.shuffle(names); pal = rg.sample(_CUPC + ['#D6336C', '#E8590C'], 6); sm = rg.sample(_SAME, 3)
    extra = KC % 3
    base = [dict(n=3, m=3, d0=0.70, think=3.0, same=False, gag=False), dict(n=4, m=5, d0=0.55, think=3.0, same=False, gag=False),
            dict(n=4, m=7, d0=0.45, think=3.5, same=True, gag=True), dict(n=5, m=8, d0=0.36, think=3.5, same=True, gag=False),
            dict(n=6, m=11, d0=0.27, think=4.0, same=True, gag=True)]
    tr = Track(); HK = 2.7; HH = 1.35  # cold open: Bolt guesses wrong and gets bonked (HK = its length, HH = the hit)
    tr.put(sfx_whoosh(), 0.0); tr.put(sfx_pop(), 0.35)
    tr.put(say('Is it this one? Beep!', BOT_VOICES, 'hk1', '+8%', '-6Hz', robot=True), 0.1, 'bot')
    tr.put(sfx_whoosh() * 0.8, HH - 0.3); tr.put(sfx_buzz(), HH); tr.put(sfx_boom() * 0.9, HH); tr.put(sfx_pop(), HH + 0.05); flash(HH)
    tr.put(say('Ouch! My circuits!', BOT_VOICES, 'hk2', '+0%', '-6Hz', robot=True), HH + 0.2, 'bot')
    tr.put(sfx_whoosh(), HK - 0.15)
    e = tr.put(say(hook('cups') + ' Find the hidden surprise!', CAT_VOICES, 'in', CAT_RATE, CAT_PITCH), HK + 0.25, 'cat'); t = e + 0.2
    R = []
    for r, B in enumerate(base):
        n, m, d0, think = B['n'], B['m'] + (extra if r else 0), B['d0'], B['think']; nm, em = names[r]
        while True:
            cat0 = rg.randrange(n); occ = list(range(n)); sw = []
            for k in range(m):
                i = occ.index(cat0) if rg.random() < 0.65 else rg.randrange(n)
                j = rg.choice([x for x in range(n) if x != i]); sw.append((i, j)); occ[i], occ[j] = occ[j], occ[i]
            fs = occ.index(cat0)
            if fs != cat0: break
        line = [f'Round one. Find the {nm}!', f'Round two. Find the {nm}. Faster!', f'Round three. Now the cups all look the same. Find the {nm}!',
                f'Round four. Find the {nm}. Even faster!', f'Final round. Find the {nm}. Super fast!'][r]
        t0 = t; tr.put(sfx_whoosh(), t); e = tr.put(say(line, CAT_VOICES, f'r{r}', CAT_RATE, CAT_PITCH), t + 0.1, 'cat')
        if r in (2, 4): e = tr.put(say(['', '', 'Wait, the cups look identical now?!', '', 'My eyes are spinning! Beep!'][r], BOT_VOICES, f'q{r}', '+0%', '-6Hz', robot=True), e + 0.1, 'bot'); act('bot', e - 0.9, 'wobble', 1.0)
        t_lift = e + 0.2
        tr.put(sfx_pop(), t_lift); tr.put(sfx_pop(), t_lift + 1.3)
        tt = t_lift + 1.7; swl = []
        for k, (i, j) in enumerate(sw):
            d = d0 * (1 - 0.4 * k / max(1, m - 1)); swl.append((tt, d, i, j)); tr.put(sfx_whoosh() * 0.45, tt); tt += d + 0.04
        t_th = tt + 0.25; tr.put(M.synth_ticks(think), t_th); t_rv = t_th + think; G = None
        if B['gag']:
            ws = rg.choice([x for x in range(n) if x != fs]); g0 = t_rv + 0.1
            tr.put(say('Is it this one? Beep!', BOT_VOICES, f'g{r}', '+0%', '-6Hz', robot=True), g0 + 0.5, 'bot')
            G = dict(ws=ws, g0=g0, open=g0 + 0.6, hs=g0 + 1.7, hit=g0 + 1.95, ret=g0 + 3.0, end=g0 + 3.5)
            tr.put(sfx_buzz(), G['hit']); tr.put(sfx_pop(), G['hit'])
            tr.put(say('Ouch! My circuits!', BOT_VOICES, f'o{r}', '+0%', '-6Hz', robot=True), G['hit'] + 0.15, 'bot')
            t_rv = G['end'] + 0.1
        tr.put(sfx_drumroll(1.2) * 0.8, t_rv - 1.2); tr.put(sfx_boom(), t_rv); flash(t_rv); act('cat', t_rv + 0.1, 'hop', 0.9)
        tr.put(sfx_ting(), t_rv); tr.put(sfx_win(), t_rv + 0.05)
        if r < 4: e = tr.put(say(f'Cup number {fs + 1}! The {nm}!', CAT_VOICES, f'a{r}', CAT_RATE, CAT_PITCH), t_rv + 0.1, 'cat')
        else:
            e = tr.put(say(f'Cup number {fs + 1}! The {nm}!', CAT_VOICES, 'a4', CAT_RATE, CAT_PITCH), t_rv + 0.1, 'cat')
            e = tr.put(say('Beep boop, I lost track of everything!', BOT_VOICES, 'a5', '+0%', '-6Hz', robot=True), e + 0.1, 'bot')
        R.append(dict(n=n, cat0=cat0, fs=fs, sw=swl, t0=t0, t_lift=t_lift, t_th=t_th, t_rv=t_rv, think=think, t_end=e + 0.9, G=G, same=B['same'], nm=nm, em=em,
                      col=sm[(r - 2) % 3] if B['same'] else None, pal=pal)); t = e + 0.9
    lg = get_laugh(C, 2.4); t_end = t; e = tr.put(say('So, how many rounds did you find? Tell us in the comments!', CAT_VOICES, 'z', CAT_RATE, CAT_PITCH), t + 0.1, 'cat'); tr.put(lg * 0.9, e + 0.15, 'cat'); total = e + 0.15 + 2.7
    R[-1]['t_end'] = total + 1
    tr.put(music.calm_bgm(total, tr.speak, seed=3), 0.0)
    audio, env = tr.mix(total)
    st = Stage(th, f'CUP SHUFFLE · #{KC + 1}', '🥤', total, env, tr.speak)
    labels = [pill(str(k + 1), 44, '#FFFFFF', th[5]) for k in range(6)]
    tags = ['', ' · FASTER', ' · SAME CUPS!', ' · FASTER!', ' · SUPER FAST!']
    banners = [pill(f'ROUND {i + 1}/5 · FIND THE {q["nm"].upper()}{tags[i]}', 34, th[6], '#FFFFFF', q['em']) for i, q in enumerate(R)]
    revp = [pill(f'CUP {q["fs"] + 1}!', 54, '#2BAE66', '#FFFFFF', q['em']) for q in R]
    cdl = pill('Comment the cup number!', 32, '#FFFFFF', th[5]); bonk = pill('BONK!', 76, '#F03E3E', '#FFFFFF')
    end_p = pill('How many rounds did you get?', 44, th[6], '#FFFFFF', '⏱️'); nxt = teaser(); end_e = pill(f'{nxt[0]} · {nxt[1]}', 32, '#FFFFFF', th[5], '⏰')
    YT = 850

    def sx(n, s): sp = min(300, 940 / n); return W / 2 + (s - (n - 1) / 2) * sp

    def cold_open(t):
        im = st.base(t); n = 3; sp = min(300, 940 / n); cw = int(min(230, sp * 0.8)); chh = int(cw * 1.15); xt = sx(n, 1); yt = YT - chh - 130
        pal = R[0]['pal']; lift = 0.0
        if 0.45 <= t < 0.85: lift = 0.8 * ease((t - 0.45) / 0.3)
        elif 0.85 <= t < HH + 0.9: lift = 0.8 if t < HH + 0.5 else 0.8 * (1 - ease((t - HH - 0.5) / 0.4))
        for c in range(3):
            x = sx(n, c); lf = lift if c == 1 else 0.0
            if c == 1 and lf > 0.02: M.paste_emoji(im, '💨', x, YT - cw * 0.35, int(cw * 0.6))
            paste_c(im, _cup_img(cw, pal[c]), x, YT - chh / 2 - lf * chh * 1.1); soft_shadow(im, x, YT + 10, cw, 16, 70)
        hx0, hy0 = 830, 1330
        if t < 0.5: p = ease(t / 0.5); bx = hx0 + (xt - hx0) * p; by = hy0 + (yt - hy0) * p - 180 * math.sin(math.pi * p)
        else: bx, by = xt, yt + 8 * math.sin(t * 9)
        over = '❓' if t < HH else '💫'
        if HH - 0.35 <= t < HH + 1.2:
            if t < HH - 0.1: phi = 125 - 45 * ease((t - (HH - 0.35)) / 0.25)
            elif t < HH: phi = 80 * (1 - ((t - (HH - 0.1)) / 0.1) ** 2)
            else: phi = 0
            hm = _hammer(phi); pvx, pvy = xt + 360, by - 20
            if t >= HH:
                u = t - HH; bx += 22 * math.sin(u * 55) * max(0, 1 - u / 0.6); by += 28 * max(0, 1 - u / 0.2) + 6 * math.sin(u * 20)
        else: hm = None
        st.char(im, 'cat', '😹' if t >= HH + 0.1 else '😺', t, over=None); st.char(im, 'bot', '🤖', t, over=over, x=bx, y=by, size=int(240 + (50 * max(0, 1 - (t - HH) / 0.25) if t >= HH else 0)))
        if hm: _paste_clip(im, hm, pvx, pvy)
        if t >= HH: _head_hit(im, bx, by, 240, t - HH)
        if HH <= t < HH + 1.3:
            u = t - HH; paste_c(im, bonk, xt, by - 175, (1.5 if u < 0.2 else 1.15) * ease_back(u / 0.2))
            for k in range(6):
                a = k * 1.05 + u * 6; rr = 70 + 120 * min(1, u / 0.5); M.paste_emoji(im, '⭐' if k % 2 else '💥', xt + rr * math.cos(a), by - 20 + rr * 0.6 * math.sin(a), 56, alpha=max(0, 1 - u / 1.2))
            _shake(im, u, 0.6, 34, 0.12)
        if t >= HH + 0.9: paste_c(im, hkp, W / 2, 1060, ease_back((t - HH - 0.9) / 0.3))
        return im

    hkp = pill('Can YOU find the hidden surprise?', 40, '#FFFFFF', th[5], '🔍')

    def draw(t):
        if t < HK: return cold_open(t)
        im = st.base(t)
        r = 0
        for k, q in enumerate(R):
            if t >= q['t0']: r = k
        q = R[r]; n = q['n']; sp = min(300, 940 / n); cw = int(min(230, sp * 0.8)); chh = int(cw * 1.15); G = q['G']
        occ = list(range(n)); cur = None
        for (s0, d, i, j) in q['sw']:
            if t >= s0 + d: occ[i], occ[j] = occ[j], occ[i]
            else:
                if t >= s0: cur = (s0, d, i, j)
                break
        pos = {c: [sx(n, s), 0.0] for s, c in enumerate(occ)}
        if cur:
            s0, d, i, j = cur; p = ease((t - s0) / d); a, b = occ[i], occ[j]; arc = min(90, abs(i - j) * 42 + 30) * math.sin(math.pi * p)
            pos[a] = [sx(n, i) + (sx(n, j) - sx(n, i)) * p, arc]; pos[b] = [sx(n, j) + (sx(n, i) - sx(n, j)) * p, -arc * 0.6]
        lift = 0.0; tl = q['t_lift']
        if tl <= t < tl + 0.35: lift = ease((t - tl) / 0.35)
        elif tl + 0.35 <= t < tl + 1.15: lift = 1.0
        elif tl + 1.15 <= t < tl + 1.5: lift = 1 - ease((t - tl - 1.15) / 0.35)
        elif t >= q['t_rv']: lift = ease_back((t - q['t_rv']) / 0.4)
        wl = 0.0; wc = None
        if G:
            wc = occ[G['ws']] if t >= q['sw'][-1][0] else None
            if G['open'] <= t < G['ret']: wl = 0.8 * ease((t - G['open']) / 0.3)
            elif G['ret'] <= t < G['ret'] + 0.35: wl = 0.8 * (1 - ease((t - G['ret']) / 0.35))
        for c in sorted(pos, key=lambda c: pos[c][1]):
            x, arc = pos[c]; lf = min(1.0, lift) if c == q['cat0'] else 0.0
            if c == q['cat0'] and lf > 0.02: M.paste_emoji(im, q['em'], x, YT - cw * 0.42, int(cw * 0.85))
            if c == wc and wl > 0.02: M.paste_emoji(im, '💨', x, YT - cw * 0.35, int(cw * 0.6))
            col = q['col'] or q['pal'][c]
            paste_c(im, _cup_img(cw, col), x, YT - chh / 2 - (lf if c != wc else wl) * chh * 1.1 - arc)
            soft_shadow(im, x, YT + 10, cw, 16, 70)
        if q['t_th'] <= t:
            for s in range(n): paste_c(im, labels[s], sx(n, s), YT + 80, 1.0)
        if t >= q['t_rv'] and t < q['t_end']: paste_c(im, revp[r], W / 2, 330, ease_back((t - q['t_rv']) / 0.3)); confetti(im, t - q['t_rv'], C + r)
        else: paste_c(im, banners[r], W / 2, 330, 0.8 + 0.2 * ease_back((t - q['t0']) / 0.3))
        hamr = None; botx = boty = None; over = '🤔' if q['t_th'] <= t < q['t_rv'] else '👏' if t >= q['t_rv'] else None; bsize = None
        if G and G['g0'] <= t < G['ret'] + 0.5:
            xt = sx(n, G['ws']); yt = YT - chh - 130; hx0, hy0 = 830, 1330
            if t < G['g0'] + 0.55: p = ease((t - G['g0']) / 0.55); botx = hx0 + (xt - hx0) * p; boty = hy0 + (yt - hy0) * p - 160 * math.sin(math.pi * p)
            elif t < G['ret']: botx, boty = xt, yt + 8 * math.sin(t * 9)
            else: p = ease((t - G['ret']) / 0.5); botx = xt + (hx0 - xt) * p; boty = yt + (hy0 - yt) * p - 120 * math.sin(math.pi * p)
            bsize = 230
            over = '❓' if G['open'] <= t < G['hit'] else '💫' if G['hit'] <= t < G['ret'] else None
            if G['hs'] - 0.3 <= t < G['ret']:
                if t < G['hs']: phi = 110 - 35 * ease((t - (G['hs'] - 0.3)) / 0.3)
                elif t < G['hit']: phi = 75 * (1 - ((t - G['hs']) / (G['hit'] - G['hs'])) ** 2)
                else: phi = 0
                hm = _hammer(phi); pvx, pvy = xt + 360, boty - 20
                if t >= G['hit']: botx += 10 * math.sin((t - G['hit']) * 50) * max(0, 1 - (t - G['hit']) / 0.5)
                hamr = (hm, pvx, pvy)
            if G['hit'] <= t < G['ret']: paste_c(im, bonk, xt, boty - 165, ease_back((t - G['hit']) / 0.2))
        if q['t_th'] <= t < q['t_rv'] and not (G and G['g0'] <= t): pass
        if q['t_th'] <= t < (G['g0'] if G else q['t_rv']):
            u = t - q['t_th']; frac = u - int(u)
            paste_c(im, ring(1 - u / q['think'], max(1, int(math.ceil(q['think'] - u))), st.th[6], '#FFFFFF'), W / 2, 1330, 1 + 0.16 * max(0, 1 - frac / 0.22))
            paste_c(im, cdl, W / 2, 1150)
        if t >= t_end:
            u = t - t_end; paste_c(im, end_p, W / 2, 1050, ease_back(u / 0.3)); paste_c(im, end_e, W / 2, 1135, ease_back((u - 0.15) / 0.3))
        cat = '😺' if t < q['t_th'] else '😼' if t < q['t_rv'] else '😹' if t >= t_end else '😸'
        st.char(im, 'cat', cat, t, boost=1.5 if t >= t_end else 1.0)
        if botx is None: st.char(im, 'bot', '🤖', t, over=over)
        else: st.char(im, 'bot', '🤖', t, over=over, x=botx, y=boty, size=bsize)
        if hamr: _paste_clip(im, hamr[0], hamr[1], hamr[2])
        if G and botx is not None and G['hit'] <= t < G['ret'] + 0.4: _head_hit(im, botx, boty, bsize, t - G['hit']); _shake(im, t - G['hit'], 0.5, 22, 0.07)
        return im

    g1, g3 = R[2]['G'], R[4]['G']
    encode(draw, total, audio, out, shots=(0.4, HH - 0.15, HH + 0.1, HH + 0.45, HH + 1.1, HK + 0.3, R[0]['t_lift'] + 0.7, R[1]['sw'][1][0] + 0.15, g1['open'] + 0.5, g1['hit'] + 0.3, R[1]['sw'][2][0] + 0.1, g3['hit'] + 0.3, R[3]['sw'][3][0] + 0.1, R[4]['t_rv'] + 0.6))
    cap = ("🥤 Cup Shuffle! Watch the cups, follow the hidden surprise, and tell us which cup it is under.\n\n⏱️ 5 rounds, getting faster and trickier! How many rounds did you find? Comment 1 to 5, plus your cup numbers!\n\n"
           "#BrainSnack #CupShuffle #ShellGame #EyeTest #BrainTeaser")
    return cap, f'cups-{KC % 9}-' + ''.join(str(q['fs']) for q in R)



# ------------------------------------------------------------------ Big Contest: two over-the-top contestants, the last one is a relatable twist
_CT = []


def sfx_bonk():
    """Tiếng gõ BỐP: cú thịch trầm + tiếng click + tiếng lò xo boing."""
    t = _t(0.5); thump = np.sin(2 * np.pi * (170 * np.exp(-t * 9) + 45) * t) * np.exp(-t * 11)
    click = np.random.default_rng(5).standard_normal(len(t)) * np.exp(-t * 90) * 0.5
    boing = np.sin(2 * np.pi * (330 + 90 * np.sin(2 * np.pi * 11 * t)) * t) * np.exp(-t * 6) * np.minimum(1, t * 25) * 0.28
    return (thump * 0.95 + click + boing) * 0.85


def sfx_riser(d=0.45):
    t = _t(d); return np.sin(2 * np.pi * (260 + 900 * (t / d) ** 2) * t) * (t / d) * 0.13


def _ct_data():
    if not _CT: _CT.extend(json.load(open(os.path.join(M.ROOT, 'data', 'contest.json'), encoding='utf8')))
    return _CT


def sfx_scratch():
    t = _t(0.6); f = 950 * np.exp(-t * 5.5) + 70; ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sign(np.sin(ph)) * 0.45 + np.random.default_rng(9).standard_normal(len(t)) * 0.35) * np.exp(-t * 3.5) * 0.5


def sfx_siren(d=1.6):
    t = _t(d); ph = 2 * np.pi * np.cumsum(720 + 260 * np.sin(2 * np.pi * 2.0 * t)) / SR
    return np.sin(ph) * np.minimum(1, t * 30) * np.minimum(1, (d - t) * 6) * 0.3


def sfx_ring(d=1.5):
    t = _t(d); env = ((t % 0.75) < 0.4).astype(float) * np.minimum(1, (d - t) * 8)
    return (np.sin(2 * np.pi * 1400 * t) + np.sin(2 * np.pi * 1750 * t)) * np.sign(np.sin(2 * np.pi * 20 * t) + 0.3) * env * 0.16


def sfx_clap(d=1.8, seed=1):
    rng = np.random.default_rng(seed); out = np.zeros(int(SR * d))
    for _ in range(70):
        s = int(rng.uniform(0, d - 0.1) * SR); n = int(SR * 0.05); tt = np.arange(n) / SR
        out[s:s + n] += rng.standard_normal(n) * np.exp(-tt * 110) * rng.uniform(0.15, 0.5)
    return out * np.minimum(1, (d - np.arange(len(out)) / SR) * 2.5) * 0.7


_CT_MODES = {
    'stage': dict(card=(255, 255, 255, 235), ink='#1B1B2F', crowd='😀😮😄🤩😎🥳😃', judges=[('🧐','🎩'),('😎','🎧'),('🤨','🎀'),('🤓','👑'),('🥸',''),('🤠',''),('👩','🎀'),('👨','🎩'),('👵','👓'),('👴','🧢'),('🧔','')], frame=None, label='STAGE'),
    'class': dict(card=(31, 93, 58, 255), ink='#FFFFFF', crowd='👦👧🧒👦👧🧒👶', judges=[('👩','🎓'),('👨','👓'),('🧔','🎓'),('👵','👓'),('👴','🎩'),('🤓','🎓'),('🧐','🎓'),('👩','🎀')], frame='#8B5A2B', label='CLASSROOM'),
    'family': dict(card=(255, 244, 224, 255), ink='#5B3A1A', crowd='👶🐶🐱👦👧🐰🐥', judges=[('👴','🧢'),('👵','👓'),('👩','🎀'),('👨','🎩'),('👧','🎀'),('👦','🧢'),('🧔',''),('👱','')], frame=None, label='FAMILY'),
    'live': dict(card=(11, 29, 77, 255), ink='#FFFFFF', crowd='🥳😮🤩😄😎😃🙌', judges=[('😎','🎧'),('🤩','🎧'),('🧐','🎩'),('🤓','👓'),('😏','🧢'),('🥸',''),('🤠','')], frame='#FFD43B', label='LIVE'),
}


def _ct_prop(mode):
    """Lớp trang trí tĩnh theo kiểu hiển thị: rèm sân khấu, bàn giám khảo, ghế, khán đài..."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 1185, W - 90, 1345), 36, fill='#7A4B21'); d.rounded_rectangle((90, 1185, W - 90, 1215), 16, fill='#A8692F')
    if mode == 'stage':
        for x0, x1 in ((0, 96), (W - 96, W)):
            d.rectangle((x0, 300, x1, 1100), fill='#B0182B')
            for xx in range(x0 + 10, x1, 22): d.rectangle((xx, 300, xx + 8, 1100), fill='#C92A3D')
            d.rectangle((x1 - 8 if x0 == 0 else x0, 300, x1 if x0 == 0 else x0 + 8, 1100), fill='#F2C94C')
        for xx in range(0, W + 90, 90): d.ellipse((xx - 52, 262, xx + 52, 352), fill='#B0182B', outline='#F2C94C', width=4)
        d.polygon([(250, 300), (100, 1060), (420, 1060)], fill=(255, 255, 255, 30)); d.polygon([(W - 250, 300), (W - 100, 1060), (W - 420, 1060)], fill=(255, 255, 255, 30))
    elif mode == 'class':
        d.rounded_rectangle((50, 1490, W - 50, 1545), 20, fill='#9C6B3A'); d.rectangle((120, 1545, 150, 1600), fill='#6B4423'); d.rectangle((W - 150, 1545, W - 120, 1600), fill='#6B4423')
    elif mode == 'family':
        d.rounded_rectangle((40, 1465, W - 40, 1580), 50, fill='#8E3B46'); d.rounded_rectangle((20, 1430, 130, 1590), 40, fill='#7A2F3A'); d.rounded_rectangle((W - 130, 1430, W - 20, 1590), 40, fill='#7A2F3A')
    else:
        for k in range(3): d.rectangle((0, 1385 + k * 55, W, 1385 + k * 55 + 50), fill=(70 + k * 25, 80 + k * 25, 100 + k * 25, 255))
    return im


def _ct_card(mode, text_lines=None):
    cfg = _CT_MODES[mode]; im = Image.new('RGBA', (940, 600), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if cfg['frame']: d.rounded_rectangle((0, 0, 939, 599), 46, fill=cfg['frame']); d.rounded_rectangle((16, 16, 923, 583), 34, fill=cfg['card'])
    else: d.rounded_rectangle((0, 0, 939, 599), 46, fill=cfg['card'])
    return im


def _wrap_img(text, size, fg, maxw=860, lines=3, weight=None):
    f = M.font(M.TAGFONT, size, weight); words = text.split(); rows, cur = [], ''
    for w_ in words:
        if cur and f.getlength(cur + ' ' + w_) > maxw: rows.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    rows.append(cur)
    if len(rows) > lines: return _wrap_img(text, size - 6, fg, maxw, lines, weight)
    a, ds = f.getmetrics(); lh = int((a + ds) * 1.08); im = Image.new('RGBA', (maxw + 40, lh * len(rows) + 24), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k, r_ in enumerate(rows): d.text(((im.width - f.getlength(r_)) / 2, 8 + k * lh), r_, font=f, fill=fg)
    return im


_JCOL = ['#E03131', '#1C7ED6', '#2F9E44', '#F59F00', '#AE3EC9', '#0CA678', '#F06595']
_JBG = ['#FFE3E3', '#D0EBFF', '#D3F9D8', '#FFF3BF', '#F3D9FA', '#C3FAE8', '#FFDEEB']


def _paddle(n, col='#E03131'):
    im = Image.new('RGBA', (150, 180), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, 144, 174), 22, fill='#FFFFFF', outline=col, width=7)
    f = M.font(M.TAGFONT, 96 if n < 10 else 80); t = str(n); a, ds = f.getmetrics(); d.text((75 - f.getlength(t) / 2, 90 - (a + ds) / 2), t, font=f, fill=col)
    return im


_CT_POOL = {
    'stage': ['😀', '😮', '😄', '🤩', '😎', '🥳', '😃', '🤠', '😍', '😆', '🧐', '🙂'],
    'class': ['👦', '👧', '🧒', '🤓', '😴', '🤪', '😎', '🙂', '😅', '🥱'],
    'family': ['👶', '🐶', '🐱', '👦', '👧', '🐰', '🐥', '👴', '👵', '🦜', '🐹'],
    'live': ['🥳', '😮', '🤩', '😄', '😎', '😃', '🙌', '🤳', '😍', '🤯'],
}
_CT_TRAITS = ['jump', 'wave', 'phone', 'cheer100', 'happycry', 'faint', 'jump', 'wave']
_CT_ENTR = ['left', 'right', 'drop', 'zoom', 'spin']


def _curtain(im, p):
    if p >= 1: return
    d = ImageDraw.Draw(im); half = int(W / 2 * (1 - p))
    for x0, x1 in ((0, half), (W - half, W)):
        d.rectangle((x0, 250, x1, 1620), fill='#B0182B')
        for xx in range(x0, x1, 36): d.rectangle((xx, 250, xx + 12, 1620), fill='#8E1020')
    d.rectangle((half - 8, 250, half, 1620), fill='#F2C94C'); d.rectangle((W - half, 250, W - half + 8, 1620), fill='#F2C94C')


def make_contest(th, out, D):
    data = _ct_data()
    rid = os.environ.get('RID') or D.get('rid')
    if rid and str(rid).strip():
        r_ = str(rid).strip(); ep = next((e for e in data if e['id'] == r_), None) or data[int(r_) % len(data) if r_.isdigit() else 0]
    else:
        ep = data[spread_idx('contest', [(e['id'] + ' ' + e['title'],) for e in data], KC, 4)]
    mode = (os.environ.get('MODE') or D.get('mode') or ep['mode']).strip().lower(); mode = mode if mode in _CT_MODES else ep['mode']
    cfg = _CT_MODES[mode]; cs = ep['c']; n = len(cs); rng = random.Random(KC * 7 + 3); idn = len(ep['id'])
    rr = random.Random(KC * 13 + sum(map(ord, ep['id'])))
    hstyle = os.environ.get('HOOK') or ['teaser', 'count', 'poll'][(KC + idn) % 3]
    gb = (KC + idn) % 3 == 0 and n >= 3                      # Golden Buzzer cho thí sinh số 2
    # ---- âm thanh và mốc thời gian
    tr = Track(); tr.put(sfx_whoosh(), 0.0); tr.put(sfx_clap(1.6, KC) * 0.5, 0.2)
    e = tr.put(say(ep['hook'], CAT_VOICES, 'hk', CAT_RATE, CAT_PITCH), 0.25, 'cat'); t_h = e + 0.15
    tr.put(sfx_riser(0.5), t_h - 0.1); tr.put(sfx_bonk(), t_h + 0.4)
    cd_t = [0.5 + k * max(0.4, (t_h - 1.4) / 3) for k in range(3)]
    if hstyle == 'count':
        for x_ in cd_t: tr.put(sfx_ting(), x_)
    if hstyle == 'teaser': tr.put(sfx_siren(1.2), max(0.3, t_h - 1.6) * 0.6)
    segs = []; t = t_h + 0.95
    for i, cn in enumerate(cs):
        tw = i == n - 1; s = dict(i=i, tw=tw, t0=t, cn=cn, gold=bool(gb and i == 1))
        if tw: tr.put(sfx_scratch(), t - 0.05)
        tr.put(sfx_whoosh(), t)
        e = tr.put(say(cn['line'], CAT_VOICES, f'c{i}', CAT_RATE, CAT_PITCH), t + 0.3, 'cat'); s['t_line'] = e
        if cn.get('popup'): s['t_pop'] = t + 0.3 + 0.55 * (e - t - 0.3); tr.put(sfx_ring(1.4), s['t_pop'])
        ts = e + 0.3; s['t_sc'] = ts; s['scores'] = [10, 10, 10] if (tw or s['gold']) else [rng.choice([8, 9, 9, 10]) for _ in range(3)]
        for k in range(3): tr.put(sfx_ting(), ts + k * 0.2)
        if s['gold']: tr.put(sfx_win(), ts)
        if not tw:
            tr.put(sfx_clap(1.8, i + KC) * 0.8, ts)
            eb = tr.put(say(cn['bot'] or 'Wow!', BOT_VOICES, f'b{i}', '+0%', '-6Hz', robot=True), ts + 0.9, 'bot'); t = eb + 0.45; s['cheer'] = (ts, t)
        else: t = ts + 0.9
        s['t_end'] = t; segs.append(s)
    t_run = t; tr.put(sfx_siren(1.7), t_run)
    e = tr.put(say(ep['final'], CAT_VOICES, 'fin', CAT_RATE, CAT_PITCH), t_run + 0.2, 'cat')
    eb = tr.put(say(ep['bot_end'], BOT_VOICES, 'bfin', '+0%', '-6Hz', robot=True), e + 0.15, 'bot')
    t_win = max(eb, t_run + 2.2); tr.put(sfx_win(), t_win - 0.8); total = t_win + 1.8
    bg = music.calm_bgm(total, tr.speak, seed=KC + 5).copy(); i0, i1 = int((segs[-1]['t0'] - 0.05) * SR), int(t_run * SR); bg[i0:i1] = 0  # nhạc tắt cái rụp ở cú twist
    tr.put(bg, 0.0)
    audio, env = tr.mix(total)
    # ---- hình
    st = Stage(th, ep['title'], '🏆', total, env, tr.speak, char_y=1690, char_size=230)
    prop = _ct_prop(mode); card0 = _ct_card(mode); ink = cfg['ink']
    title_img = _wrap_img('THE ' + ep['title'] + ' CONTEST', 92, ink, 820, 4, 900)
    banners = [pill(f"CONTESTANT {s['i'] + 1}: {s['cn']['label']}", 46, '#E8590C' if s['tw'] else th[6], '#FFFFFF') for s in segs]
    texts = [_wrap_img(s['cn']['show'], 60, ink, 840, 3, 800) for s in segs]
    win_pill = pill(ep['winner'], 58, '#E8590C', '#FFFFFF', '🥇')
    pops = [(pill(s['cn']['popup'], 62, '#262626', '#FFFFFF', s['cn'].get('popup_emoji', '📞')), pill('CALLING...', 34, '#2F9E44', '#FFFFFF')) if s['cn'].get('popup') else None for s in segs]
    rej = pill('DECLINE', 52, '#E03131', '#FFFFFF', '❌'); gb_p = pill('GOLDEN BUZZER!', 62, '#F2B705', '#3B2A00', '🌟')
    wait_p = pill(f'WAIT FOR CONTESTANT {n}...', 44, '#E03131', '#FFFFFF', '😱'); who_p = pill('WHO WINS?', 56, '#E8590C', '#FFFFFF', '❓')
    num_imgs = [_wrap_img(str(3 - k), 420, '#E8590C', 500, 1, 900) for k in range(3)]
    poll_p = [pill(str(k + 1), 70, _JCOL[k], '#FFFFFF') for k in range(3)]
    siren = [Image.new('RGBA', (70, H), c) for c in ((224, 49, 49, 120), (28, 126, 214, 120))]
    gold_flash = Image.new('RGBA', (W, H), (255, 215, 0, 255))
    _jr = random.Random(KC * 31 + sum(map(ord, ep['id']))); _pool = list(cfg['judges']); _jr.shuffle(_pool); jud = _pool[:3]
    _ci = _jr.sample(range(len(_JCOL)), 3); paddles = [{k: _paddle(k, _JCOL[c]) for k in range(5, 11)} for c in _ci]
    jbg = []
    for c in _ci:
        b = Image.new('RGBA', (190, 190), (0, 0, 0, 0)); ImageDraw.Draw(b).ellipse((6, 6, 184, 184), fill=_JBG[c], outline=_JCOL[c], width=8); jbg.append(b)
    jt = rr.sample(['clapper', 'crier', 'stander'], 3); fainter = rr.randrange(3)
    front = [(rr.choice(_CT_POOL[mode]), rr.choice(_CT_TRAITS)) for _ in range(7)]; back = [rr.choice(_CT_POOL[mode]) for _ in range(6)]
    ent = [_CT_ENTR[(KC + i + idn) % 5] for i in range(n)]
    JX = [260, 540, 820]; live_p = pill('LIVE', 30, '#E03131', '#FFFFFF', '🔴'); cardy = 700; run_dir = [-1, 1, 1]
    ticker = None; tk_w = 1
    if mode == 'live':
        _f = M.font(M.TAGFONT, 44, 800); _u = 'LIVE FROM THE BIG CONTEST   \u2022   WHO WILL WIN?   \u2022   '; tk_w = int(_f.getlength(_u)) + 1
        ticker = Image.new('RGBA', (tk_w * 3 + W, 60), (0, 0, 0, 0)); _d = ImageDraw.Draw(ticker)
        for _k in range(4 + W // tk_w): _d.text((_k * tk_w, 4), _u, font=_f, fill='#FFFFFF')

    def judges(im, t, s, ru, intro):
        for k in range(3):
            jx = JX[k]; jy = 1115; face = jud[k][0]; rot = 0; extra = None; sc_t = 0 if intro else s['t_sc'] + k * 0.2
            if ru >= 0:
                if k == fainter: q = min(1.0, ru * 3); face = '😵'; rot = 85 * q; jy += 40 * q; extra = 'stars'
                else: face = '😱'; jx += run_dir[k] * (ru * 260 + ru ** 2 * 1500) * (1.0 if k != 1 else 0.7); jy -= abs(math.sin(ru * 18 + k)) * 60
            elif intro: face = '🤨' if k == 1 else '😐'
            elif t >= sc_t:
                sc = s['scores'][k]; uu = t - sc_t
                if s['tw']: face = '😳'
                else:
                    face = '🤩' if sc >= 10 else '😍' if sc == 9 else '😎'
                    if jt[k] == 'stander' and sc >= 9 and uu < 1.6: jy -= 40 * abs(math.sin(uu * 9))
                    if jt[k] == 'crier' and sc >= 9: face = '😂'; extra = 'tears'
                    if jt[k] == 'clapper': extra = 'clap'
            if -150 < jx < W + 150:
                paste_c(im, jbg[k], jx, jy + 4); M.paste_emoji(im, face, jx, jy, 120, rot=rot)
                if jud[k][1]: M.paste_emoji(im, jud[k][1], jx + 6, jy - 82, 72, rot=-8 if k != 1 else 6)
                if extra == 'tears': M.paste_emoji(im, '💦', jx + 66, jy + 14, 54, rot=20)
                elif extra == 'clap': M.paste_emoji(im, '👏', jx, jy + 92 - 14 * abs(math.sin(t * 12 + k)), 64, rot=8 * math.sin(t * 20))
                elif extra == 'stars': M.paste_emoji(im, '💫', jx + 40 * math.cos(t * 9), jy - 100, 70, rot=t * 200)
                if not intro and ru < 0 and t >= sc_t: paste_c(im, paddles[k][s['scores'][k]], jx, 1275, ease_back((t - sc_t) / 0.25))
                elif not intro and ru >= 0 and k != fainter and -150 < jx < W + 150: paste_c(im, paddles[k][s['scores'][k]], jx, 1275)

    def crowd_draw(im, t, s, cheer, ru, intro):
        frozen = (not intro) and s['tw'] and (t - s['t0']) > 0.3 and ru < 0; party = ru >= 1.4; panic = 0 <= ru < 1.4; act0 = cheer or party or (intro and t < 1.8)
        for q, ch in enumerate(back):
            x = 100 + q * 168; y = 1362 - (22 * abs(math.sin(t * 8 + q * 1.3)) if act0 else 3 * math.sin(t * 2 + q))
            M.paste_emoji(im, '😱' if panic else '🥳' if party else '😶' if frozen else ch, x, y, 84)
        for q, (ch, tt) in enumerate(front):
            x = 140 + q * 133; y = 1445 - (((36 + (24 if tt == 'jump' else 0)) * abs(math.sin(t * 9 + q))) if act0 else (0 if frozen else 6 * math.sin(t * 2 + q)))
            face = ch; rot = 0; dx = 0
            if panic:
                face = '😵' if tt == 'faint' else '😱'; dx = 6 * math.sin(t * 40 + q)
                if tt == 'faint': rot = 80 * min(1, ru * 3); y += 25 * min(1, ru * 3)
            elif party: face = '🥳'
            elif frozen: face = '😶'
            elif act0 and tt == 'happycry': face = '😂'
            M.paste_emoji(im, face, x + dx, y, 112, rot=rot)
            if act0 and not frozen and not panic:
                if tt == 'wave': M.paste_emoji(im, '👋', x + 52, y - 78, 56, rot=28 * math.sin(t * 14 + q))
                elif tt == 'cheer100': M.paste_emoji(im, '💯', x, y - 95 - 14 * abs(math.sin(t * 7 + q)), 60)
                elif tt == 'happycry': M.paste_emoji(im, '💦', x + 54, y + 10, 44, rot=20)
                elif q % 2 == 0: M.paste_emoji(im, '👏', x, y - 85 - 30 * abs(math.sin(t * 7 + q)), 56, alpha=0.9)
            if tt == 'phone' and ru < 0 and not frozen: M.paste_emoji(im, '📱', x + 6, y - 92, 54, rot=-10)

    def draw(t):
        im = st.base(t); im.alpha_composite(prop)
        shake = None
        if t_run <= t < t_run + 0.6: u_ = t - t_run; shake = (16 * math.exp(-u_ * 4) * math.sin(u_ * 70), 12 * math.exp(-u_ * 4) * math.cos(u_ * 60))
        if t < segs[0]['t0']:  # ----- mở đầu: tên hội thi, kiểu hook đổi theo tập
            paste_c(im, card0, W / 2, cardy, 0.9 + 0.1 * ease_back(t / 0.4))
            show_title = hstyle != 'count' or t >= t_h - 0.9
            if show_title: paste_c(im, title_img, W / 2, cardy - 20, 0.85 + 0.15 * ease_back((t - (0.2 if hstyle != 'count' else t_h - 0.9)) / 0.4) + 0.02 * math.sin(t * 9))
            M.paste_emoji(im, '🏆', W / 2, cardy - 300, int(130 + 14 * math.sin(t * 6)))
            if hstyle == 'count' and not show_title:
                for k in range(3):
                    if cd_t[k] <= t < (cd_t[k + 1] if k < 2 else t_h - 0.9): paste_c(im, num_imgs[k], W / 2, cardy - 20, 0.6 + 0.4 * ease_back((t - cd_t[k]) / 0.25))
            if hstyle == 'poll' and t > 0.9:
                paste_c(im, who_p, W / 2, 345, ease_back((t - 0.9) / 0.3))
                for k in range(3): paste_c(im, poll_p[k], W / 2 + (k - 1) * 260, cardy + 245 + 12 * math.sin(t * 6 + k), ease_back((t - 1.1 - 0.15 * k) / 0.3))
            if mode == 'live':
                paste_c(im, live_p, 230, 360 + 14 * math.sin(t * 5))
                bar = Image.new('RGBA', (W, 64), (224, 49, 49, 235)); im.alpha_composite(bar, (0, 990)); im.alpha_composite(ticker.crop((int(t * 260) % tk_w, 0, int(t * 260) % tk_w + W, ticker.height)), (0, 993))
            elif mode == 'class': M.paste_emoji(im, '🔔', W - 170, 330, 120, rot=26 * math.sin(t * 26) * math.exp(-t * 1.4))
            elif mode == 'family':
                d_ = ImageDraw.Draw(im)
                for xx in range(0, W + 90, 90): d_.polygon([(xx, 262), (xx + 80, 262), (xx + 40, 340 + 8 * math.sin(t * 3 + xx))], fill=_JCOL[(xx // 90) % len(_JCOL)])
            if mode == 'stage': _curtain(im, min(1.0, max(0.0, (t - 0.5) / 1.0)))
            judges(im, t, None, -1, True); crowd_draw(im, t, None, False, -1, True)
            if hstyle == 'teaser' and t > 0.4:
                paste_c(im, wait_p, W / 2, 345, ease_back((t - 0.4) / 0.3)); fl = int(t * 4) % 2
                im.alpha_composite(siren[fl], (0, 0)); im.alpha_composite(siren[1 - fl], (W - 70, 0))
                if t > t_h * 0.5:
                    xr = -120 + (t - t_h * 0.5) / (t_h * 0.5 + 0.6) * (W + 240); M.paste_emoji(im, '💨', xr - 90, 1125, 80); M.paste_emoji(im, '😱', xr, 1115, 100)
            st.char(im, 'cat', '😺', t, x=W / 2, y=1500, size=400, boost=1.3)
        else:
            s = [x for x in segs if t >= x['t0']][-1]; u = t - s['t0']; fin = t >= t_run + 0.6
            paste_c(im, card0, W / 2, cardy, 1.0 + (0.04 * min(1.0, u / 2.5) if s['tw'] else 0.0))
            if mode == 'live': paste_c(im, live_p, 230, 352)
            if fin:  # kết: huy chương vàng
                uu = t - (t_run + 0.6); paste_c(im, win_pill, W / 2, 345, ease_back(uu / 0.3))
                M.paste_emoji(im, '🥇', W / 2, cardy - 40, int(300 * max(0.05, ease_back(uu / 0.4))), rot=8 * math.sin(t * 5)); M.paste_emoji(im, '🎉', W / 2 - 300, cardy + 120, 120, rot=-12); M.paste_emoji(im, '🎉', W / 2 + 300, cardy + 120, 120, rot=12)
            else:
                paste_c(im, banners[s['i']], W / 2, 345, ease_back(u / 0.3))
                ems = s['cn']['scene'].split(); k = len(ems); es = ent[s['i']]
                for j, ch in enumerate(ems):
                    ph = min(1.0, max(0.0, (u - 0.1 - 0.12 * j) / 0.45)); e_ = 1 - (1 - ph) ** 3; sz = 300 if k == 1 else 235 if k == 2 else 200
                    dx = dy = 0; rot = 7 * math.sin(t * 5 + j); sc_ = 1.0
                    if es == 'left': dx = -900 * (1 - e_)
                    elif es == 'right': dx = 900 * (1 - e_)
                    elif es == 'drop': dy = -800 * (1 - ease_back(ph)) if ph > 0 else -800
                    elif es == 'spin': rot += 540 * (1 - e_); sc_ = e_
                    else: sc_ = ease_back(ph)
                    M.paste_emoji(im, ch, W / 2 + (j - (k - 1) / 2) * (310 if k == 2 else 270) + dx, cardy - 80 + 8 * math.sin(t * 3 + j) + dy, int(sz * max(0.05, sc_)), rot=rot, alpha=min(1.0, max(0.0, ph * 4)))
                paste_c(im, texts[s['i']], W / 2, cardy + 215, ease_back((u - 0.7) / 0.3))
                pp = pops[s['i']]
                if pp and s['t_pop'] <= t < s['t_sc']:
                    uu = t - s['t_pop']; py = 520 + 12 * math.sin(t * 38) * (1 if t < s['t_sc'] - 0.1 else 0); paste_c(im, pp[1], W / 2, py - 85, ease_back(uu / 0.2)); paste_c(im, pp[0], W / 2, py, ease_back(uu / 0.25))
                elif pp and s['t_sc'] <= t: paste_c(im, rej, W / 2, 520, ease_back((t - s['t_sc']) / 0.2))
                if s['gold'] and s['t_sc'] <= t < s['t_sc'] + 1.8:
                    uu = t - s['t_sc']
                    if uu < 0.5: g_ = gold_flash.copy(); g_.putalpha(int(130 * (1 - uu / 0.5))); im.alpha_composite(g_)
                    paste_c(im, gb_p, W / 2, 452, ease_back(uu / 0.25)); confetti(im, uu, seed=KC + 11)
            ru = t - t_run if t >= t_run else -1
            judges(im, t, s, ru, False)
            cheer = 'cheer' in s and s['cheer'][0] <= t < s['cheer'][1]
            crowd_draw(im, t, s, cheer, ru, False)
            cat = '🙀' if t >= t_run else '😸' if cheer else '😺'
            st.char(im, 'cat', cat, t, boost=1.2); st.char(im, 'bot', '🤖', t, over='😱' if t >= t_run else '👏' if cheer else '🤨')
            if fin: confetti(im, t - (t_run + 0.6), seed=KC + 3)
        if shake: im = im.transform(im.size, Image.AFFINE, (1, 0, shake[0], 0, 1, shake[1]), resample=Image.BILINEAR)
        return im

    encode(draw, total, audio, out, shots=(t_h * 0.35, t_h * 0.8, segs[0]['t0'] + 0.4, segs[0]['t0'] + 1.6, segs[0]['t_sc'] + 1.0, segs[1]['t_sc'] + 0.4, segs[-1]['t0'] + 1.2, segs[-1].get('t_pop', segs[-1]['t0'] + 1) + 0.6, segs[-1]['t_sc'] + 0.3, t_run + 0.5, t_run + 1.8, t_win))
    rows = '\n'.join(f"{['1️⃣', '2️⃣', '3️⃣'][i]} {c['label'].title()}: {c['show']}" for i, c in enumerate(cs[:-1]))
    cap = (f"🏆 THE {ep['title']} CONTEST! Who will win?\n\n{rows}\n3️⃣ ...and the last contestant makes the judges run away! 😂\n\n"
           "👇 " + ep.get('cta', "Which contestant would YOU pick? Tell us in the comments!") + "\n\n#BrainSnack " + ep.get('tags', '#Contest #Funny #Relatable'))
    return cap, f"contest-{ep['id']}-{mode}"



# ------------------------------------------------------------------ Say It On The Beat: 4 look-alike-sounding words, read aloud on the beat, faster each round (synthesised music)
BEAT = [('ship', 'ship 🚢 sheep 🐑 shop 🛍️ shoe 👟'), ('bear', 'bear 🐻 pear 🍐 chair 🪑 hair 💇'), ('cat', 'cat 🐱 hat 🎩 bat 🦇 rat 🐀'), ('tree', 'bee 🐝 tea 🍵 key 🔑 tree 🌳'),
        ('moon', 'moon 🌙 spoon 🥄 balloon 🎈 broom 🧹'), ('fish', 'fish 🐟 dish 🍽️ wish 🌠 brush 🖌️'), ('cake', 'cake 🍰 snake 🐍 lake 🏞️ steak 🥩'), ('star', 'star ⭐ car 🚗 jar 🫙 guitar 🎸'),
        ('boat', 'boat ⛵ goat 🐐 coat 🧥 note 🎵'), ('socks', 'socks 🧦 fox 🦊 box 📦 rocks 🪨'), ('whale', 'whale 🐋 nail 💅 snail 🐌 mail ✉️'), ('ring', 'ring 💍 king 👑 wing 🪽 string 🧵'),
        ('light', 'light 💡 kite 🪁 night 🌙 flight ✈️'), ('bug', 'bug 🐞 mug ☕ jug 🫗 hug 🤗'), ('sun', 'sun ☀️ bun 🥯 run 🏃 fun 🎉'), ('two', 'two 2️⃣ shoe 👟 glue 🧴 zoo 🦓'),
        ('mouse', 'mouse 🐭 house 🏠 spouse 💑 blouse 👚'), ('ghost', 'ghost 👻 toast 🍞 coast 🏖️ post 📮'), ('dog', 'dog 🐶 frog 🐸 log 🪵 fog 🌫️'), ('bread', 'bread 🍞 bed 🛏️ red 🔴 head 🗣️')]
_BEAT_BPM = (104, 122, 142, 164)


def _beat_rounds(rng):
    out = [[0, 0, 1, 1, 2, 2, 3, 3], [0, 1, 2, 3, 0, 1, 2, 3]]
    for _ in range(2):  # last two rounds are shuffled, never the same picture twice in a row
        while True:
            o = [0, 0, 1, 1, 2, 2, 3, 3]; rng.shuffle(o)
            if all(a != b for a, b in zip(o, o[1:])) and o not in out: out.append(o); break
    return out


_BEAT_Q = [
    ('How is your mouth doing now? 😛', 'Tied in knots or still smooth? Tell us!', 'Phew... how is your mouth feeling now? Still working?'),
    ('Did your tongue survive round 4? 👅', 'Rate your tongue from 1 to 10!', 'Did your tongue survive round four? Rate it from one to ten!'),
    ('Which round tied YOUR tongue in a knot? 🪢', 'Round 1, 2, 3 or 4? Tell us!', 'Which round tied your tongue in a knot? Tell us in the comments!'),
    ('Which word tripped you up the most? 🤪', 'Type it below if you dare!', 'Which word tripped you up the most? Type it below, if you dare!'),
    ('Is your mouth sore yet? 😂', 'Tag a friend who cannot say it fast!', 'Is your mouth sore yet? Tag a friend who cannot say it fast!'),
    ('Did you sound like a robot by round 4? 🤖', 'Or like a very confused cat? 🐱', 'Did you sound like a robot by round four? Or a very confused cat?'),
]


def make_beat(th, out, D):
    rid = str(os.environ.get('RID') or D.get('rid') or '').strip()
    st_ = next((x for x in BEAT if x[0] == rid), None) or BEAT[spread_idx('beat', [(x[1],) for x in BEAT], KC, gap=6)]
    tk = st_[1].split(); ws, em = tk[0::2], tk[1::2]; bq = _BEAT_Q[(KC * 5 + sum(map(ord, st_[0]))) % len(_BEAT_Q)]; rounds = _beat_rounds(random.Random(KC * 53 + sum(map(ord, st_[0]))))
    tr = Track(); vw = [say(w_ + '!', CAT_VOICES, f'w{i}', '+0%', '+10Hz') for i, w_ in enumerate(ws)]
    intro = ['Say it on the beat! Twist your tongue and you lose!', 'Your turn!', 'The words are gone! Faster!', 'Super speed!']
    t = 0.0; R = []
    for i, order in enumerate(rounds):
        b = 60.0 / _BEAT_BPM[i]; x = say(intro[i], CAT_VOICES, f'in{i}', '+8%', '+10Hz')
        lead = max(4, int(math.ceil((len(x) / SR + 0.1) / b))) if i == 0 else 4  # warm-up beats
        r = dict(t0=t, b=b, go=t + lead * b, order=order); r['t1'] = r['go'] + 8 * b
        tr.put(x if i == 0 else x[:int(SR * lead * b)], t + 0.02, 'cat'); tr.put(music.beat_loop(lead, 8, b, i), t)
        if i == 0:
            for k, o in enumerate(order):
                v = vw[o][:int(SR * b * 1.05)].copy(); m = min(len(v), 600); v[-m:] *= np.linspace(1, 0, m); tr.put(v, r['go'] + k * b, 'cat')
        R.append(r); t = r['t1']
    t_e = t; tr.put(sfx_scratch(), t_e)
    e = tr.put(say(f'{ws[0]}, {ws[0]}, {ws[0]}... Oh no, my tongue!', BOT_VOICES, 'rb', '+10%', '-6Hz', robot=True), t_e + 0.15, 'bot')
    e = tr.put(say(bq[2], CAT_VOICES, 'ask', '+8%', '+10Hz'), e + 0.05, 'cat'); total = e + 0.5
    audio, env = tr.mix(total)
    st = Stage(th, 'SAY IT ON THE BEAT', '🥁', total, env, tr.speak, char_y=1440, char_size=290)
    CW, CHH, X0, Y0 = 240, 330, 60, 480; f = M.font(M.TAGFONT, 50, 800)
    def cell(i, on, word):
        im = Image.new('RGBA', (CW, CHH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((8, 8, CW - 8, CHH - 8), 36, fill='#FFE066' if on else '#FFFFFF', outline='#E8590C' if on else th[6], width=12 if on else 5)
        M.paste_emoji(im, em[i], CW / 2, 128 if word else CHH / 2, 168 if word else 186)
        if word:
            fs = f if len(ws[i]) <= 7 else M.font(M.TAGFONT, 40, 800)
            d.text((CW / 2, 268), ws[i], font=fs, fill='#1B1B2F', anchor='mm')
        return im
    cells = {(i, on, w_): cell(i, on, w_) for i in range(4) for on in (0, 1) for w_ in (0, 1)}
    tags = [pill(x, 46, c, '#FFFFFF') for x, c in (('ROUND 1 · LISTEN TO MIMI', '#2F9E44'), ('ROUND 2 · YOUR TURN', '#1C7ED6'), ('ROUND 3 · NO WORDS', '#E8590C'), ('ROUND 4 · SUPER SPEED', '#E03131'))]
    endc = card(re.sub(r'[^\x00-\x7f]+', '', bq[0]).strip(), re.sub(r'[^\x00-\x7f]+', '', bq[1]).strip(), th[0], th[1], th[4], th[5], th[6], maxh=460)

    def draw(t):
        im = st.base(t)
        if t < t_e:
            ri = max(i for i, r in enumerate(R) if t >= r['t0']); r = R[ri]; u = t - r['t0']; b = r['b']; wd = 1 if ri < 2 else 0
            k = int((t - r['go']) / b) if t >= r['go'] else -1; ph = ((t - r['t0']) % b) / b
            paste_c(im, tags[ri], W / 2, 395, 1 + 0.06 * (1 - ph))
            for q in range(8):
                p = 1.0 if ri == 0 else ease_back((u - q * b * 0.3) / 0.18)  # pictures pop in during the warm-up
                if q == k: p = 1.13 - 0.10 * ph
                if q != k and p > 0.02: paste_c(im, cells[(r['order'][q], 0, wd)], X0 + (q % 4) * CW + CW / 2, Y0 + (q // 4) * (CHH + 10) + CHH / 2, p)
            if 0 <= k < 8: paste_c(im, cells[(r['order'][k], 1, wd)], X0 + (k % 4) * CW + CW / 2, Y0 + (k // 4) * (CHH + 10) + CHH / 2, 1.13 - 0.10 * ph)
            y = 1440 - 34 * abs(math.sin(math.pi * u / b))  # both hosts bounce on the beat
            st.char(im, 'cat', '😸' if ri < 2 else '🙀', t, y=y); st.char(im, 'bot', '🤖', t, y=1440 - 34 * abs(math.cos(math.pi * u / b)), over='💦' if ri > 1 else '🎵')
        else:
            u = t - t_e; paste_c(im, endc, W / 2, 780, 0.6 + 0.4 * ease_back(u / 0.3))
            st.char(im, 'cat', '😹', t); st.char(im, 'bot', '🤖', t, over='😵')
        return im

    encode(draw, total, audio, out, shots=(0.1, R[0]['go'] + R[0]['b'] * 2.3, R[1]['go'] + 1, R[2]['go'] + 0.9, R[3]['go'] + 0.7, t_e + 0.8))
    return (f"🥁 Say it on the beat: {', '.join(a + ' ' + b for a, b in zip(ws, em))}\nFour rounds, faster each time, and from round 3 the words disappear. Twist your tongue and you lose! 😂\n\n"
            "👇 " + bq[0] + "\n\n#BrainSnack #SayTheWord #TongueTwister"), 'beat-' + st_[0]


def build(kind, c, D):
    """Build one video. Returns (video path, caption, content id)."""
    global C, THINK, KC
    C = int(c); D = D or {}
    try: KC = int(D.get('kcount'))
    except Exception: KC = C
    try: THINK = float(min(12, max(4, float(D.get('think') or THINK))))
    except Exception: pass
    os.makedirs(WORK, exist_ok=True); M.ensure_fonts()
    music.STYLE = KC * 13 + sum(map(ord, kind)) * 7
    global _KIND_NOW
    _KIND_NOW = kind; _ACTS.clear(); _BUBS.clear(); _FLASH.clear()
    th = list(BS_THEMES[(C * 5 + sum(map(ord, kind))) % len(BS_THEMES)])
    _f = festive()
    global _NV
    _NV = int(os.environ.get('NOEL_V', (C * 5 + sum(map(ord, kind))) % 6)) if _f == 'noel' else 0
    if _f and C % 4 != 3: th = list(FEST_THEMES[_f][(C + sum(map(ord, kind))) % len(FEST_THEMES[_f])])  # 3 of 4 videos wear the festival colours
    out = f'{WORK}/final.mp4'
    cap, cid = {'meo': make_meo, 'odd': make_odd, 'emoji': make_emoji, 'dungsai': make_dungsai, 'quyluat': make_quyluat, 'tienganh': make_tienganh, 'vuatv': make_vuatv,
           'matht': make_matht, 'link': make_link, 'trivia': make_trivia, 'cups': make_cups, 'contest': make_contest, 'beat': make_beat}[kind](th, out, D)
    if D.get('cta'):
        try:
            V = _append_cta(out, th); cid = str(cid) + '+cta'
            head, tags = cap.rsplit('\n\n#', 1); cap = f"{head}\n\n{V['cap']}\n▶️ Subscribe on YouTube: Brain Snack\n\n#{tags}"
        except Exception as e: print('CTA failed', e)
    return out, cap, cid


def main():
    out, cap, cid = build(KIND, C, {'cta': os.environ.get('CTA') == '1'})
    if os.path.exists(out): os.replace(out, f'{WORK}/{KIND}.mp4')
    open(f'{WORK}/{KIND}_caption.txt', 'w', encoding='utf8').write(cap)
    print(cid); print(cap)


if __name__ == '__main__':
    main()
