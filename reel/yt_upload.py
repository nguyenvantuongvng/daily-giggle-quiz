"""Đăng video lên YouTube Shorts (chế độ riêng tư) bằng YouTube Data API v3.
Cần 3 secret: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. Thiếu thì bỏ qua, không làm hỏng bước đăng Facebook."""
import json, os, sys, time, requests

WORK = os.environ.get('WORK_DIR', '/tmp/giggle')


def playlist_title():
    """Danh sách phát theo loạt: marathon -> một danh sách riêng; Short/khung ngang -> theo loạt của bài vừa đăng (state.json)."""
    if os.environ.get('YT_LONG'): return 'Weekend Brain Teaser Challenges'
    names = {'odd': 'Odd Emoji Out', 'meo': "Cat's Riddles", 'emoji': 'Emoji Charades', 'quyluat': 'Pattern Pop', 'dungsai': 'Fact or Fib?', 'vuatv': 'Word Scramble', 'tienganh': 'Would You Rather?',
             'matht': 'Math Trap', 'link': 'Word Link', 'trivia': 'Trivia Time', 'cups': 'Cup Shuffle (Find the Cat)', 'contest': 'The Big Contest', 'beat': 'Say It On The Beat'}
    try:
        st = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'state.json'), encoding='utf8'))
        return names.get((st.get('history') or [{}])[-1].get('kind', ''))
    except Exception: return None


def add_to_playlist(h, vid_id, privacy):
    title = playlist_title()
    if not title: print('Danh sách phát: không biết loạt, bỏ qua'); return
    full = 'Brain Snack: ' + title if not os.environ.get('YT_LONG') else title
    api = 'https://www.googleapis.com/youtube/v3/'
    pid, page = None, None
    while not pid:
        r = requests.get(api + 'playlists', params={'part': 'snippet', 'mine': 'true', 'maxResults': 50, **({'pageToken': page} if page else {})}, headers=h, timeout=60)
        if r.status_code != 200: print('Danh sách phát: không đọc được', r.status_code, r.text[:200], '(token có thể thiếu quyền youtube, cần cấp lại)'); return
        j = r.json()
        for it in j.get('items', []):
            if it['snippet']['title'] == full: pid = it['id']; break
        page = j.get('nextPageToken')
        if not page: break
    if not pid:
        c = requests.post(api + 'playlists?part=snippet,status', headers=dict(h, **{'Content-Type': 'application/json'}), timeout=60,
                          data=json.dumps({'snippet': {'title': full, 'description': 'Brain Snack puzzles, riddles and emoji games with Mimi the Cat and Bolt the Robot. New ones every day!', 'defaultLanguage': 'en'}, 'status': {'privacyStatus': 'public' if privacy == 'public' else 'private'}}))
        if c.status_code != 200: print('Danh sách phát: không tạo được', c.status_code, c.text[:200]); return
        pid = c.json()['id']; print('Danh sách phát: đã tạo', full)
    body = json.dumps({'snippet': {'playlistId': pid, 'resourceId': {'kind': 'youtube#video', 'videoId': vid_id}}})
    for k in range(4):
        a = requests.post(api + 'playlistItems?part=snippet', headers=dict(h, **{'Content-Type': 'application/json'}), timeout=60, data=body)
        if a.status_code == 200: break
        if a.status_code in (404, 409, 500, 503) and k < 3: time.sleep(8 * (k + 1)); continue
        break
    ok = a.status_code == 200
    if not ok and a.status_code == 409:  # maybe it is already in there
        try:
            q = requests.get(api + 'playlistItems', params={'part': 'id', 'playlistId': pid, 'videoId': vid_id}, headers=h, timeout=60).json()
            ok = bool(q.get('items'))
        except Exception: pass
    print('Danh sách phát:', full, '←', vid_id, 'OK' if ok else f'lỗi {a.status_code} {a.text[:600]}')


def _cfg():
    try: return json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config.json'), encoding='utf8')).get('yt') or {}
    except Exception: return {}


def main():
    if not os.environ.get('YT_LONG') and _cfg().get('upload') is False: print('Bảng điều khiển: tải lên YouTube đang tắt, bỏ qua.'); return 0
    cid, sec, rt = (os.environ.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN'))
    if not (cid and sec and rt): print('YouTube: chưa có khóa, bỏ qua'); return 0
    vid, meta = os.environ.get('YT_VIDEO', f'{WORK}/final.mp4'), os.environ.get('YT_META', f'{WORK}/youtube.txt')
    if not (os.path.exists(vid) and os.path.exists(meta)): print('YouTube: chưa có video/tiêu đề, bỏ qua'); return 0
    txt = open(meta, encoding='utf8').read()
    title = txt.split('TIÊU ĐỀ:\n', 1)[1].split('\n\nMÔ TẢ:', 1)[0].strip()[:100]
    desc = txt.split('MÔ TẢ:\n', 1)[1].strip()[:4900]
    tok = requests.post('https://oauth2.googleapis.com/token', data=dict(client_id=cid, client_secret=sec, refresh_token=rt, grant_type='refresh_token'), timeout=60)
    if tok.status_code != 200: print('YouTube: lỗi đổi token', tok.status_code, tok.text[:300]); return 1
    h = {'Authorization': 'Bearer ' + tok.json()['access_token']}
    body = {'snippet': {'title': title, 'description': desc, 'categoryId': '24', 'tags': ['puzzle', 'riddle', 'brain teaser', 'quiz', 'emoji', 'fun'] + (['compilation', 'marathon', 'puzzle compilation'] if os.environ.get('YT_LONG') else ['brain snack'] if os.environ.get('YT_WIDE') else ['shorts']), 'defaultLanguage': 'en', 'defaultAudioLanguage': 'en'},
            'status': {'privacyStatus': os.environ.get('YT_PRIVACY', 'private'), 'selfDeclaredMadeForKids': False}}
    data = open(vid, 'rb').read()
    r = requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',
                      headers=dict(h, **{'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(data))}), data=json.dumps(body), timeout=60)
    if r.status_code != 200: print('YouTube: lỗi khởi tạo', r.status_code, r.text[:300]); return 1
    u = requests.put(r.headers['Location'], headers={'Content-Type': 'video/mp4'}, data=data, timeout=600)
    if u.status_code not in (200, 201): print('YouTube: lỗi tải lên', u.status_code, u.text[:300]); return 1
    vid_id = u.json().get('id'); real = '?'
    try:  # đọc lại trạng thái thật: video của dự án chưa kiểm định bị YouTube khóa riêng tư dù yêu cầu công khai
        g = requests.get('https://www.googleapis.com/youtube/v3/videos', params={'part': 'status', 'id': vid_id}, headers=h, timeout=60).json()
        real = g['items'][0]['status'].get('privacyStatus', '?') + ('/' + g['items'][0]['status'].get('uploadStatus', ''))
    except Exception as e: real = 'không đọc được: ' + str(e)[:80]
    print('YouTube: đã đăng', vid_id, 'yêu cầu', body['status']['privacyStatus'], '→ thực tế', real)
    try:
        if _cfg().get('playlists', True): add_to_playlist(h, vid_id, body['status']['privacyStatus'])
        else: print('Danh sách phát: tắt từ bảng điều khiển')
    except Exception as e: print('Danh sách phát: lỗi', str(e)[:200])
    return 0


if __name__ == '__main__':
    sys.exit(main())
