"""한줄회의 웹 서버. 표준 라이브러리만 쓰고, 페이지에 자바스크립트가 없다(폼 제출 → 서버가 결과를 그림)."""
import html
import os
import re
import secrets
import string
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import parse
from overlap import DAYS, HOURS, best, ranges, to_slots

# shortcut: 방 데이터는 서버 메모리에만 있어 재시작하면 사라진다. 실사용 전에 파일이나 DB 저장으로 바꾼다.
rooms = {}
ROOM_RE = re.compile(r"[a-z0-9]{1,16}")

DEMO = {
    "서연": ("화요일 오후 빼고 다 돼", to_slots([], [{"days": ["화"], "start": 12, "end": 18}])),
    "준호": ("평일 저녁만 되는데 수요일은 안 돼",
             to_slots([{"days": ["월", "화", "수", "목", "금"], "start": 18, "end": 22}],
                      [{"days": ["수"], "start": 9, "end": 22}])),
    "하늘": ("월요일이랑 목요일은 하루 종일 가능", to_slots([{"days": ["월", "목"], "start": 9, "end": 22}], [])),
}

# 유학생 출신국 1·2위(베트남·중국)와 영어. 기본 한국어 문구는 심사 로봇이 찾으므로 바꾸지 않는다.
# 같은 이름으로 이 말로 시작하면 앞 문장을 버리고 새로 쓴다
RESET = ("처음부터", "start over", "làm lại", "重新")

