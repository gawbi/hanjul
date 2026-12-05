# AGENTS.md — 한줄회의에서 일하는 에이전트가 지킬 것

기준 문서는 `PRD.md` 하나다. 매 반복마다 PRD를 다시 읽고 Agent Operating Rules를 따른다. 이 파일은 PRD에 없는 금지 사항과 확인 방법만 적는다.

## 절대 하지 않는 것

- Gemini 응답을 가짜로 만들어 완료 기준을 통과시키지 않는다. 키가 없으면 그 태스크는 BLOCKED로 남긴다.
- `GEMINI_API_KEY` 값을 출력하거나 `.env` 밖의 파일, 커밋, 로그에 쓰지 않는다. `.env`는 커밋하지 않는다.
- README, `docs/index.html`, 발표 문서에 숫자를 지어내지 않는다. 측정하지 않은 값은 `측정 예정`이나 `[TODO]`로 둔다.
- `<select>`, `<script>`, 파일 업로드, `target="_blank"`, 로그인을 화면에 넣지 않는다(심사 로봇이 다루지 못함).
- `main`에 푸시하면 Render가 바로 다시 배포한다. 검사를 통과하지 않은 코드는 푸시하지 않는다.

## 바꾸면 안 되는 화면 문구

심사 로봇은 placeholder와 버튼 글자로 화면을 찾는다. 아래 글자를 바꾸면 제출한 3단계가 깨진다.

- 링크 `예시 모임으로 체험하기` (`href="/demo"`)
- 입력 칸 placeholder `이름 (예: 민수)`, `예: 화요일 오후 빼고 다 돼`
- 버튼 `추가`
- 결과 문구 `모두 되는 시간 (N명)`
- 한국어(기본) 화면의 주소: 방 `/?room=<id>`, 예시 `/demo`, 폼 `/add`. 다른 언어만 `lang=en|vi|zh` 를 붙인다.

언어 선택은 `<nav>` 의 링크다(`<select>` 금지). 새 문구는 `server.py` 의 `T` 네 언어에 모두 넣는다. 지금 언어는 링크가 아닌 `<b>` 로 둬서 인터랙티브 요소 수를 10개 이하로 유지한다.

## 확인 방법

- 계산 코드: `python3 test_overlap.py` 가 `OK`
- Gemini 호출의 재시도·캐시: `python3 test_parse.py` 가 `OK` (urlopen 을 바꿔 끼운 동작 검사이고, 해석 정확도나 PRD 완료 기준 판정에는 쓰지 않는다)
- 심사 로봇 3단계: `.claude/skills/robot-check/robot_check.sh <주소>` 가 `OK`
  - 로컬: `python3 server.py` 를 띄우고 `http://localhost:8000`
  - 배포본: Render 주소
  - 2·3단계는 Gemini를 부르므로 키가 있어야 통과한다.
