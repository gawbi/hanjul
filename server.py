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

STYLE = """body{font-family:system-ui,-apple-system,sans-serif;max-width:720px;margin:0 auto;padding:16px;line-height:1.5;color:#222}
h1{margin:0 0 4px}.sub{color:#555;margin:0 0 12px}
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


def result_html(people):
    if not people:
        return "<p>아직 아무도 입력하지 않았어요. 이름과 가능한 시간을 한 문장으로 써 보세요.</p>"
    total = len(people)
    n, cells = best({name: p["slots"] for name, p in people.items()})
    if n == 0:
        return "<p>입력한 사람 모두 되는 시간이 없습니다.</p>"
    if n == total:
        head = f"모두 되는 시간 ({total}명)"
    else:
        head = f"모두 되는 시간이 없습니다. 가장 많이 되는 시간 ({n}/{total}명)"
    items = "".join(f"<li>{r}</li>" for r in ranges(cells))
    return f"<p>{head}</p><ul>{items}</ul>"


def table_html(people):
    count = Counter(s for p in people.values() for s in p["slots"])
    top = max(count.values(), default=0)
    rows = []
    for h in HOURS:
        tds = []
        for d in DAYS:
            c = count[f"{d}-{h}"]
            # 색만으로 구분하지 않도록 최댓값 칸에는 ★ 도 붙인다
            tds.append(f'<td class="top">★{c}</td>' if top and c == top else f"<td>{c}</td>")
        rows.append(f"<tr><th>{h:02d}시</th>{''.join(tds)}</tr>")
    head = "".join(f"<th>{d}</th>" for d in DAYS)
    return (f'<div class="tbl"><table><caption>칸마다 되는 사람 수 (★ = 가장 많은 칸)</caption>'
            f"<tr><th>시간</th>{head}</tr>{''.join(rows)}</table></div>")


def page(room, error=""):
    people = rooms.get(room, {})
    alert = f'<p class="alert" role="alert">{html.escape(error)}</p>' if error else ""
    plist = "".join(
        f"<li><b>{html.escape(name)}</b>: “{html.escape(p['sentence'])}”"
        f"<br><span class=\"ai\">AI가 이해한 가능 시간: {html.escape(', '.join(ranges(p['slots'])) or '없음')}</span></li>"
        for name, p in people.items()
    )
    people_html = (f"<h2>입력한 사람 ({len(people)}명)</h2><ul>{plist}</ul>"
                   "<p class=\"hint\">해석이 틀렸으면 같은 이름으로 다시 쓰면 고쳐집니다.</p>") if people else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한줄회의</title><style>{STYLE}</style></head>
<body>
<h1>한줄회의</h1>
<p class="sub">가능한 시간을 문장 하나로 쓰면 AI가 시간표로 바꾸고, 모두 되는 시간을 찾아 줍니다.</p>
<p><a href="/demo">예시 모임으로 체험하기</a></p>
<form method="post" action="/add">
<input type="hidden" name="room" value="{room}">
<label>이름<input name="name" placeholder="이름 (예: 민수)" maxlength="20"></label>
<label>가능한 시간<input name="sentence" placeholder="예: 화요일 오후 빼고 다 돼" maxlength="200"></label>
<button>추가</button>
</form>
{alert}
<section class="result">{result_html(people)}</section>
{people_html}
{table_html(people)}
<p class="hint">이 페이지 주소를 팀원에게 보내면 같은 모임에 입력할 수 있어요. <a href="?room={room}">새로고침</a></p>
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
        if url.path == "/demo":
            room = new_id()
            rooms[room] = {name: {"sentence": s, "slots": set(slots)} for name, (s, slots) in DEMO.items()}
            return self.send(302, location=f"/?room={room}")
        if url.path != "/":
            return self.send(404, "<p>없는 페이지입니다. <a href=\"/\">처음으로</a></p>")
        room = parse_qs(url.query).get("room", [""])[0]
        if not ROOM_RE.fullmatch(room):
            return self.send(302, location=f"/?room={new_id()}")
        self.send(200, page(room))

    def do_POST(self):
        if urlparse(self.path).path != "/add":
            return self.send(404, "<p>없는 페이지입니다.</p>")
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
            return self.send(400, page(room, "이름과 문장을 모두 입력해 주세요"))
        try:
            slots = parse.parse(sentence)
        except ValueError:
            return self.send(400, page(room, "문장을 이해하지 못했어요. 요일과 시간대를 넣어 다시 써 주세요"))
        except Exception as e:  # 네트워크·API·키 오류: 서버는 계속 돌고 저장된 사람은 그대로 둔다
            self.log_error("Gemini 호출 실패: %r", e)
            return self.send(502, page(room, "AI 해석에 실패했어요. 잠시 뒤 다시 시도해 주세요"))
        rooms.setdefault(room, {})[name] = {"sentence": sentence, "slots": slots}
        self.send(303, location=f"/?room={room}")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"한줄회의: http://localhost:{port}/demo")
    ThreadingHTTPServer(("", port), Handler).serve_forever()