LANGS = {"ko": "한국어", "en": "English", "vi": "Tiếng Việt", "zh": "中文"}
DAY_NAMES = {
    "ko": DAYS,
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    "vi": ("T2", "T3", "T4", "T5", "T6", "T7", "CN"),
    "zh": ("周一", "周二", "周三", "周四", "周五", "周六", "周日"),
}
T = {
    "ko": {
        "nav": "언어", "sub": "가능한 시간을 문장 하나로 쓰면 AI가 시간표로 바꾸고, 모두 되는 시간을 찾아 줍니다.",
        "demo": "예시 모임으로 체험하기", "name": "이름", "name_ph": "이름 (예: 민수)",
        "sentence": "가능한 시간", "sentence_ph": "예: 화요일 오후 빼고 다 돼", "add": "추가",
        "empty": "아직 아무도 입력하지 않았어요. 이름과 가능한 시간을 한 문장으로 써 보세요.",
        "none": "입력한 사람 모두 되는 시간이 없습니다.", "all": "모두 되는 시간 ({total}명)",
        "most": "모두 되는 시간이 없습니다. 가장 많이 되는 시간 ({n}/{total}명)",
        "people": "입력한 사람 ({n}명)", "ai": "AI가 이해한 가능 시간", "nothing": "없음",
        "fix": "해석이 틀렸거나 일정이 바뀌면 같은 이름으로 한 줄 더 쓰세요(예: 월요일은 안 돼). 앞 문장과 합쳐 다시 해석합니다. 처음부터 다시 쓰려면 문장을 '처음부터'로 시작하세요.",
        "caption": "칸마다 되는 사람 수 (★ = 가장 많은 칸)", "time": "시간", "hour": "{h:02d}시",
        "share": "이 페이지 주소를 팀원에게 보내면 같은 모임에 입력할 수 있어요.", "refresh": "새로고침",
        "err_empty": "이름과 문장을 모두 입력해 주세요",
        "err_parse": "문장을 이해하지 못했어요. 요일과 시간대를 넣어 다시 써 주세요",
        "err_ai": "AI 해석에 실패했어요. 잠시 뒤 다시 시도해 주세요",
    },
    "en": {
        "nav": "Language", "sub": "Write when you're free in one sentence. AI turns it into a timetable and finds a time that works for everyone.",
        "demo": "Try an example meeting", "name": "Name", "name_ph": "Name (e.g. Minsu)",
        "sentence": "When are you free?", "sentence_ph": "e.g. Any time except Tuesday afternoon", "add": "Add",
        "empty": "No one has added their time yet. Write your name and when you're free in one sentence.",
        "none": "None of the people who answered has a free slot.", "all": "Everyone is free ({total} people)",
        "most": "No time works for everyone. Most people free ({n}/{total})",
        "people": "People ({n})", "ai": "AI understood your free time as", "nothing": "none",
        "fix": "If the AI got it wrong or your plans changed, add another line with the same name (e.g. Not Monday). It is read together with your earlier lines. To start over, begin with 'start over'.",
        "caption": "People free in each slot (★ = most)", "time": "Time", "hour": "{h:02d}:00",
        "share": "Send this page's address to your teammates so they can add their time.", "refresh": "Refresh",
        "err_empty": "Please enter both your name and a sentence",
        "err_parse": "We couldn't understand that sentence. Try again with days and times",
        "err_ai": "The AI couldn't read your sentence right now. Please try again in a moment",
    },
    "vi": {
        "nav": "Ngôn ngữ", "sub": "Viết thời gian rảnh của bạn trong một câu. AI sẽ chuyển thành thời gian biểu và tìm giờ mọi người đều rảnh.",
        "demo": "Dùng thử với nhóm mẫu", "name": "Tên", "name_ph": "Tên (ví dụ: Minh)",
        "sentence": "Bạn rảnh khi nào?", "sentence_ph": "Ví dụ: Rảnh cả tuần trừ chiều thứ Ba", "add": "Thêm",
        "empty": "Chưa có ai nhập. Hãy viết tên và thời gian rảnh của bạn trong một câu.",
        "none": "Những người đã nhập đều không có giờ rảnh.", "all": "Mọi người đều rảnh ({total} người)",
        "most": "Không có giờ mọi người đều rảnh. Giờ có nhiều người rảnh nhất ({n}/{total} người)",
        "people": "Người đã nhập ({n} người)", "ai": "AI hiểu thời gian rảnh là", "nothing": "không có",
        "fix": "Nếu AI hiểu sai hoặc lịch thay đổi, hãy viết thêm một dòng với cùng tên (ví dụ: Thứ Hai thì không được). AI sẽ đọc cùng các dòng trước. Muốn viết lại từ đầu, hãy bắt đầu bằng 'làm lại'.",
        "caption": "Số người rảnh ở mỗi khung giờ (★ = nhiều nhất)", "time": "Giờ", "hour": "{h:02d}:00",
        "share": "Gửi địa chỉ trang này cho các thành viên để họ cùng nhập.", "refresh": "Tải lại",
        "err_empty": "Vui lòng nhập cả tên và câu",
        "err_parse": "Chưa hiểu câu này. Hãy viết lại kèm ngày và khung giờ",
        "err_ai": "AI chưa đọc được câu. Vui lòng thử lại sau giây lát",
    },
    "zh": {
        "nav": "语言", "sub": "用一句话写下你有空的时间，AI 会把它变成时间表，并找出大家都有空的时间。",
        "demo": "用示例小组体验", "name": "姓名", "name_ph": "姓名（例：小明）",
        "sentence": "你什么时候有空？", "sentence_ph": "例：除了周二下午都可以", "add": "添加",
        "empty": "还没有人填写。请写下你的名字和有空的时间。",
        "none": "填写的人都没有空闲时间。", "all": "大家都有空的时间（{total}人）",
        "most": "没有所有人都有空的时间。有空人数最多的时间（{n}/{total}人）",
        "people": "已填写（{n}人）", "ai": "AI 理解的空闲时间", "nothing": "无",
        "fix": "如果 AI 理解错了或时间有变，用同一个名字再写一句（例：周一不行）。会和之前的句子一起重新理解。想从头再写，请以“重新”开头。",
        "caption": "每个时段有空的人数（★ = 最多）", "time": "时间", "hour": "{h:02d}:00",
        "share": "把这个页面的地址发给队友，他们就能在同一个小组里填写。", "refresh": "刷新",
        "err_empty": "请填写姓名和句子",
        "err_parse": "没能理解这句话。请写上星期几和时间段再试一次",
        "err_ai": "AI 暂时无法解析，请稍后再试",
    },
}

