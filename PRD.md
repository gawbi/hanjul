# PRD — 한줄회의

> 이 파일은 에이전트가 매 반복마다 다시 읽는 유일한 기준 문서입니다.
> 이중 중괄호로 표시된 빈칸을 모두 채워야 `ralph.sh` 가 실행됩니다.

## Problem (한 문장)
대학생 팀플 조와 소규모 팀이 회의 시간을 정할 때마다, 팀원 각자가 when2meet 시간표 칸을 하나씩 칠하거나 카톡으로 되는 시간을 주고받으며 사람이 직접 겹치는 시간을 찾아야 한다.

근거(README 에 출처와 함께 그대로 옮긴다. 숫자를 바꾸거나 새로 만들지 않는다):
- Calendly, State of Scheduling (2023): 미국·영국 직장인 1,241명 중 89%가 회의 일정 잡는 데 주당 최대 4시간을 쓴다.
- 대학내일: 팀플의 어려움으로 "모임 시간 정하기"를 꼽은 비율 28% (고학년 33%).
- Doodle (2022): 월 사용자 3,000만 명 이상.
- 자연어로 가능 시간을 받는 도구는 이미 있다(ScheduLegend, OkDates 등). "AI 입력 도구가 없다"고 쓰지 않는다.

## User & Core Feature
- 사용자: 회의 시간을 잡아야 하는 3\~6명 팀(대학생 팀플 조, 동아리, 소규모 팀)
- 핵심 기능 1개: 팀원마다 이름과 한국어 문장 하나("화요일 오후 빼고 다 돼")를 넣으면, 모두 되는 시간이 글자와 주간 시간표로 나온다.
- 형태: Python 표준 라이브러리 웹 서버 하나(`server.py`)가 HTML 을 직접 그려 주는 웹페이지. 문장 해석만 Gemini API 가 하고, 겹치는 시간 계산은 `overlap.py` 의 일반 코드가 한다.

## Team Roles
| 역할 | 담당 | 하는 일 |
|------|------|---------|
| PRD 작성 | {{이름}} | 태스크와 완료 기준을 쓰고 고친다 |
| 검증 | {{이름}} | 20분 점검 때 결과를 직접 실행해 확인한다 |
| 랄프 관리 | {{이름}} | 루프 실행·재실행, 로그 확인 |
| 영상·발표 | {{이름}} | 데모 영상과 1분 피칭 준비 |

## Tech Constraints
- Python 3.12 표준 라이브러리만 쓴다. `pip install` 없음. 페이지에 자바스크립트 없음(폼 제출 → 서버가 결과 페이지를 그림).
- Gemini 는 `urllib` 로 REST 를 호출한다: `POST https://generativelanguage.googleapis.com/v1beta/models/<모델>:generateContent`, 헤더 `x-goog-api-key`, `generationConfig` 에 `responseMimeType: application/json`, `temperature: 0`, 타임아웃 20초.
- 키는 환경 변수 `GEMINI_API_KEY` 를 먼저 보고, 없으면 `.env` 에서 읽는다. 모델 이름은 `GEMINI_MODEL`(기본값 `gemini-2.5-flash`). 모델이 404 이면 `GET /v1beta/models` 로 목록을 보고 가장 최신 flash 모델을 `.env` 에 적는다.
- API 키는 코드에 쓰지 않고 `.env` 에 두며 `.env` 는 커밋하지 않는다. 키는 서버에서만 쓰고 브라우저로 보내지 않는다.
- 서버 포트는 환경 변수 `PORT`(기본 8000). 방 데이터는 서버 메모리의 dict 에만 둔다(재시작하면 사라짐. 코드에 `shortcut:` 주석으로 남긴다).

### 시간표와 데이터 형식 (모든 파일이 이 정의를 따른다)
- 요일: `월 화 수 목 금 토 일`. 시간: 09시\~22시, 1시간 칸 13개(시작 시각 9\~21).
- 칸 하나는 문자열 `"화-14"`(화요일 14:00\~15:00). 한 사람의 가능 시간은 이 문자열의 `set`.
- Gemini 가 돌려주는 JSON:
  `{"understood": true, "free": [{"days": ["월","수"], "start": 9, "end": 12}], "busy": [{"days": ["화"], "start": 12, "end": 18}]}`
