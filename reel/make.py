"""Sống vui mỗi ngày - dựng Reel song ngữ (1 slide: câu nói vui + tiếng cười + câu đố) rồi đăng Facebook.
Mỗi lần chạy = 1 Reel. Sau khi đăng Reel mới, bình luận ĐÁP ÁN của Reel trước.
Biến môi trường: PAYLOAD (json: page_id, force, preview), FB_PAGE_TOKEN_GIGGLE, FB_PAGE_ID (dự phòng), DRY_TTS=1 (thử cục bộ, không gọi TTS)."""
import os, sys, io, json, math, random, time, wave, struct, asyncio, subprocess, textwrap, urllib.request
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, 'assets', 'fonts')
STATE_PATH = os.path.join(ROOT, 'state.json')
W, H = 1080, 1920
GV = 'https://graph.facebook.com/v23.0'
WORK = os.environ.get('WORK_DIR', '/tmp/giggle')
os.makedirs(WORK, exist_ok=True)

P = json.loads(os.environ.get('PAYLOAD') or '{}') or {}
PREVIEW = str(P.get('preview', os.environ.get('IN_PREVIEW') or os.environ.get('PREVIEW', ''))).lower() in ('1', 'true', 'yes')
FORCE = str(P.get('force', os.environ.get('IN_FORCE', ''))).lower() in ('1', 'true', 'yes')
DRY_TTS = os.environ.get('DRY_TTS') == '1'
PAGE_ID = str(P.get('page_id') or os.environ.get('FB_PAGE_ID') or '').strip()
TOKEN = os.environ.get('FB_PAGE_TOKEN_GIGGLE', '').strip()

# ---------------------------------------------------------------- phông chữ (tải từ Google Fonts nếu thiếu)
GF = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
FONTS = {
    'Pacifico.ttf': 'pacifico/Pacifico-Regular.ttf', 'Lobster.ttf': 'lobster/Lobster-Regular.ttf',
    'Baloo2.ttf': 'baloo2/Baloo2%5Bwght%5D.ttf', 'PatrickHand.ttf': 'patrickhand/PatrickHand-Regular.ttf',
    'Mali-Bold.ttf': 'mali/Mali-Bold.ttf', 'Comfortaa.ttf': 'comfortaa/Comfortaa%5Bwght%5D.ttf',
    'BeVietnamPro-ExtraBold.ttf': 'bevietnampro/BeVietnamPro-ExtraBold.ttf',
    'DancingScript.ttf': 'dancingscript/DancingScript%5Bwght%5D.ttf', 'Lemonada.ttf': 'lemonada/Lemonada%5Bwght%5D.ttf',
    'Nunito.ttf': 'nunito/Nunito%5Bwght%5D.ttf', 'PlaypenSans.ttf': 'playpensans/PlaypenSans%5Bwght%5D.ttf',
    'Grandstander.ttf': 'grandstander/Grandstander%5Bwght%5D.ttf', 'Itim.ttf': 'itim/Itim-Regular.ttf',
    'Sriracha.ttf': 'sriracha/Sriracha-Regular.ttf', 'Pattaya.ttf': 'pattaya/Pattaya-Regular.ttf',
    'ChakraPetch-Bold.ttf': 'chakrapetch/ChakraPetch-Bold.ttf', 'Oswald.ttf': 'oswald/Oswald%5Bwght%5D.ttf',
}


def ensure_fonts():
    os.makedirs(FONT_DIR, exist_ok=True)
    for name, path in FONTS.items():
        dest = os.path.join(FONT_DIR, name)
        if os.path.exists(dest) and os.path.getsize(dest) > 10000:
            continue
        for _ in range(3):
            try:
                data = requests.get(GF + path, timeout=60).content
                if len(data) > 10000:
                    open(dest, 'wb').write(data); break
            except Exception as e:
                print('Tải phông lỗi', name, e); time.sleep(2)


_fc = {}


def font(name, size, weight=None):
    k = (name, size, weight)
    if k in _fc: return _fc[k]
    f = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    if weight:
        try: f.set_variation_by_axes([weight])
        except Exception: pass
    _fc[k] = f
    return f


# ---------------------------------------------------------------- 17 giao diện (mỗi tin một kiểu chữ + màu khác nhau)
# (tên phông, độ đậm, nền trên, nền dưới, màu khung, màu chữ, màu nhấn, bộ biểu tượng nền)
THEMES = [
    ('Pacifico.ttf', None, '#FFD54A', '#FF8A3D', '#FFF9E6', '#5B2A00', '#D6336C', '😂🌞🍋'),
    ('Baloo2.ttf', 700, '#7EE8C7', '#2BB6D9', '#F1FFFB', '#063B4A', '#0B7285', '🤣🐬🌊'),
    ('Lobster.ttf', None, '#FF9ECF', '#9B5DE5', '#FFF0FA', '#4A1259', '#C2185B', '😆🦄🎀'),
    ('Mali-Bold.ttf', None, '#C6F36B', '#2BAE66', '#F7FFE8', '#164B1E', '#E8590C', '😄🍀🐸'),
    ('Comfortaa.ttf', 700, '#4FACFE', '#00F2FE', '#F0FBFF', '#0B3C5D', '#E67700', '😁☁️🎈'),
    ('BeVietnamPro-ExtraBold.ttf', None, '#FF6A88', '#FFB347', '#FFF5EE', '#4A1C1C', '#1971C2', '🤪🍉🌴'),
    ('DancingScript.ttf', 700, '#CBB2FF', '#7AA2FF', '#F7F3FF', '#2B1B5A', '#D6336C', '😹🌈💜'),
    ('Lemonada.ttf', 700, '#FF9966', '#FF5E62', '#FFF7F0', '#4D1F10', '#0B7285', '😂🍊🔥'),
    ('Nunito.ttf', 800, '#89F7FE', '#66A6FF', '#FFFFFF', '#12355B', '#D9480F', '😆🐳⭐'),
    ('PlaypenSans.ttf', 700, '#FFF176', '#FFB74D', '#FFFDE7', '#3E2723', '#AD1457', '🤣🍌🐥'),
    ('Grandstander.ttf', 800, '#B388FF', '#FF80AB', '#FFF3FB', '#311B92', '#E8590C', '😝🍇🎉'),
    ('PatrickHand.ttf', None, '#1E1B4B', '#4338CA', '#FFFDF2', '#1E1B4B', '#F59F00', '😂🌙✨'),
    ('Itim.ttf', None, '#FFDEE9', '#B5FFFC', '#FFFFFF', '#3B2F63', '#E64980', '😊🍭🧁'),
    ('Sriracha.ttf', None, '#F857A6', '#FF5858', '#FFF5F7', '#4B0F23', '#1C7ED6', '🤭🍒💖'),
    ('Pattaya.ttf', None, '#11998E', '#38EF7D', '#F3FFF8', '#04362F', '#D6336C', '😄🌿🦜'),
    ('ChakraPetch-Bold.ttf', None, '#0F2027', '#2C5364', '#F5FBFF', '#0B2530', '#E8590C', '😆🚀🤖'),
    ('Oswald.ttf', 600, '#43E97B', '#38F9D7', '#F2FFF9', '#073B3A', '#C2255C', '😁🥑🏄'),
]
TAGFONT = 'BeVietnamPro-ExtraBold.ttf'
LAUGH_EMOJI = '😂🤣😆😹😄'
THINK_EMOJI = '🧩🤔💡🧠'
EXTRA_EMOJI = '🎉✨🌈🍀😜🎈🥳💥'