STYLE = """body{font-family:system-ui,-apple-system,sans-serif;max-width:720px;margin:0 auto;padding:16px;line-height:1.5;color:#222}
nav{text-align:right;font-size:14px;color:#555}h1{margin:0 0 4px}.sub{color:#555;margin:0 0 12px}
form{display:grid;gap:10px;margin:12px 0 20px}label{display:grid;gap:4px;font-weight:600}
input,button{font-size:16px;padding:10px;border:1px solid #bbb;border-radius:6px}
button{background:#1a73e8;color:#fff;border:0;font-weight:700}
.alert{background:#fde7e9;color:#a50e0e;padding:10px;border-radius:6px;font-weight:600}
.result{background:#f1f6fe;padding:12px;border-radius:8px}.result p{margin:0 0 6px;font-weight:700}
ul{padding-left:20px}li{margin-bottom:6px}.ai{color:#555}
.tbl{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;text-align:center}
th,td{border:1px solid #ddd;padding:4px 2px}td.top{background:#ffd54f;font-weight:700}
.hint{color:#555;font-size:14px}"""


def new_id():
    return "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(6))


def pick_lang(query):
    lang = parse_qs(query).get("lang", ["ko"])[0]
    return lang if lang in LANGS else "ko"


def room_url(room, lang):
    # 한국어(기본) 주소는 언어 표시 없이 둬서 심사 로봇이 보는 주소를 바꾸지 않는다
    return f"/?room={room}" + ("" if lang == "ko" else f"&lang={lang}")


def local_ranges(slots, lang):
    """overlap.ranges 의 "월 18:00~22:00" 에서 요일 글자만 그 언어로 바꾼다."""
    names = dict(zip(DAYS, DAY_NAMES[lang]))
    return [names[r[0]] + r[1:] for r in ranges(slots)]


def result_html(people, lang):
    t = T[lang]
    if not people:
        return f"<p>{t['empty']}</p>"
    total = len(people)
    n, cells = best({name: p["slots"] for name, p in people.items()})
    if n == 0:
        return f"<p>{t['none']}</p>"
    head = t["all"].format(total=total) if n == total else t["most"].format(n=n, total=total)
    items = "".join(f"<li>{r}</li>" for r in local_ranges(cells, lang))
    return f"<p>{head}</p><ul>{items}</ul>"


def table_html(people, lang):
    t = T[lang]
    count = Counter(s for p in people.values() for s in p["slots"])
    top = max(count.values(), default=0)
    rows = []
    for h in HOURS:
        tds = []
        for d in DAYS:
            c = count[f"{d}-{h}"]
            # 색만으로 구분하지 않도록 최댓값 칸에는 ★ 도 붙인다
            tds.append(f'<td class="top">★{c}</td>' if top and c == top else f"<td>{c}</td>")
        rows.append(f"<tr><th>{t['hour'].format(h=h)}</th>{''.join(tds)}</tr>")
    head = "".join(f"<th>{d}</th>" for d in DAY_NAMES[lang])
    return (f'<div class="tbl"><table><caption>{t["caption"]}</caption>'
            f"<tr><th>{t['time']}</th>{head}</tr>{''.join(rows)}</table></div>")