- 계산 규칙(코드가 한다): `free` 가 비어 있으면 전체 칸에서 시작하고, 아니면 `free` 칸에서 시작한다. 거기서 `busy` 칸을 뺀다.
- 프롬프트에 넣을 시간 말 정의: 오전 9\~12, 점심 12\~13, 오후 12\~18, 저녁 18\~22, 밤 20\~22, 평일 월\~금, 주말 토·일. 가능 시간과 무관한 문장이면 `understood: false`.
- Gemini 출력은 믿지 않고 검증한다: 요일이 7개 중 하나, `9 <= start < end <= 22` 인 정수. 어기면 `ValueError`.

### 심사 로봇 제약 (화면을 만들 때 반드시 지킨다)
- 로봇은 `<a>`·`<button>` 클릭과 `placeholder` 가 있는 `<input>` 입력만 한다. `<select>`, 파일 업로드, 새 탭(`target=_blank`), 로그인은 쓰지 않는다.
- 핵심 흐름은 3단계: 이름 입력 → 문장 입력 → "추가" 버튼. 결과는 같은 탭에 글자로 보인다.
- 페이지의 `a`·`button`·`input` 은 모두 합쳐 10개 이하. 시간표 칸은 클릭할 수 없는 `<td>` 로 그린다.
- 이름·문장 등 사용자 입력은 화면에 넣을 때 `html.escape` 한다.

## Agent Operating Rules (Ralph Loop)
- Complete **exactly ONE unchecked task** per iteration (the lowest-numbered `[ ]`).
- Read `AGENTS.md` (if present) and follow any project-specific guardrails in it.
- Verify the task against its **Done when** criteria by running concrete checks before marking it complete.
- **If verification fails**: fix the issue and re-verify. If you still cannot satisfy **Done when**, do **NOT** mark `[x]` and do **NOT** commit — leave it `[ ]`, append `TASK <n> BLOCKED — <short reason>` to `progress.txt`, and stop.
- **If verification passes**: mark the task `[x]` in `PRD.md`, **append** a line to `progress.txt` (`TASK <n> DONE — <one-line summary>`, never delete history), and commit the task's code changes **together with `PRD.md` and `progress.txt`** in a single commit (`feat: task <n> — <summary>`).
- Do NOT start the next task in the same iteration. Stop after one.

## Tasks
<!-- 태스크 하나 = 에이전트가 10분 안에 끝낼 수 있는 크기. 완료 기준은 실행 가능한 명령과 기대 출력으로 작성. -->
- [x] 1. Create `TEAM.md` containing the project name, the one-sentence problem, and the team
      roles table copied from this PRD.
      **Done when:** `test -f TEAM.md && grep -q "PRD 작성" TEAM.md && grep -q "랄프 관리" TEAM.md` exits 0.
- [x] 2. Create `overlap.py` (pure functions, no network) and `test_overlap.py` (plain `assert`s, prints `OK`).
      Also create `.gitignore` containing the line `.env`, and `.env.example` with `GEMINI_API_KEY=` and `GEMINI_MODEL=gemini-2.5-flash`.
      Functions:
      `to_slots(free, busy) -> set[str]` (위 계산 규칙과 검증. 잘못된 값이면 `ValueError`),
      `best(people: dict[str, set[str]]) -> tuple[int, set[str]]` (동시에 되는 사람 수의 최댓값 n 과 그 칸들. 사람이 없으면 `(0, set())`),
      `ranges(slots) -> list[str]` (요일 순·시간 순으로 이어진 칸을 합쳐 `"수 18:00~20:00"` 형식으로).
      **Done when:** `python3 test_overlap.py` prints `OK`, `grep -qx ".env" .gitignore` exits 0, and this prints `OK`:
      ```
      python3 -c "
      from overlap import to_slots, best, ranges
      a = to_slots([], [{'days':['화'],'start':12,'end':18}])
      assert len(a) == 85 and '화-14' not in a and '화-18' in a
      b = to_slots([{'days':['월','화','수','목','금'],'start':18,'end':22}], [{'days':['수'],'start':9,'end':22}])
      assert len(b) == 16
      assert best({'A': a, 'B': b}) == (2, b)
      assert best({'A': {'월-9'}, 'B': {'화-9'}})[0] == 1
      assert ranges({'수-18','수-19','금-9'}) == ['수 18:00~20:00', '금 09:00~10:00']
      try: to_slots([{'days':['월'],'start':8,'end':30}], []); raise SystemExit('no ValueError')
      except ValueError: pass
      print('OK')"
      ```
