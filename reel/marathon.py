"""Weekly long-form 'Brain Teaser Marathon' (8-10 min) for YouTube watch hours.
Builds 12 fresh puzzles with show.build (different content from the daily Shorts), joins them, writes youtube_long.txt."""
import os, sys, json, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make as M
import show

WORK = M.WORK
PLAN = ['odd', 'meo', 'trivia', 'matht', 'emoji', 'link', 'dungsai', 'vuatv', 'tienganh', 'cups', 'matht', 'link']
NAMES = {'odd': 'Odd Emoji Out', 'meo': "Cat's Riddles", 'emoji': 'Emoji Charades', 'quyluat': 'Pattern Pop', 'dungsai': 'Fact or Fib', 'vuatv': 'Word Scramble', 'tienganh': 'Would You Rather', 'matht': 'Math Trap', 'link': 'Word Link', 'trivia': 'Trivia Time', 'cups': 'Find the Cat'}


def main():
    st = M.load_state(); n = int(st.get('marathon', 0)) + 1
    os.makedirs(WORK, exist_ok=True); parts = []
    for i, k in enumerate(PLAN):
        D = {'kcount': 500 + n * 12 + i, 'think': 6, 'cta': i == len(PLAN) - 1}
        out, cap, cid = show.build(k, 900 + n * 12 + i, D)
        p = f'{WORK}/part{i:02d}.mp4'; os.replace(out, p); parts.append(p); print('part', i, k, cid)
    lst = f'{WORK}/parts.txt'; open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    outp = f'{WORK}/marathon.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', outp], check=True)
    title = f'Brain Teaser Marathon #{n}: 12 Puzzles, Riddles and Emoji Games | Brain Snack'[:100]
    desc = ('12 fresh brain teasers with Mimi the Cat and Bolt the Robot: ' + ', '.join(sorted(set(NAMES[k] for k in PLAN))) + '.\n'
            'Pause, think, then see the answer. Score yourself and tell us your result in the comments!\n\nNew puzzles every day on Shorts. Subscribe so you never miss one.\n\n'
            '#braintease #puzzle #riddles #quiz #emoji')
    open(f'{WORK}/youtube_long.txt', 'w', encoding='utf8').write('TIÊU ĐỀ:\n' + title + '\n\nMÔ TẢ:\n' + desc + '\n')
    st['marathon'] = n
    if os.environ.get('SAVE_STATE') == '1': M.save_state(st)
    print('done', outp)


if __name__ == '__main__':
    main()