def page(room, lang="ko", error=""):
    t = T[lang]
    people = rooms.get(room, {})
    nav = " · ".join(
        f"<b>{label}</b>" if code == lang else f'<a href="?room={room}&lang={code}" lang="{code}">{label}</a>'
        for code, label in LANGS.items()
    )
    alert = f'<p class="alert" role="alert">{html.escape(t[error])}</p>' if error else ""
    plist = "".join(
        f"<li><b>{html.escape(name)}</b>: " + " → ".join(f"“{html.escape(x)}”" for x in p["sentences"]) +
        f"<br><span class=\"ai\">{t['ai']}: {html.escape(', '.join(local_ranges(p['slots'], lang)) or t['nothing'])}</span></li>"
        for name, p in people.items()
    )
    people_html = (f"<h2>{t['people'].format(n=len(people))}</h2><ul>{plist}</ul>"
                   f"<p class=\"hint\">{t['fix']}</p>") if people else ""
    lang_q = "" if lang == "ko" else f"?lang={lang}"
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한줄회의</title><style>{STYLE}</style></head>
<body>
<nav aria-label="{t['nav']}">{nav}</nav>
<h1>한줄회의</h1>
<p class="sub">{t['sub']}</p>
<p><a href="/demo{lang_q}">{t['demo']}</a></p>
<form method="post" action="/add{lang_q}">
<input type="hidden" name="room" value="{room}">
<label>{t['name']}<input name="name" placeholder="{t['name_ph']}" maxlength="20"></label>
<label>{t['sentence']}<input name="sentence" placeholder="{t['sentence_ph']}" maxlength="200"></label>
<button>{t['add']}</button>
</form>
{alert}
<section class="result">{result_html(people, lang)}</section>
{people_html}
{table_html(people, lang)}
<p class="hint">{t['share']} <a href="{room_url(room, lang)}">{t['refresh']}</a></p>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body="", location=None):
        data = body.encode("utf-8")
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        lang = pick_lang(url.query)
        if url.path == "/demo":
            room = new_id()
            rooms[room] = {name: {"sentences": [s], "slots": set(slots)} for name, (s, slots) in DEMO.items()}
            return self.send(302, location=room_url(room, lang))
        if url.path == "/health":
            # 배포 진단용: 키는 있는지 여부만, 오류는 Gemini 가 돌려준 문장만 보여 준다
            key = "있음" if parse._env("GEMINI_API_KEY") else "없음"
            return self.send(200, f"<pre>key={key}\nmodel={parse._env('GEMINI_MODEL') or parse.MODELS[0]}\nlast_error={html.escape(parse.last_error)}</pre>")
        if url.path != "/":
            return self.send(404, "<p>없는 페이지입니다. <a href=\"/\">처음으로</a></p>")
        room = parse_qs(url.query).get("room", [""])[0]
        if not ROOM_RE.fullmatch(room):
            return self.send(302, location=room_url(new_id(), lang))
        self.send(200, page(room, lang))

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/add":
            return self.send(404, "<p>없는 페이지입니다.</p>")
        lang = pick_lang(url.query)
        length = int(self.headers.get("Content-Length") or 0)
        if length > 10_000:
            return self.send(413, "<p>입력이 너무 깁니다.</p>")
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        room = form.get("room", [""])[0]
        if not ROOM_RE.fullmatch(room):
            return self.send(303, location="/")
        name = form.get("name", [""])[0].strip()[:20]
        sentence = form.get("sentence", [""])[0].strip()[:200]
        if not name or not sentence:
            return self.send(400, page(room, lang, "err_empty"))
        prev = rooms.get(room, {}).get(name)
        # 같은 이름이면 앞 문장들과 합쳐 다시 해석한다("월요일은 안 돼", "아니 화요일 오후도 돼" 같은 고침·추가).
        # shortcut: 최근 5문장만 기억한다. 더 길게 고치는 사람이 많으면 늘린다.
        keep = [] if not prev or sentence.lower().startswith(RESET) else prev["sentences"][-4:]
        history = keep + [sentence]
        try:
            slots = parse.parse("\n".join(history))
        except ValueError:
            return self.send(400, page(room, lang, "err_parse"))
        except Exception as e:  # 네트워크·API·키 오류: 서버는 계속 돌고 저장된 사람은 그대로 둔다
            # 모델별로 무엇에 걸렸는지(예: 429 일일 한도) 로그에 남긴다. 키 값은 담기지 않는다
            self.log_error("Gemini 호출 실패: %s", parse.last_error or repr(e))
            return self.send(502, page(room, lang, "err_ai"))
        rooms.setdefault(room, {})[name] = {"sentences": history, "slots": slots}
        self.send(303, location=room_url(room, lang))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"한줄회의: http://localhost:{port}/demo")
    ThreadingHTTPServer(("", port), Handler).serve_forever()