- [ ] 3. Create `parse.py`: `parse(sentence: str) -> set[str]` calls Gemini (Tech Constraints 의 호출 방식·프롬프트 정의),
      then returns `overlap.to_slots(free, busy)`. `understood` 가 false 이거나 응답이 형식에 안 맞으면 `ValueError`.
      CLI: `python3 parse.py "<문장>"` prints the slots as a sorted JSON list; on `ValueError` prints the reason to stderr and exits 1.
      키가 없으면 이 태스크는 BLOCKED 로 남긴다(가짜 응답으로 통과시키지 않는다).
      **Done when:** both commands exit 0:
      ```
      python3 parse.py "화요일 오후 빼고 다 돼" | python3 -c "import json,sys; s=set(json.load(sys.stdin)); assert '화-14' not in s and '화-10' in s and '월-14' in s and '일-21' in s; print('OK')"
      python3 parse.py "평일 저녁만 되는데 수요일은 안 돼" | python3 -c "import json,sys; s=set(json.load(sys.stdin)); assert s == {d+'-'+str(h) for d in '월화목금' for h in range(18,22)}; print('OK')"
      ```
      and `python3 parse.py "오늘 점심 뭐 먹지"` exits 1.
- [ ] 4. Create `server.py` (`http.server`, port from `PORT`, default 8000). `GET /` without `room` → 302 to `/?room=<random 6 lowercase letters/digits>`.
      `GET /?room=<id>` (id 는 `[a-z0-9]{1,16}` 만 허용, 아니면 새 방으로 302) → HTML page (`lang="ko"`, UTF-8, 휴대폰에서도 보이게 viewport 메타):
      제목 "한줄회의", `<form method="post" action="/add">` with hidden `room`, `<input name="name" placeholder="이름 (예: 민수)">`,
      `<input name="sentence" placeholder="예: 화요일 오후 빼고 다 돼">`, `<button>추가</button>`, and `<a href="?room=<id>">새로고침</a>`.
      입력에는 `<label>` 을 붙이고 `maxlength`(이름 20, 문장 200)를 건다.
      **Done when:** this prints `OK`:
      ```
      PORT=8765 python3 server.py & P=$!; sleep 1; H=$(curl -sL localhost:8765/); C=$(curl -s -o /dev/null -w "%{http_code}" localhost:8765/); kill $P
      [ "$C" = 302 ] && echo "$H" | grep -q 'placeholder="이름' && echo "$H" | grep -q 'placeholder="예: 화요일' && echo "$H" | grep -q '<button' && ! echo "$H" | grep -qE '<select|<script|_blank' && echo OK
      ```