def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c): return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


# ---------------------------------------------------------------- biểu tượng cảm xúc (Noto Color Emoji)
EMOJI_FONT = None
for _p in ('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', '/usr/share/fonts/noto/NotoColorEmoji.ttf'):
    if os.path.exists(_p): EMOJI_FONT = _p
_ec = {}


def _variant(im, kind, seed):
    """Biến thể rất nhỏ của emoji, giữ nguyên phong cách gốc, xác định theo seed.
    rm: mất 1 chi tiết · clone: mọc thêm 1 chi tiết cùng kiểu · hue: 1 chi tiết đổi màu · mv: chi tiết lệch chỗ
    big/small: chi tiết to/nhỏ hơn · bite: khuyết một miếng ở viền · flip: lật ngược 1 chi tiết · tint: 1 mảng đậm/nhạt hơn · add: chấm"""
    a = np.asarray(im).astype(float); H, W = a.shape[:2]; al = a[..., 3]
    inner = np.asarray(Image.fromarray((al > 200).astype('uint8') * 255).filter(ImageFilter.MinFilter(25))) > 0
    R = {'rm': 8, 'add': 7, 'clone': 9, 'hue': 12, 'mv': 9, 'big': 8, 'small': 10, 'bite': 8, 'flip': 11, 'tint': 12}[kind]
    rgb = a[..., :3]

    def win(x, y, r): return rgb[y - r:y + r + 1, x - r:x + r + 1].reshape(-1, 3)

    def spots(inn=True, step=5, r=None):
        r = r or R; out = []
        for y in range(r + 2, H - r - 2, step):
            for x in range(r + 2, W - r - 2, step):
                if inn and not inner[y, x]: continue
                out.append((float(win(x, y, r).std(axis=0).mean()), x, y))
        return out

    def disc(x, y, r, f=2.0):
        yy, xx = np.mgrid[0:H, 0:W]; d = np.hypot(xx - x, yy - y)
        return np.clip((r - d) / f + 0.5, 0, 1)[..., None]

    def ringcol(x, y, r):
        ts = np.linspace(0, 6.28, 16)
        ring = np.array([rgb[min(H - 1, max(0, y + int(r * 1.9 * math.sin(t)))), min(W - 1, max(0, x + int(r * 1.9 * math.cos(t))))] for t in ts])
        return np.median(ring, axis=0)

    def done(o): return Image.fromarray(np.clip(o, 0, 255).astype('uint8'), 'RGBA')

    def pick(c, rev, k=8): c.sort(reverse=rev); return c[seed % min(k, len(c))][1:]

    if kind in ('rm', 'add'):
        c = spots()
        if not c: return im
        x, y = pick(c, kind == 'rm'); d = Image.fromarray(a.astype('uint8'), 'RGBA'); dr = ImageDraw.Draw(d)
        if kind == 'rm':
            col = tuple(int(v) for v in ringcol(x, y, R)) + (255,); dr.ellipse((x - R, y - R, x + R, y + R), fill=col)
        else:
            m = win(x, y, R).mean(axis=0); col = (40, 40, 40, 255) if m.mean() > 120 else (255, 255, 255, 255)
            dr.ellipse((x - R + 1, y - R + 1, x + R - 1, y + R - 1), fill=col)
        return d
    if kind == 'bite':
        e = (al > 200) & ~(np.asarray(Image.fromarray((al > 200).astype('uint8') * 255).filter(ImageFilter.MinFilter(9))) > 0)
        pts = [(x, y) for y in range(R, H - R, 4) for x in range(R, W - R, 4) if e[y, x]]
        if not pts: return im
        x, y = pts[(seed * 7919) % len(pts)]
        o = a.copy(); o[..., 3] = o[..., 3] * (1 - disc(x, y, R, 1.5)[..., 0]); return done(o)
    if kind in ('hue', 'tint'):
        c = [(sat, x, y) for sat, x, y in [(float(win(x, y, 3).max(axis=1).mean() - win(x, y, 3).min(axis=1).mean()), x, y) for _, x, y in spots(True, 4, 4)] if sat > 60 or kind == 'tint']
        if not c: return im
        x, y = pick(c, True, 14); seedc = rgb[y, x]
        near = (np.linalg.norm(rgb - seedc, axis=2) < 70)[..., None] * disc(x, y, R)
        if kind == 'hue':
            hsv = np.asarray(Image.fromarray(a.astype('uint8'), 'RGBA').convert('RGB').convert('HSV')).astype(float)
            hsv[..., 0] = (hsv[..., 0] + (75 if seed % 2 else 150)) % 256
            alt = np.asarray(Image.fromarray(hsv.astype('uint8'), 'HSV').convert('RGB')).astype(float)
        else:
            f = 0.62 if seed % 2 else 1.4; alt = np.clip(rgb * f + (0 if f < 1 else 20), 0, 255)
        o = a.copy(); o[..., :3] = rgb * (1 - near) + alt * near; return done(o)
    c = spots(True, 4)
    if kind == 'flip':
        c = [(float(np.abs(win(x, y, R) - win(x, y, R).reshape(2 * R + 1, 2 * R + 1, 3)[:, ::-1].reshape(-1, 3)).mean()), x, y) for _, x, y in c]
    if not c: return im
    x, y = pick(c, True, 10)
    patch = a[y - R:y + R + 1, x - R:x + R + 1].copy()
    o = a.copy(); bgc = ringcol(x, y, R)

    def put(p, cx, cy, r):
        h, w = p.shape[:2]; x0, y0 = cx - w // 2, cy - h // 2
        if x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H: return
        yy, xx = np.mgrid[0:h, 0:w]; m = np.clip((r - np.hypot(xx - w / 2 + .5, yy - h / 2 + .5)) / 2 + 0.5, 0, 1)[..., None]
        reg = o[y0:y0 + h, x0:x0 + w]; reg[..., :3] = reg[..., :3] * (1 - m) + p[..., :3] * m

    if kind == 'flip':
        put(patch[:, ::-1], x, y, R)
    elif kind == 'clone':
        fl = [(s_, fx, fy) for s_, fx, fy in spots(True, 5) if math.hypot(fx - x, fy - y) > 28]
        if not fl: return im
        fl.sort(); fx, fy = fl[seed % min(6, len(fl))][1:]; put(patch, fx, fy, R)
    elif kind == 'mv':
        m = disc(x, y, R + 2); o[..., :3] = o[..., :3] * (1 - m) + bgc * m
        dx, dy = [(7, 0), (-7, 0), (0, 7), (0, -7)][seed % 4]; put(patch, x + dx, y + dy, R)
    elif kind == 'big':
        n = int((2 * R + 1) * 1.55)
        put(np.asarray(Image.fromarray(patch.astype('uint8'), 'RGBA').resize((n, n), Image.LANCZOS)).astype(float), x, y, R * 1.55)
    elif kind == 'small':
        m = disc(x, y, R + 2); o[..., :3] = o[..., :3] * (1 - m) + bgc * m
        n = int((2 * R + 1) * .55)
        put(np.asarray(Image.fromarray(patch.astype('uint8'), 'RGBA').resize((n, n), Image.LANCZOS)).astype(float), x, y, R * .55)
    return done(o)


