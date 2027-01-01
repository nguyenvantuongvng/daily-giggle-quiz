"""16:9 long-form framing for Brain Snack (YouTube watch hours only count from public long-form videos).
to_wide(): puts a 9:16 clip in a 1920x1080 frame (blurred backdrop, side panels with round counter / tips).
intro_card(): 4-second title card. wide_auto(): converts WORK/final.mp4 when it is longer than 85 s (Reels limit is 90 s)."""
import os, sys, subprocess, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter
import make as M

WORK = M.WORK
WW, HH = 1920, 1080
FG_W = 608  # 9:16 clip scaled to the frame height


def cfg():
    """config.json (bảng điều khiển): wide = {mode: auto|off|all, every: 2..5, series: [..]}."""
    try: return json.load(open(os.path.join(M.ROOT, 'config.json'), encoding='utf8'))
    except Exception: return {}


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode().strip())


def _grad(c1, c2):
    a = Image.new('RGB', (1, HH)); px = a.load(); r1 = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5)); r2 = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    for y in range(HH): t = y / (HH - 1); px[0, y] = tuple(int(r1[k] + (r2[k] - r1[k]) * t) for k in range(3))
    return a.resize((WW, HH)).convert('RGBA')


def _txt(d, text, f, cx, y, fill, maxw=None):
    lines = M.wrap(text, f, maxw) if maxw else [text]
    for ln in lines:
        d.text((cx - f.getlength(ln) / 2, y), ln, font=f, fill=fill); y += M.lh(f)
    return y