- [ ] 5. `POST /add` (form fields `room`, `name`, `sentence`): `parse.parse(sentence)` → store `rooms[room][name] = {"sentence", "slots"}` (같은 이름이면 덮어쓴다) → 303 to `/?room=<id>`.
      The room page now also shows: (a) 사람 목록 — 이름, 쓴 문장, AI 가 해석한 가능 시간(`ranges`) 한 줄씩;
      (b) 결과 문단 — 모든 사람이 되는 칸이 있으면 `모두 되는 시간 (N명)` 과 `ranges` 목록, 없으면 `모두 되는 시간이 없습니다. 가장 많이 되는 시간 (n/N명)` 과 그 `ranges`;
      (c) 요일×시간 `<table>` — 칸마다 되는 사람 수를 숫자로 쓰고, 최댓값 칸은 배경색과 `★` 로 표시(색만으로 구분하지 않는다). 칸은 클릭 불가.
      모든 사용자 입력은 `html.escape`.
      **Done when:** this prints `OK`:
      ```
      PORT=8765 python3 server.py & P=$!; sleep 1
      curl -s -o /dev/null -d room=t1 --data-urlencode "name=민수" --data-urlencode "sentence=화요일 오후 빼고 다 돼" localhost:8765/add
      curl -s -o /dev/null -d room=t1 --data-urlencode "name=지은" --data-urlencode "sentence=화요일이랑 수요일 저녁만 돼" localhost:8765/add
      curl -s -o /dev/null -d room=t1 --data-urlencode "name=<b>x" --data-urlencode "sentence=저녁만 돼" localhost:8765/add
      H=$(curl -s "localhost:8765/?room=t1"); kill $P
      echo "$H" | grep -q "모두 되는 시간 (3명)" && echo "$H" | grep -q "화 18:00~22:00" && echo "$H" | grep -q "수 18:00~22:00" && echo "$H" | grep -q "민수" && echo "$H" | grep -q "&lt;b&gt;x" && ! echo "$H" | grep -q "<b>x" && echo OK
      ```
- [ ] 6. Error handling and demo room. `POST /add` 에서: 이름이나 문장이 비었으면 Gemini 를 부르지 않고 방 페이지를 상태 400 으로 다시 그리며 `이름과 문장을 모두 입력해 주세요` 를 보여 준다.
      `parse` 가 `ValueError` 면 `문장을 이해하지 못했어요. 요일과 시간대를 넣어 다시 써 주세요` (400), 네트워크·API 오류면 `AI 해석에 실패했어요. 잠시 뒤 다시 시도해 주세요` (502). 어떤 경우에도 서버는 죽지 않고, 이미 저장된 사람은 그대로 남는다. 오류 문구는 `role="alert"`.
      `GET /demo` → 새 방을 만들고 예시 3명(문장과 `to_slots` 로 미리 계산한 칸, Gemini 호출 없음)을 넣은 뒤 그 방으로 302:
      서연 "화요일 오후 빼고 다 돼", 준호 "평일 저녁만 되는데 수요일은 안 돼", 하늘 "월요일이랑 목요일은 하루 종일 가능".
      방 페이지 폼 위에 `<a href="/demo">예시 모임으로 체험하기</a>` 를 둔다(심사 로봇 1단계).
      **Done when:** this prints `OK`:
      ```
      PORT=8765 python3 server.py & P=$!; sleep 1
      E=$(curl -s -w "%{http_code}" -d room=t2 --data-urlencode "name=" --data-urlencode "sentence=" localhost:8765/add)
      U=$(curl -s -w "%{http_code}" -d room=t2 --data-urlencode "name=가" --data-urlencode "sentence=오늘 점심 뭐 먹지" localhost:8765/add)
      D=$(curl -sL localhost:8765/demo); A=$(curl -s -o /dev/null -w "%{http_code}" localhost:8765/); kill $P
      echo "$E" | grep -q "모두 입력" && echo "$E" | grep -q "400$" && echo "$U" | grep -q "이해하지 못했어요" && echo "$D" | grep -q "모두 되는 시간 (3명)" && echo "$D" | grep -q "월 18:00~22:00" && echo "$D" | grep -q "목 18:00~22:00" && [ "$(echo "$D" | grep -oE '<(a|button|input)[ >]' | wc -l)" -le 10 ] && [ "$A" = 302 ] && echo "$D" | grep -q 'href="/demo"' && echo OK
      ```
- [ ] 7. Write `README.md` with how to run the project and a short feature description: 맨 위에 대상 사용자 한 줄, 실행 방법(`.env` 만들기 → `python3 server.py` → 브라우저에서 `http://localhost:8000/demo`),
      구조("AI 는 문장 해석만, 겹치는 시간 계산은 `overlap.py`"), Problem 의 근거 통계와 출처, 한계(1시간 단위·09~22시·주 단위, 방 데이터는 메모리에만 있음, 로그인 없음).
      측정값(입력 시간 비교 등)은 `측정 예정` 으로 비워 두고 숫자를 지어내지 않는다.
      **Done when:** `test -f README.md && grep -qE "실행|Run|Usage" README.md` exits 0 and the documented run command succeeds from a clean state.
