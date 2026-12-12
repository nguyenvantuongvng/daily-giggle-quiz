/** Daily Giggle Quiz - Apps Script scheduler (English bot for a Western audience).
 *  Hosts: Mimi the Cat and Bolt the Robot. No Sheet needed: content lives in the repo (data/en_content.json).
 *  Script Properties to set once: GH_TOKEN (GitHub token with Contents write), PAGE_ID (Facebook Page ID).
 *  Run SETUP_TRIGGERS once. Weekly plan: 30 videos, 7 series. The plan below MUST match WEEK_PLAN in reel/show.py.
 *  Times are Vietnam time (script clock): 04:00 = 4pm ET / 9pm UK, 08:00 = 8pm ET / 5pm PT, 19:00 = 7am ET / 12pm UK,
 *  21:00 = 9am ET (weekend only), 23:00 = 11am ET / 4pm UK. */
var CFG = {
  GH_REPO: 'nguyenvantuongvng/daily-giggle-quiz',
  WEEKDAY_TIMES: [[4, 0], [8, 0], [19, 0], [23, 0]],
  WEEKEND_TIMES: [[4, 0], [8, 0], [19, 0], [21, 0], [23, 0]],
  WEEK_PLAN: [
    ['cups', 'odd', 'trivia', 'emoji'],
    ['link', 'meo', 'cups', 'trivia'],
    ['dungsai', 'emoji', 'matht', 'vuatv'],
    ['trivia', 'link', 'meo', 'odd'],
    ['tienganh', 'cups', 'emoji', 'matht'],
    ['cups', 'odd', 'trivia', 'matht', 'vuatv'],
    ['emoji', 'dungsai', 'link', 'meo', 'tienganh']
  ],
  EPOCH: '2026-12-14',   // a Monday (Vietnam date)
  THINK: 8,              // seconds for viewers to think (4-12)
  EVENT: 'dang_tin',
  TZ: 'Asia/Ho_Chi_Minh'
};

function _props() { return PropertiesService.getScriptProperties(); }
function _log(msg) {
  var p = _props(), arr = [];
  try { arr = JSON.parse(p.getProperty('LOG') || '[]'); } catch (e) {}
  arr.push(Utilities.formatDate(new Date(), CFG.TZ, 'yyyy-MM-dd HH:mm') + ' ' + msg);
  p.setProperty('LOG', JSON.stringify(arr.slice(-60)));
  Logger.log(msg);
}

function _dispatch(payload) {
  var token = _props().getProperty('GH_TOKEN');
  if (!token) throw new Error('Missing Script Property GH_TOKEN');
  var r = UrlFetchApp.fetch('https://api.github.com/repos/' + CFG.GH_REPO + '/dispatches', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
    payload: JSON.stringify({ event_type: CFG.EVENT, client_payload: payload })
  });
  var code = r.getResponseCode();
  _log('dispatch ' + payload.kind + ' preview=' + payload.preview + ' -> HTTP ' + code + (code === 204 ? '' : ' ' + r.getContentText().slice(0, 200)));
  return code;
}

/** Day number since EPOCH (Vietnam date), weekday index (0 = Monday) and the time slots of today. */
function _today() {
  var now = new Date();
  var ymd = Utilities.formatDate(now, CFG.TZ, 'yyyy-MM-dd').split('-').map(Number), ep = CFG.EPOCH.split('-').map(Number);
  var day = Math.round((Date.UTC(ymd[0], ymd[1] - 1, ymd[2]) - Date.UTC(ep[0], ep[1] - 1, ep[2])) / 86400000);
  var hm = Number(Utilities.formatDate(now, CFG.TZ, 'H')) + Number(Utilities.formatDate(now, CFG.TZ, 'm')) / 60;
  var wd = ((day % 7) + 7) % 7;
  return { day: day, wd: wd, hm: hm, times: wd < 5 ? CFG.WEEKDAY_TIMES : CFG.WEEKEND_TIMES };
}
function _kindAt(day, idx) { return CFG.WEEK_PLAN[((day % 7) + 7) % 7][idx]; }
function _kindNow() {
  var t = _today(), best = -1, bd = 99;
  t.times.forEach(function (hm, i) { var dd = Math.abs(t.hm - (hm[0] + hm[1] / 60)); if (dd < bd) { bd = dd; best = i; } });
  return (best >= 0 && bd <= 0.75) ? _kindAt(t.day, best) : null;
}

function _send(preview, force, kind) {
  var pid = _props().getProperty('PAGE_ID');
  if (!pid && !preview) throw new Error('Missing Script Property PAGE_ID');
  kind = kind || _kindNow();
  if (!kind) { _log('No video scheduled at this hour today, skipping'); return 0; }
  return _dispatch({ page_id: pid || '', preview: String(preview), force: String(force), kind: kind, ids: kind, data: { think: CFG.THINK } });
}

/** Called by the time triggers: picks the series for the current slot. */
function POST_NOW() { return _send(false, false); }
function PREVIEW_NOW() { return _send(true, false); }
function POST_FORCE() { return _send(false, true); }
function PREVIEW_MEO() { return _send(true, false, 'meo'); }
function PREVIEW_ODD() { return _send(true, false, 'odd'); }
function PREVIEW_EMOJI() { return _send(true, false, 'emoji'); }
function PREVIEW_QUYLUAT() { return _send(true, false, 'quyluat'); }
function PREVIEW_DUNGSAI() { return _send(true, false, 'dungsai'); }
function PREVIEW_VUATV() { return _send(true, false, 'vuatv'); }
function PREVIEW_TIENGANH() { return _send(true, false, 'tienganh'); }
function PREVIEW_MATHT() { return _send(true, false, 'matht'); }
function PREVIEW_LINK() { return _send(true, false, 'link'); }
function PREVIEW_TRIVIA() { return _send(true, false, 'trivia'); }
function PREVIEW_CUPS() { return _send(true, false, 'cups'); }
function POST_MEO() { return _send(false, true, 'meo'); }
function POST_ODD() { return _send(false, true, 'odd'); }
function POST_EMOJI() { return _send(false, true, 'emoji'); }

/** Run once (and again after changing times): one daily trigger per time slot; days without a video at that slot skip themselves. */
function SETUP_TRIGGERS() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  var all = {};
  CFG.WEEKDAY_TIMES.concat(CFG.WEEKEND_TIMES).forEach(function (hm) { all[hm[0] + ':' + hm[1]] = hm; });
  Object.keys(all).forEach(function (k) {
    var hm = all[k];
    ScriptApp.newTrigger('POST_NOW').timeBased().atHour(hm[0]).nearMinute(hm[1]).everyDays(1).inTimezone(CFG.TZ).create();
  });
  _log('Created ' + Object.keys(all).length + ' time slots: 4 videos Mon-Fri, 5 Sat-Sun (30 per week)');
}
function SHOW_LOG() { Logger.log(_props().getProperty('LOG')); }