def emoji_img(ch, size):
    if not EMOJI_FONT: return None
    key = (ch, size)
    if key in _ec: return _ec[key]
    try:
        f = ImageFont.truetype(EMOJI_FONT, 109)
        var = None
        if '|' in ch: ch, kind, seed = ch.split('|'); var = (kind, int(seed))
        im = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
        bb = im.getbbox()
        if not bb: return None
        if var: im = _variant(im, *var)
        im = im.crop(bb)
        s = size / max(im.size)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    except Exception as e:
        print('Emoji lỗi', ch, e); im = None
    _ec[key] = im
    return im


def paste_emoji(canvas, ch, cx, cy, size, rot=0, alpha=1.0):
    im = emoji_img(ch, size)
    if im is None: return
    if rot: im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
    if alpha < 1:
        a = im.getchannel('A').point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


# ---------------------------------------------------------------- vẽ chữ
def wrap(text, f, maxw):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if f.getlength(t) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def lh(f): a, d = f.getmetrics(); return int((a + d) * 1.08)


def fit_block(vi, en, fname, weight, w, h, gap=26):
    for s in range(70, 28, -2):
        fv, fe = font(fname, s, weight), font(fname, int(s * 0.72), weight)
        lv, le = wrap(vi, fv, w), wrap(en, fe, w)
        tot = len(lv) * lh(fv) + gap + len(le) * lh(fe)
        if tot <= h and max(fv.getlength(x) for x in lv) <= w: break
    return fv, fe, lv, le, tot, gap


def draw_lines(d, lines, f, cx, y, fill):
    for ln in lines:
        d.text((cx - f.getlength(ln) / 2, y), ln, font=f, fill=fill); y += lh(f)
    return y


def panel_layer(x, y, w, h, fill, accent, tag_text, tag_emoji, vi, en, th, rng):
    """Một khung nội dung (RGBA toàn màn hình) gồm bóng, khung, nhãn, chữ Việt + Anh."""
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x + 6, y + 14, x + w + 6, y + h + 14), 54, fill=(0, 0, 0, 90))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((x, y, x + w, y + h), 54, fill=hexrgb(fill) + (245,), outline=hexrgb(accent), width=7)
    # nhãn
    tf = font(TAGFONT, 34)
    tw = tf.getlength(tag_text) + 120
    tx = x + (w - tw) / 2
    d.rounded_rectangle((tx, y - 36, tx + tw, y + 36), 36, fill=hexrgb(accent))
    d.text((tx + 84, y - 22), tag_text, font=tf, fill=(255, 255, 255))
    paste_emoji(layer, tag_emoji, tx + 46, y, 56)
    # chữ
    fname, weight = th[0], th[1]
    ink, ink2 = hexrgb(th[5]), hexrgb(th[6])
    area_y, area_h = y + 70, h - 100
    fv, fe, lv, le, tot, gap = fit_block(vi, en, fname, weight, w - 110, area_h)
    cy = area_y + (area_h - tot) / 2
    d = ImageDraw.Draw(layer)
    cy = draw_lines(d, lv, fv, x + w / 2, cy, ink)
    cy += gap
    draw_lines(d, le, fe, x + w / 2, cy, ink2)
    return layer