- [ ] 8. 언어 선택(한국어 · English · Tiếng Việt · 中文, 유학생 출신국 1·2위 베트남·중국 + 영어). 방 페이지 맨 위 `<nav>` 에 언어 링크를 둔다:
      지금 언어는 `<b>`, 나머지는 `<a href="?room=<id>&lang=<code>">`(`<select>` 는 로봇이 못 쓰므로 링크로). `lang` 쿼리(없거나 모르는 값이면 `ko`)에 따라
      화면 문구·요일 이름·`<html lang>` 이 바뀌고, `/demo?lang=x` 와 `POST /add?lang=x` 의 리다이렉트·폼 action 은 `lang` 을 유지한다.
      한국어 화면의 문구와 주소(`/?room=<id>`, `/demo`, `/add`)는 바꾸지 않는다. `parse.py` 프롬프트는 한국어가 아닌 문장도 받고 `days` 는 한국어 글자로 낸다.
      **Done when:** this prints `OK`:
      ```
      PORT=8765 python3 server.py & P=$!; sleep 1
      L=$(curl -s -o /dev/null -w "%{redirect_url}" "localhost:8765/demo?lang=vi"); V=$(curl -s "$L"); K=$(curl -sL localhost:8765/demo)
      X=$(curl -s -o /dev/null -w "%{redirect_url}" "localhost:8765/demo?lang=xx"); Z=$(curl -s -d room=t3 -d name= -d sentence= "localhost:8765/add?lang=zh"); kill $P
      echo "$L" | grep -q 'lang=vi$' && echo "$V" | grep -q '<html lang="vi"' && echo "$V" | grep -q 'T2 18:00~22:00' && echo "$V" | grep -q 'action="/add?lang=vi"' && echo "$K" | grep -q '<b>한국어</b>' && echo "$K" | grep -q '&lang=en"' && echo "$K" | grep -q 'action="/add"' && echo "$K" | grep -q 'placeholder="예: 화요일' && ! echo "$K$V" | grep -q '<select' && ! echo "$X" | grep -q 'lang=' && echo "$Z" | grep -q '请填写' && [ "$(echo "$V" | grep -oE '<(a|button|input)[ >]' | wc -l)" -le 10 ] && grep -q '한국어가 아니어도' parse.py && echo OK
      ```
- [ ] 9. 이어서 고치기. 같은 이름으로 다시 쓰면 덮어쓰지 않고 그 사람의 앞 문장들(최근 4개)과 새 문장을 줄바꿈으로 이어 `parse.parse` 에 넣는다.
      새 문장이 `처음부터`·`start over`·`làm lại`·`重新` 로 시작하면 앞 문장을 버린다. 해석이 실패하면 저장된 문장과 칸은 그대로 둔다.
      사람 목록에는 문장들을 `“앞 문장” → “새 문장”` 으로 보여 준다. `parse.py` 프롬프트는 여러 줄을 위에서부터 적용한다.
      키가 없으면 BLOCKED 로 남긴다(가짜 응답으로 통과시키지 않는다).
      **Done when:** this prints `OK`:
      ```
      printf '화요일 오후 빼고 다 돼\n월요일은 안 돼' | xargs -0 python3 parse.py | python3 -c "import json,sys; s=set(json.load(sys.stdin)); assert not any(x.startswith('월-') for x in s) and '화-14' not in s and '화-10' in s and '수-15' in s; print('OK')"
      ```

## Definition of Done
`/demo` 를 열어 이름과 "화요일 오후 빼고 다 돼" 한 줄을 넣고 "추가"를 누르면, 예시 3명과 나까지 네 명이 모두 되는 시간이 글자와 시간표로 화면에 나온다.
