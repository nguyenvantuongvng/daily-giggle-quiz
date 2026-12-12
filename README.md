# Daily Giggle Quiz

Automatic English-language puzzle Reels (Facebook) and Shorts (YouTube) for a Western audience.
Hosts: Mimi the Cat and Bolt the Robot. Built on the song-vui-moi-ngay architecture (Apps Script scheduler -> GitHub Actions -> Python video builder).

Series: Odd Emoji Out (`odd`), Emoji Charades (`emoji`), Cat's Riddles (`meo`), Pattern Pop (`quyluat`), Fact or Fib (`dungsai`), Word Scramble (`vuatv`), Would You Rather (`tienganh`).

- Content: `data/en_content.json` (rebuilt from `tools/en_*.py` with `python tools/build_en.py`).
- Video builder: `reel/show.py`; posting: `reel/make.py`; YouTube: `reel/yt_upload.py`.
- Scheduler: `appscript/Code.gs` (Apps Script, Script Properties `GH_TOKEN`, `PAGE_ID`).
- Secrets: `FB_PAGE_TOKEN_GIGGLE`, `FB_PAGE_ID`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
