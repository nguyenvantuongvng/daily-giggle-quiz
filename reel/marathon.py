"""Weekly long-form 'Brain Teaser Marathon' (8-10 min) for YouTube watch hours.
Builds 12 fresh puzzles with show.build (different content from the daily Shorts), joins them, writes youtube_long.txt."""
import os, sys, json, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make as M
import show
import wide

WORK = M.WORK
PLAN = ['odd', 'meo', 'trivia', 'matht', 'emoji', 'link', 'dungsai', 'vuatv', 'tienganh', 'cups', 'matht', 'link']
PLAN_B = ['emoji', 'dungsai', 'link', 'odd', 'trivia', 'meo', 'vuatv', 'matht', 'cups', 'tienganh', 'trivia', 'emoji']  # Sunday edition: same genres, different order
NAMES = {'odd': 'Odd Emoji Out', 'meo': "Cat's Riddles", 'emoji': 'Emoji Charades', 'quyluat': 'Pattern Pop', 'dungsai': 'Fact or Fib', 'vuatv': 'Word Scramble', 'tienganh': 'Would You Rather', 'matht': 'Math Trap', 'link': 'Word Link', 'trivia': 'Trivia Time', 'cups': 'Cup Shuffle'}


def allowed():
    """Bảng điều khiển: marathon on/off và từng ngày Thứ Bảy/Chủ nhật (chỉ áp dụng cho lần chạy theo lịch)."""
    if os.environ.get('GITHUB_EVENT_NAME') != 'schedule': return True
    mc = wide.cfg().get('marathon') or {}
    wd = time.gmtime(time.time() + 7 * 3600).tm_wday  # 5 = Saturday, 6 = Sunday (Vietnam time)
    return bool(mc.get('on', True)) and bool(mc.get('sat' if wd == 5 else 'sun', True))


def main():
    if not allowed(): print('Bảng điều khiển: marathon đang tắt cho hôm nay, bỏ qua.'); return
    st = M.load_state(); n = int(st.get('marathon', 0)) + 1
    os.makedirs(WORK, exist_ok=True); parts = []
    plan = PLAN_B if n % 2 == 0 else PLAN
    intro = wide.intro_card(f'{WORK}/part_intro.mp4', f'Weekend Brain Teaser Challenge #{n}', '12 puzzles. Pause, guess, and score yourself!'); starts = [0.0]; t = wide.dur(intro)
    parts.append(intro)
    for i, k in enumerate(plan):
        D = {'kcount': 500 + n * 12 + i, 'think': 6, 'cta': i == len(PLAN) - 1}
        out, cap, cid = show.build(k, 900 + n * 12 + i, D)
        raw = f'{WORK}/raw{i:02d}.mp4'; os.replace(out, raw); p = f'{WORK}/part{i:02d}.mp4'
        wide.to_wide(raw, p, label='Weekend Challenge', idx=i + 1, total=len(plan), name=NAMES[k]); os.remove(raw)
        starts.append(t); t += wide.dur(p); parts.append(p); print('part', i, k, cid)
    lst = f'{WORK}/parts.txt'; open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    outp = f'{WORK}/marathon.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', outp], check=True)
    fm = lambda x: '%d:%02d' % (int(x) // 60, int(x) % 60)
    chapters = '0:00 Intro\n' + '\n'.join(f'{fm(starts[i + 1])} Puzzle {i + 1}: {NAMES[k]}' for i, k in enumerate(plan))
    title = f'Weekend Brain Teaser Challenge #{n}: 12 Puzzles, Riddles and Emoji Games | Brain Snack'[:100]
    desc = ('12 fresh brain teasers with Mimi the Cat and Bolt the Robot: ' + ', '.join(sorted(set(NAMES[k] for k in plan))) + '.\n\nCHAPTERS\n' + chapters + '\n\n'
            'Pause, think, then see the answer. Score yourself and tell us your result in the comments!\n\nNew puzzles every day on Shorts. Subscribe so you never miss one.\n\n'
            '#brainteaser #puzzle #riddles #quiz #emoji')
    open(f'{WORK}/youtube_long.txt', 'w', encoding='utf8').write('TIÊU ĐỀ:\n' + title + '\n\nMÔ TẢ:\n' + desc + '\n')
    st['marathon'] = n
    if os.environ.get('SAVE_STATE') == '1': M.save_state(st)
    print('done', outp)


if __name__ == '__main__':
    main()