def render_frame(th, quote, riddle, counter, active, count=None):
    """active: 'quote' | 'riddle' | 'cta' (một slide, chỉ đổi phần nổi bật)."""
    rng = random.Random(counter * 7919 + 13)
    top, bot = hexrgb(th[2]), hexrgb(th[3])
    ys = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - ys) + np.array(bot)[None, None, :] * ys)
    arr = np.repeat(arr, W, axis=1).astype(np.uint8)
    img = Image.fromarray(arr, 'RGB').convert('RGBA')
    dark = lum(top) < 110
    # hoạ tiết biểu tượng nền
    for i, ch in enumerate(th[7] * 12):
        pass
    emos = [c for c in th[7] if not c.isspace()]
    gx, gy = 220, 240
    for r in range(-1, H // gy + 2):
        for c in range(-1, W // gx + 2):
            e = emos[(r * 3 + c) % len(emos)]
            ox = (gx // 2 if r % 2 else 0)
            paste_emoji(img, e, c * gx + ox + 30, r * gy + 40, 78, rot=((r * 5 + c * 3) % 5 - 2) * 9, alpha=0.20)
    # biểu tượng lớn ngẫu nhiên (cười vui) - chỉ ở vùng trống phía dưới
    spots = [(110, 1835), (970, 1835), (540, 1855)]
    for (sx, sy) in (spots[:2] if count is not None else spots):
        paste_emoji(img, rng.choice(LAUGH_EMOJI + EXTRA_EMOJI), sx, sy, rng.randint(120, 170), rot=rng.randint(-25, 25))
    d = ImageDraw.Draw(img)
    tcol = (255, 255, 255) if dark else hexrgb(th[5])
    # tiêu đề (tự thu nhỏ cho vừa), hai biểu tượng cười hai bên
    title = 'Sống vui mỗi ngày'
    for sz in range(84, 40, -2):
        ft = font(th[0], sz, th[1])
        if ft.getlength(title) <= 700: break
    d.text((W / 2 - ft.getlength(title) / 2, 70), title, font=ft, fill=tcol)
    fs = font(TAGFONT, 32); sub = 'Live happy · Laugh every day'
    d.text((W / 2 - fs.getlength(sub) / 2, 70 + lh(ft) + 6), sub, font=fs, fill=tcol)
    paste_emoji(img, rng.choice(LAUGH_EMOJI), 105, 150, 110, rot=-12)
    paste_emoji(img, rng.choice(LAUGH_EMOJI), 975, 150, 110, rot=12)
    # hai khung
    qx, qw = 60, W - 120
    rlayer = panel_layer(qx, 330, qw, 560, th[4], th[6], 'ĐỐ VUI · RIDDLE', rng.choice(THINK_EMOJI),
                         riddle['vi_q'], riddle['en_q'], th, rng)
    qlayer = panel_layer(qx, 980, qw, 560, th[4], th[6], 'CÂU NÓI VUI · FUNNY QUOTE', rng.choice(LAUGH_EMOJI),
                         quote['vi'], quote['en'], th, rng)
    def dim(layer, a):
        if a >= 1: return layer
        l = layer.copy(); l.putalpha(layer.getchannel('A').point(lambda v: int(v * a))); return l
    img.alpha_composite(dim(qlayer, 1.0 if active in ('quote', 'cta') else 0.40))
    img.alpha_composite(dim(rlayer, 1.0 if active in ('riddle', 'cta') else 0.40))
    # băng chữ cuối
    by = 1590
    banner = Image.new('RGBA', (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(banner)
    bd.rounded_rectangle((90, by, W - 90, by + 150), 60, fill=hexrgb(th[6]) + (255,))
    f1, f2 = font(TAGFONT, 44), font(TAGFONT, 34)
    t1, t2 = '💬 Bình luận đáp án của bạn nhé!', 'Comment your answer · Đáp án có ở tin sau'
    t1 = t1.replace('💬 ', '')
    bd.text((W / 2 - f1.getlength(t1) / 2 + 30, by + 28), t1, font=f1, fill=(255, 255, 255))
    bd.text((W / 2 - f2.getlength(t2) / 2, by + 90), t2, font=f2, fill=(255, 255, 255))
    paste_emoji(banner, '💬', W / 2 - f1.getlength(t1) / 2 - 18, by + 52, 58)
    if count is None:
        img.alpha_composite(dim(banner, 1.0 if active == 'cta' else 0.55))
    else:  # đếm ngược 5 → 1 giây: giữ người xem đến hết
        cl = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cd = ImageDraw.Draw(cl)
        cx, cy, R = W // 2, 1665, 105
        cd.ellipse((cx - R - 14, cy - R - 14, cx + R + 14, cy + R + 14), fill=(255, 255, 255, 235))
        cd.ellipse((cx - R, cy - R, cx + R, cy + R), fill=hexrgb(th[6]) + (255,))
        fnum = font(th[0], 150, th[1]); ns = str(count)
        cd.text((cx - fnum.getlength(ns) / 2, cy - lh(fnum) / 2 - 6), ns, font=fnum, fill=(255, 255, 255))
        fq = font(TAGFONT, 36); tq = 'Đoán nhanh! · Quick, guess!'
        cd.text((cx - fq.getlength(tq) / 2, cy + R + 28), tq, font=fq, fill=tcol)
        img.alpha_composite(cl)
    return img.convert('RGB')


# ---------------------------------------------------------------- âm thanh
SR = 44100


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


# Tiếng cười THẬT của trẻ em (BigSoundBank, giấy phép CC0 - miễn phí, không cần ghi nguồn).
LAUGH_IDS = ['0980']  # Laughing Boy of 16 Months - tiếng cười nhẹ nhàng
def fetch_laughs(dest):
    """Tải mẫu tiếng cười thật (chạy được trên GitHub Actions). Lỗi mạng -> bỏ qua, dùng tiếng cười tổng hợp."""
    try:
        import requests
        os.makedirs(dest, exist_ok=True)
        for i in LAUGH_IDS:
            f = os.path.join(dest, f'bsb_{i}.mp3')
            if os.path.exists(f) and os.path.getsize(f) > 5000:
                continue
            try:
                r = requests.get(f'https://bigsoundbank.com/UPLOAD/mp3/{i}.mp3', timeout=25,
                                 headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://bigsoundbank.com/'})
                if r.status_code == 200 and len(r.content) > 5000 and r.content[:3] in (b'ID3', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'):
                    open(f, 'wb').write(r.content)
                else:
                    print('laugh', i, 'bỏ qua', r.status_code, len(r.content))
            except Exception as e:
                print('laugh', i, 'lỗi', e)
    except Exception as e:
        print('fetch_laughs lỗi', e)

def synth_laugh(seed):
    """Tiếng cười 'ha ha ha' tổng hợp (không dính bản quyền): nhiều đợt hơi, cao độ giảm dần, lọc nguyên âm /a/."""
    rng = np.random.default_rng(seed)
    f0_base = float(rng.choice([205, 235, 300, 330]))
    n = int(rng.integers(7, 11))
    total = np.zeros(int(SR * 3.4))
    t_cur = 0.05
    for i in range(n):
        dur = 0.15 + 0.03 * rng.random()
        L = int(SR * dur)
        t = np.arange(L) / SR
        f0 = f0_base * (1.28 - 0.05 * i) * (1 + 0.04 * rng.standard_normal())
        f0 = f0 * (1 + 0.10 * np.exp(-t * 14))  # nhấn đầu tiếng
        ph = 2 * np.pi * np.cumsum(f0) / SR
        src = sum(np.sin(k * ph) / k ** 0.9 for k in range(1, 28))
        src += 0.55 * rng.standard_normal(L) * 0.35  # hơi thở
        spec = np.fft.rfft(src)
        fr = np.fft.rfftfreq(L, 1 / SR)
        shape = lambda c, bw, g: g * np.exp(-0.5 * ((fr - c) / bw) ** 2)
        F1, F2 = 780 + 40 * rng.random(), 1250 + 90 * rng.random()
        H_ = shape(F1, 130, 1.0) + shape(F2, 200, 0.7) + shape(2650, 350, 0.35) + 0.03
        y = np.fft.irfft(spec * H_, L)
        env = np.minimum(1, t / 0.012) * np.exp(-t * 11) * (0.95 ** i)
        y = y * env
        y = y / (np.max(np.abs(y)) + 1e-9) * (0.9 - 0.04 * i)
        s = int(t_cur * SR)
        e = min(len(total), s + L)
        total[s:e] += y[:e - s]
        t_cur += 0.205 + 0.01 * i * 0.3 + 0.02 * rng.random()
        if t_cur * SR + L >= len(total): break
    end = int(min(len(total), (t_cur + 0.25) * SR))
    total = total[:end]
    # lớp thứ hai lệch nhẹ để thành "nhóm người cười"
    shift = int(0.035 * SR)
    mix = total.copy(); mix[shift:] += 0.55 * total[:-shift]
    mix = np.tanh(mix * 1.1)
    mix /= (np.max(np.abs(mix)) + 1e-9)
    fade = int(0.12 * SR); mix[-fade:] *= np.linspace(1, 0, fade)
    return mix * 0.85


def synth_ticks(sec):
    out = np.zeros(int(SR * sec))
    k = 0
    t = 0.12
    while t < sec - 0.1:
        f = 1900 if k % 2 == 0 else 1350
        L = int(SR * 0.045); tt = np.arange(L) / SR
        c = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 90) * 0.5
        s = int(t * SR); out[s:s + L] += c[:len(out) - s]
        t += 0.5; k += 1
    for sec_i in range(int(sec)):  # nhấn mạnh nhịp mỗi giây
        s0 = int(sec_i * SR); L = int(SR * 0.09); tt = np.arange(L) / SR
        b = np.sin(2 * np.pi * 880 * tt) * np.exp(-tt * 45) * 0.45
        out[s0:s0 + L] += b[:len(out) - s0]
    return out


def silence(sec): return np.zeros(int(SR * sec))


def read_wav(path):
    with wave.open(path, 'rb') as w:
        n = w.getnframes(); raw = w.readframes(n)
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0


def to_wav(src, dst):
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-ar', str(SR), '-ac', '1', dst])


VI_VOICES = ['vi-VN-HoaiMyNeural', 'vi-VN-NamMinhNeural']
EN_VOICES = ['en-US-AriaNeural', 'en-US-GuyNeural', 'en-US-JennyNeural', 'en-US-AndrewNeural', 'en-GB-SoniaNeural', 'en-AU-NatashaNeural']


def tts(text, voice, rate, out_wav, tag):
    text = ' '.join(text.replace('…', '...').split())
    if not text or text in ('Riddle time!',):
        write_wav(out_wav, np.zeros(int(SR * 0.1))); return
    if DRY_TTS:
        n = max(1.2, len(text) / 14.0)
        write_wav(out_wav, np.zeros(int(SR * n))); return
    import edge_tts
    mp3 = f'{WORK}/{tag}.mp3'
    last = None
    for k in range(4):
        try:
            asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(mp3))
            if os.path.getsize(mp3) > 1000:
                to_wav(mp3, out_wav); return
        except Exception as e:
            last = e; print('TTS lỗi', tag, k, e); time.sleep(2 + k * 2)
    raise RuntimeError(f'TTS thất bại ({tag}): {last}')


# ---------------------------------------------------------------- trạng thái + chọn nội dung
def load_state():
    try: return json.load(open(STATE_PATH, encoding='utf8'))
    except Exception: return {'counter': 0, 'last_time': 0, 'pending': [], 'history': []}


def save_state(st):
    json.dump(st, open(STATE_PATH, 'w', encoding='utf8'), ensure_ascii=False, indent=1)


def pick(lst, counter, salt):
    n = len(lst); cyc, i = divmod(counter, n)
    order = list(range(n)); random.Random(salt * 1000003 + cyc).shuffle(order)
    if cyc > 0 and n > 1:  # câu đầu vòng mới không được trùng câu cuối vòng trước
        prev = list(range(n)); random.Random(salt * 1000003 + cyc - 1).shuffle(prev)
        if order[0] == prev[-1]: order[0], order[1] = order[1], order[0]
    return lst[order[i]]


def main():
    ensure_fonts()
    data = {}
    st = load_state()
    c = int(os.environ.get('COUNTER') or st.get('counter', 0))
    now = time.time()
    if not PREVIEW and not FORCE and now - float(st.get('last_time', 0)) < 40 * 60:
        print('Vừa đăng cách đây dưới 40 phút, bỏ qua (dùng force để ép).'); return
    if not PREVIEW and not FORCE:  # one post per slot: GitHub cron and Apps Script both fire, whoever comes second skips
        try:
            import calendar, show as _s0

            def _slot(ts, tol):
                vn = ts + 7 * 3600; day = int(vn // 86400) - _s0._epoch_day(); nm = (vn % 86400) / 60; best = None
                for d in (day - 1, day, day + 1):
                    if d < 0: continue
                    for i, (h, m) in enumerate(_s0.DAY_TIMES[d % 7]):
                        df = abs((d - day) * 1440 + h * 60 + m - nm)
                        if best is None or df < best[0]: best = (df, (d, i))
                return best[1] if best and best[0] <= tol else None
            cur = _slot(now, 90)
            if cur is not None:
                for h in st.get('history', [])[-12:]:
                    if h.get('video') == 'yt-only' or not h.get('t'): continue
                    if _slot(calendar.timegm(time.strptime(h['t'], '%Y-%m-%d %H:%M')), 45) == cur:
                        print('Khung giờ này đã có bài (', h.get('kind'), h['t'], 'UTC), bỏ qua để không đăng đôi.'); return
        except Exception as e: print('Slot guard lỗi (bỏ qua):', e)
    kind = str(P.get('kind') or os.environ.get('IN_KIND') or '').strip().lower()
    if not kind and os.environ.get('EVENT_NAME') == 'schedule':  # GitHub cron: pick the series of the nearest slot (Vietnam time)
        import show as _sh
        _vn = now + 7 * 3600; _day = int(_vn // 86400) - _sh._epoch_day(); _nm = (_vn % 86400) / 60; _best = None
        for _d in (_day - 1, _day, _day + 1):
            if _d < 0: continue
            for _i, (_h, _m) in enumerate(_sh.DAY_TIMES[_d % 7]):
                _diff = abs((_d - _day) * 1440 + _h * 60 + _m - _nm)
                if _best is None or _diff < _best[0]: _best = (_diff, _sh.slot_kind(_d, _i))
        if not _best or _best[0] > 90: print('No slot near now, skipping.'); return
        kind = _best[1]; print('Scheduled slot ->', kind)
    if not PREVIEW and not FORCE:  # cấu hình từ bảng điều khiển (config.json)
        try:
            cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf8'))
        except Exception: cfg = {}
        hr = (time.gmtime(now + 7 * 3600)).tm_hour; q = cfg.get('quiet') or {}
        if cfg.get('paused'): print('Bảng điều khiển: đang TẠM DỪNG, bỏ qua.'); return
        if kind and kind in (cfg.get('disabled') or []): print('Bảng điều khiển: loạt', kind, 'đang tắt, bỏ qua.'); return
        if q.get('on') and ((q.get('from', 23) <= hr or hr < q.get('to', 5)) if q.get('from', 23) > q.get('to', 5) else (q.get('from', 23) <= hr < q.get('to', 5))):
            print('Bảng điều khiển: đang trong giờ im lặng, bỏ qua.'); return
    if kind in ('meo', 'odd', 'emoji', 'dungsai', 'quyluat', 'tienganh', 'vuatv', 'matht', 'link', 'trivia', 'cups', 'contest', 'beat'):  # BẢN MỚI: gameshow Mèo Vui + Robot Tây (reel/show.py)
        import show
        D = P.get('data') or {}
        if isinstance(D, str): D = json.loads(D or '{}')
        if kind == 'meo' and not PREVIEW:
            try: D['board'] = get_board(st)
            except Exception as e: print('Bảng vàng lỗi', e)
        if kind == 'tuan' and not D.get('recap'):  # tổng hợp lời giải: màn 4 emoji khác biệt + câu 2 Vua Tiếng Việt đã đăng trong 8 ngày qua
            rec = []
            for h in reversed(st.get('history', [])):
                try: ok = now - time.mktime(time.strptime(h['t'], '%Y-%m-%d %H:%M')) < 8 * 86400 + 7 * 3600
                except Exception: ok = False
                if ok and h.get('kind') in ('odd', 'vuatv', 'quyluat', 'dungsai') and h.get('id'): rec.append({'kind': h['kind'], 'id': h['id']})
            D['recap'] = rec
        if 'cta' not in D:  # kêu gọi theo dõi: chỉ vào Thứ 7 và Chủ nhật (lượng xem cao), mỗi loạt một lần mỗi tuần
            vn_wd = time.gmtime(now + 7 * 3600).tm_wday  # 5 = Thứ 7, 6 = Chủ nhật theo giờ Việt Nam
            D['cta'] = vn_wd >= 5 and not any(h.get('kind') == kind and '+cta' in str(h.get('id', '')) and now - time.mktime(time.strptime(h['t'], '%Y-%m-%d %H:%M')) < 5 * 86400 for h in st.get('history', []) if h.get('t'))
        D['kcount'] = int((st.get('kcount') or {}).get(kind, 0))  # số tin đã đăng của loạt này
        out, caption, cid = show.build(kind, c, D)
        open(f'{WORK}/caption.txt', 'w', encoding='utf8').write(caption)
        try:  # bản để đăng thủ công lên YouTube Shorts: tiêu đề (tối đa 100 ký tự) + mô tả
            first = next((l.strip() for l in caption.splitlines() if l.strip()), 'Brain Snack')
            ttl = (first[:88] + ' #Shorts').strip()
            open(f'{WORK}/youtube.txt', 'w', encoding='utf8').write('TIÊU ĐỀ:\n' + ttl + '\n\nMÔ TẢ:\n' + caption + '\n\nSubscribe for a new puzzle every day!' + '\n\n#Shorts\n')
        except Exception as e: print('youtube.txt lỗi', e)
        print('Tin số', c, 'loạt', kind, cid); print(caption)
        if PREVIEW:
            print('PREVIEW: không đăng, không đổi trạng thái.'); return
        if not (PAGE_ID and TOKEN):  # YouTube-only mode until Facebook keys exist
            print('No Facebook keys: YouTube-only mode, state still updated.')
            st['counter'] = c + 1; st['last_time'] = now
            kc = st.setdefault('kcount', {}); kc[kind] = int(kc.get(kind, 0)) + 1
            st['history'] = (st.get('history', []) + [{'kind': kind, 'id': cid, 'n': c, 'post': '', 'video': 'yt-only', 't': time.strftime('%Y-%m-%d %H:%M', time.gmtime(now))}])[-120:]
            save_state(st); return
        if not (PAGE_ID and TOKEN):
            sys.exit('Thiếu page_id hoặc secret FB_PAGE_TOKEN_GIGGLE')
        vid = publish(st, c, now, out, caption, {'kind': kind, 'id': cid}, None)
        if kind == 'meo' and D.get('va'):  # nguồn cho Bảng vàng ở câu đố sau
            st['board_src'] = {'video': vid, 'ans': str(D['va']), 't': now}; save_state(st)
        return
    if P.get('quote_vi') and P.get('r_vq'):  # nội dung do Apps Script chọn từ Google Sheet
        ids = str(P.get('ids') or 'sheet/sheet').split('/')
        quote = {'id': ids[0], 'vi': str(P['quote_vi']).strip(), 'en': str(P.get('quote_en') or '').strip()}
        riddle = {'id': ids[-1], 'vi_q': str(P['r_vq']).strip(), 'vi_a': str(P.get('r_va') or '').strip(),
                  'en_q': str(P.get('r_eq') or '').strip(), 'en_a': str(P.get('r_ea') or '').strip()}
    else:
        quote = pick(data['quotes'], c, 11)
        riddle = pick(data['riddles'], c, 29)
    th = THEMES[(c * 5) % len(THEMES)]
    vi_voice = VI_VOICES[c % 2]
    en_voice = EN_VOICES[(c * 5 + 1) % len(EN_VOICES)]
    print('Tin số', c, quote['id'], riddle['id'], 'phông', th[0], vi_voice, en_voice)

    # 1) giọng đọc + tiếng cười
    segs = [('qv', quote['vi'], vi_voice, '+0%'), ('qe', quote['en'], en_voice, '+0%')]
    wavs = {}
    for tag, text, voice, rate in segs:
        p = f'{WORK}/{tag}.wav'; tts(text, voice, rate, p, tag); wavs[tag] = read_wav(p)
    laugh_dir = os.path.join(ROOT, 'assets', 'laugh')
    fetch_laughs(laugh_dir)
    custom = [os.path.join(laugh_dir, f) for f in sorted(os.listdir(laugh_dir))] if os.path.isdir(laugh_dir) else []
    custom = [f for f in custom if f.lower().endswith(('.mp3', '.wav', '.m4a', '.ogg'))]
    def get_laugh(k, maxsec, start=0.0):
        if custom:
            src = custom[k % len(custom)]; to_wav(src, f'{WORK}/laugh{k}.wav'); lg = read_wav(f'{WORK}/laugh{k}.wav')[int(SR * start):int(SR * (start + maxsec))]
            n = min(len(lg), int(SR * 0.15)); lg = lg.copy(); lg[-n:] *= np.linspace(1, 0, n); lg[:n] *= np.linspace(0, 1, n)
            return lg / (np.max(np.abs(lg)) + 1e-9) * 0.75
        return synth_laugh(k + 5)
    laugh1 = get_laugh(c, 3.0)       # cười sau câu nói tiếng Việt
    laugh2 = get_laugh(c + 3, 2.5, 3.0 if custom and len(custom) == 1 else 0.0)   # cười sau câu nói tiếng Anh
    for tag, text, voice, rate in [
        ('rv', riddle['vi_q'], vi_voice, '+0%'),
        ('re', riddle['en_q'], en_voice, '+0%'),
        ('cv', 'Bình luận đáp án nhé!', vi_voice, '+5%'),
        ('ce', 'Comment your answer!', en_voice, '+5%')]:
        p = f'{WORK}/{tag}.wav'; tts(text, voice, rate, p, tag); wavs[tag] = read_wav(p)
    parts, t = [], 0.0
    def add(x, name=None):
        nonlocal t
        parts.append(x); t += len(x) / SR
    # câu đố lên trước, đếm ngược 5 giây, rồi câu nói vui kèm tiếng cười, cuối cùng là lời kêu gọi bình luận
    add(silence(0.3)); add(wavs['rv']); add(silence(0.25)); add(wavs['re']); add(silence(0.2))
    t_read = t
    add(synth_ticks(5.0))
    t_count_end = t
    add(silence(0.2))
    add(wavs['qv']); add(silence(0.2)); add(laugh1); add(silence(0.25))
    add(wavs['qe']); add(silence(0.2)); add(laugh2); add(silence(0.3))
    t_cta = t
    add(wavs['cv']); add(silence(0.25)); add(wavs['ce']); add(silence(0.7))
    audio = np.concatenate(parts)
    write_wav(f'{WORK}/audio.wav', audio)
    total = t
    durs = [t_read, 1.0, 1.0, 1.0, 1.0, 1.0, t_cta - t_count_end, total - t_cta]
    print('Thời lượng', [round(x, 1) for x in durs], 'tổng', round(total, 1))

    # 2) khung hình: một slide, ba trạng thái nhấn
    imgs = []
    plan = [('riddle', None), ('riddle', 5), ('riddle', 4), ('riddle', 3), ('riddle', 2), ('riddle', 1), ('quote', None), ('cta', None)]
    for i, (act, cn) in enumerate(plan):
        im = render_frame(th, quote, riddle, c, act, cn); p = f'{WORK}/f{i}.png'; im.save(p); imgs.append(p)
    if os.environ.get('SAVE_FRAMES'):
        for i, p in enumerate(imgs): Image.open(p).save(os.path.join(os.environ['SAVE_FRAMES'], f'frame{i}.png'))
    segs_v = []
    for i, p in enumerate(imgs):
        s = f'{WORK}/s{i}.mp4'; n = int(durs[i] * 30)
        vf = f"scale=1188:2112,zoompan=z='min(zoom+0.0004,1.04)':d={n}:s=1080x1920:fps=30,format=yuv420p"
        subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', p, '-vf', vf, '-t', f'{durs[i]:.2f}',
                               '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', s])
        segs_v.append(s)
    open(f'{WORK}/list.txt', 'w').write(''.join(f"file '{s}'\n" for s in segs_v))
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{WORK}/list.txt', '-c', 'copy', f'{WORK}/video.mp4'])
    out = f'{WORK}/final.mp4'
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{WORK}/video.mp4', '-i', f'{WORK}/audio.wav',
                           '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out])
    print('Đã dựng', out, os.path.getsize(out) // 1024, 'KB')

    hooks = [
        ("⏱️ Thử thách 5 giây: bạn đoán ra câu đố này không?",
         "5-second challenge: can you solve this riddle?"),
        ("🤔 Nghe thì dễ, nhưng nhiều người nghĩ mãi! Bạn thì sao?",
         "Sounds easy, but it trips up a lot of people! How about you?"),
        ("😄 Bạn đoán nhanh cỡ nào? Thử ngay trong 5 giây!",
         "How fast can you guess? Try it in 5 seconds!"),
        ("🧠 Đố bạn trả lời được ngay! Gõ đáp án xuống bình luận nhé.",
         "Bet you can solve it! Type your answer in the comments."),
        ("🔥 Ai đoán đúng đầu tiên nào? Đáp án bên dưới video sau!",
         "Who gets it right first? The answer comes in the next video!"),
    ]
    h_vi, h_en = hooks[c % len(hooks)]
    caption = (f"{h_vi}\n{h_en}\n\n"
               f"🧩 ĐỐ VUI / RIDDLE:\n{riddle['vi_q']}\n{riddle['en_q']}\n\n"
               f"💬 Bình luận đáp án ngay nhé! Đáp án sẽ có ở video tiếp theo.\n"
               f"💬 Comment your answer below! The answer will be in the next video.\n\n"
               f"#SongVuiMoiNgay #CauDoVui #Riddle #FunnyQuotes #BilingualVietnameseEnglish")
    open(f'{WORK}/caption.txt', 'w', encoding='utf8').write(caption)
    if PREVIEW:
        print('PREVIEW: không đăng, không đổi trạng thái.'); return
    if not (PAGE_ID and TOKEN):
        sys.exit('Thiếu page_id hoặc secret FB_PAGE_TOKEN_GIGGLE')

    heads = ['✅ ĐÁP ÁN / ANSWER', '💡 Đáp án đây rồi! / Here is the answer!', '🎯 Bạn đoán đúng chưa? / Did you get it?',
             '🔎 Cùng xem đáp án nhé! / Let us check the answer!']
    answer_text = (heads[c % len(heads)] + '\n'
                   f"❓ {riddle['vi_q']}\n👉 {riddle['vi_a']}\n\n"
                   f"❓ {riddle['en_q']}\n👉 {riddle['en_a']}")
    publish(st, c, now, out, caption, {'q': quote['id'], 'r': riddle['id']}, answer_text)


def _norm(t):
    import unicodedata, re
    t = unicodedata.normalize('NFD', str(t).lower().replace('đ', 'd'))
    return re.sub(r'[^a-z0-9 ]+', ' ', ''.join(ch for ch in t if unicodedata.category(ch) != 'Mn')).strip()


def get_board(st, need=5):
    """Bảng vàng: đếm bình luận THẬT của người xem ở câu đố trước (chỉ đọc). Chưa đủ `need` bình luận thì bỏ qua."""
    src = st.get('board_src') or {}
    if not src.get('video') or time.time() - float(src.get('t', 0)) < 3 * 3600: return None
    r = requests.get(f"{GV}/{src['video']}/comments", params={'fields': 'message,from', 'limit': 200, 'filter': 'stream', 'access_token': TOKEN}, timeout=40)
    if not r.ok: print('Bảng vàng: không đọc được bình luận', r.status_code, r.text[:150]); return None
    cm = [c for c in r.json().get('data', []) if str((c.get('from') or {}).get('id', '')) != PAGE_ID and (c.get('message') or '').strip()]
    keys = [k for k in (_norm(x) for x in __import__('re').split(r'[,:(/]| và ', src.get('ans', ''))) if len(k) >= 2][:2]
    ok = sum(1 for c in cm if any(k in _norm(c['message']) for k in keys))
    print('Bảng vàng: bình luận thật', len(cm), 'đúng', ok)
    return {'total': len(cm), 'correct': ok} if len(cm) >= need else None


def set_cover(vid, out):
    """Đặt ảnh bìa Reel = khung ở giây 0.7 (luôn là màn hình câu hỏi), tránh việc Facebook tự chọn khung có đáp án."""
    try:
        jpg = f'{WORK}/cover.jpg'
        subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '0.7', '-i', out, '-frames:v', '1', '-q:v', '2', jpg])
        with open(jpg, 'rb') as fh:
            r = requests.post(f'{GV}/{vid}/thumbnails', data={'is_preferred': 'true', 'access_token': TOKEN}, files={'source': fh}, timeout=120)
        print('Ảnh bìa', r.status_code, r.text[:200])
    except Exception as e:
        print('Ảnh bìa lỗi (bỏ qua)', e)


def post_story(out):
    """Đăng cùng video lên Tin (Story) của Trang. Lỗi ở đây không làm hỏng tin chính."""
    try:
        r = requests.post(f'{GV}/{PAGE_ID}/video_stories', data={'upload_phase': 'start', 'access_token': TOKEN}, timeout=60)
        print('Story start', r.status_code, r.text[:300]); r.raise_for_status()
        sid, up = r.json()['video_id'], r.json()['upload_url']
        size = os.path.getsize(out)
        with open(out, 'rb') as fh:
            u = requests.post(up, headers={'Authorization': 'OAuth ' + TOKEN, 'offset': '0', 'file_size': str(size)}, data=fh, timeout=600)
        print('Story upload', u.status_code, u.text[:200]); u.raise_for_status()
        fin = requests.post(f'{GV}/{PAGE_ID}/video_stories', data={'upload_phase': 'finish', 'video_id': sid, 'access_token': TOKEN}, timeout=120)
        print('Story finish', fin.status_code, fin.text[:300])
    except Exception as e:
        print('Story lỗi (bỏ qua)', e)


def publish(st, c, now, out, caption, hist, answer_text):
    """Đăng Reel, ghi trạng thái, bình luận các đáp án còn chờ của bản cũ."""
    # 3) đăng Reel
    r = requests.post(f'{GV}/{PAGE_ID}/video_reels', data={'upload_phase': 'start', 'access_token': TOKEN}, timeout=60)
    print(r.status_code, r.text[:300]); r.raise_for_status()
    vid, up = r.json()['video_id'], r.json()['upload_url']
    size = os.path.getsize(out)
    with open(out, 'rb') as fh:
        u = requests.post(up, headers={'Authorization': 'OAuth ' + TOKEN, 'offset': '0', 'file_size': str(size)}, data=fh, timeout=600)
    print(u.status_code, u.text[:200]); u.raise_for_status()
    fin = requests.post(f'{GV}/{PAGE_ID}/video_reels', data={'upload_phase': 'finish', 'video_id': vid, 'access_token': TOKEN,
                        'video_state': 'PUBLISHED', 'description': caption}, timeout=120)
    print(fin.status_code, fin.text[:300]); fin.raise_for_status()
    post_id = (fin.json() or {}).get('post_id') or ''
    for _ in range(12):
        s = requests.get(f'{GV}/{vid}', params={'fields': 'status', 'access_token': TOKEN}, timeout=30).json()
        print(s)
        if (s.get('status') or {}).get('video_status') in ('ready', 'error'): break
        time.sleep(10)

    # 4) cập nhật trạng thái NGAY (tránh đăng trùng nếu bước sau lỗi), rồi bình luận đáp án của tin trước
    pend = list(st.get('pending', []))
    st['counter'] = c + 1; st['last_time'] = now
    kc = st.setdefault('kcount', {}); kc[hist['kind']] = int(kc.get(hist['kind'], 0)) + 1
    st['history'] = (st.get('history', []) + [dict(hist, n=c, post=post_id, video=vid,
                                               t=time.strftime('%Y-%m-%d %H:%M', time.gmtime(now)))])[-120:]
    st['pending'] = pend
    save_state(st)
    set_cover(vid, out)   # ảnh bìa = khung câu hỏi, không bao giờ là khung đáp án
    post_story(out)       # đăng thêm vào Tin (Story) của Trang
    new_pending = []
    for item in pend:
        ok = False
        for target in dict.fromkeys([x for x in (item.get('post'), item.get('video')) if x]):
            try:
                cm = requests.post(f'{GV}/{target}/comments', data={'message': item['text'], 'access_token': TOKEN}, timeout=60)
                print('Bình luận đáp án', target, cm.status_code, cm.text[:200])
                if cm.ok: ok = True; break
            except Exception as e:
                print('Bình luận lỗi', e)
        if not ok:
            item['tries'] = item.get('tries', 0) + 1
            if item['tries'] < 6: new_pending.append(item)
    if answer_text: new_pending.append({'post': post_id, 'video': vid, 'text': answer_text, 'tries': 0})
    st['pending'] = new_pending[-8:]
    save_state(st)
    print('Xong tin', c)
    return vid


if __name__ == '__main__':
    main()