def panel(label, idx, total, name, tip, th=('#2E1065', '#C026D3'), accent='#F59E0B'):
    """Transparent 1920x1080 overlay: left and right side panels around the centred phone-style clip."""
    im = Image.new('RGBA', (WW, HH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0 = (WW - FG_W) // 2; lw = x0 - 70
    for side in (0, 1):
        px = 50 if side == 0 else x0 + FG_W + 20
        d.rounded_rectangle((px, 60, px + lw, HH - 60), 46, fill=(0, 0, 0, 120), outline=(255, 255, 255, 70), width=3)
    cl, cr = 50 + lw / 2, x0 + FG_W + 20 + lw / 2
    fb, fm, fs = M.font(M.TAGFONT, 54), M.font(M.TAGFONT, 40), M.font(M.TAGFONT, 32)
    _txt(d, 'BRAIN SNACK', fb, cl, 110, '#FFFFFF')
    _txt(d, label, fs, cl, 190, accent)
    big = M.font(M.TAGFONT, 150)
    if idx:
        _txt(d, f'{idx}', big, cl, 300, '#FFFFFF'); _txt(d, f'of {total}', fm, cl, 480, '#FFFFFF')
        d.rounded_rectangle((cl - lw * 0.38, 590, cl + lw * 0.38, 618), 14, fill=(255, 255, 255, 80))
        d.rounded_rectangle((cl - lw * 0.38, 590, cl - lw * 0.38 + 2 * lw * 0.38 * idx / total, 618), 14, fill=accent)
    _txt(d, name, fm, cl, 680, '#FFFFFF', lw - 60)
    M.paste_emoji(im, '🐱', cl - 70, 905, 110); M.paste_emoji(im, '🤖', cl + 70, 905, 110)
    _txt(d, 'Pause and guess', fb, cr, 110, '#FFFFFF', lw - 40)
    _txt(d, tip, fm, cr, 330, '#FFFFFF', lw - 60)
    M.paste_emoji(im, '🧠', cr, 760, 150)
    _txt(d, 'Comment your score!', fm, cr, 890, accent, lw - 40)
    return im


def to_wide(src, dst, label='Puzzle', idx=0, total=0, name='', tip='Think first, then watch the answer!'):
    M.ensure_fonts()
    pf = f'{WORK}/_panel.png'; panel(label, idx, total, name, tip).save(pf)
    x0 = (WW - FG_W) // 2
    fc = (f'[0:v]split=2[a][b];[a]scale={WW}:{HH}:force_original_aspect_ratio=increase,crop={WW}:{HH},boxblur=40:6,eq=brightness=-0.28:saturation=1.15[bg];'
          f'[b]scale={FG_W}:{HH}[fg];[bg][fg]overlay={x0}:0[m];[m][1:v]overlay=0:0,format=yuv420p[v]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-loop', '1', '-i', pf, '-filter_complex', fc, '-map', '[v]', '-map', '0:a?', '-shortest', '-r', '30',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-c:a', 'aac', '-ar', '44100', '-ac', '2', '-b:a', '160k', '-movflags', '+faststart', dst], check=True)
    return dst


def intro_card(dst, title, sub, seconds=4):
    M.ensure_fonts()
    im = _grad('#2E1065', '#C026D3'); d = ImageDraw.Draw(im)
    f1, f2, f3 = M.font(M.TAGFONT, 92), M.font(M.TAGFONT, 50), M.font(M.TAGFONT, 44)
    y = _txt(d, title, f1, WW / 2, 300, '#FFFFFF', 1500)
    _txt(d, sub, f2, WW / 2, y + 30, '#FDE68A', 1500)
    M.paste_emoji(im, '🐱', WW / 2 - 170, 800, 220); M.paste_emoji(im, '🤖', WW / 2 + 170, 800, 220)
    _txt(d, 'Mimi the Cat vs Bolt the Robot', f3, WW / 2, 940, '#FFFFFF')
    pf = f'{WORK}/_intro.png'; im.convert('RGB').save(pf)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-t', str(seconds), '-i', pf, '-f', 'lavfi', '-t', str(seconds), '-i', 'anullsrc=r=44100:cl=stereo', '-r', '30',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', dst], check=True)
    return dst


def wide_auto(min_sec=85):
    """YouTube frame alternation: for the same series, even posts stay vertical (Shorts), odd posts go out as a 16:9 long video.
    Anything over 85 s (Reels limit is 90 s) always gets the 16:9 version. Facebook keeps the vertical Reel."""
    src = f'{WORK}/final.mp4'
    if not os.path.exists(src): print('no final.mp4'); return
    d = dur(src); kind, kc = '', 0
    try:
        st = M.load_state(); kind = (st.get('history') or [{}])[-1].get('kind', ''); kc = int((st.get('kcount') or {}).get(kind, 1)) - 1  # counter was already advanced after publishing
    except Exception as e: print('state?', e)
    w = cfg().get('wide') or {}; mode = w.get('mode', 'auto'); every = max(2, int(w.get('every', 2) or 2)); ser = w.get('series')
    only = os.environ.get('WIDE_SERIES', 'all').strip().lower()
    if mode == 'off': print('wide: tắt từ bảng điều khiển, giữ Short dọc:', kind); return
    ok_series = (only == 'all' or kind in only.split(',')) and (not ser or kind in ser)
    alt = mode == 'all' and ok_series or (mode == 'auto' and ok_series and kc % every == every - 1)
    if d <= min_sec and not alt: print('stays a vertical Short:', kind, kc, round(d), 's'); return
    dst = f'{WORK}/final_wide.mp4'; to_wide(src, dst, label=(KIND_NAME.get(kind, 'Brain teaser')), name='Think first, then see the answer!')
    meta = f'{WORK}/youtube.txt'; meta2 = f'{WORK}/youtube_wide.txt'
    if os.path.exists(meta): open(meta2, 'w', encoding='utf8').write(open(meta, encoding='utf8').read().replace('#Shorts', '#BrainSnack #Puzzle'))
    print('wide version for', kind, kc, round(dur(dst)), 's')
    env = os.environ.get('GITHUB_ENV')
    if env:
        with open(env, 'a') as f: f.write(f'YT_VIDEO={dst}\nYT_WIDE=1\nYT_META={meta2}\n')


KIND_NAME = {'odd': 'Odd Emoji Out', 'meo': "Cat's Riddles", 'emoji': 'Emoji Charades', 'quyluat': 'Pattern Pop', 'dungsai': 'Fact or Fib?', 'vuatv': 'Word Scramble', 'tienganh': 'Would You Rather?',
             'matht': 'Math Trap', 'link': 'Word Link', 'trivia': 'Trivia Time', 'cups': 'Cup Shuffle', 'contest': 'The Big Contest', 'beat': 'Say It On The Beat'}


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'auto': wide_auto()
    else:
        to_wide(sys.argv[1], sys.argv[2], 'Test', 3, 12, 'Fact or Fib?')
