---
name: robot-check
description: 한줄회의 서비스(로컬 또는 Render 배포본)를 대회 심사 로봇처럼 검사한다. 예시 방 열기 → 이름·문장 추가 → 같은 이름으로 고치기 3단계와 화면 제약(placeholder, 요소 수, 금지 요소)을 curl로 확인하고 단계별 응답 시간을 잰다. 화면이나 해석 코드를 바꾼 뒤, 배포한 뒤, 제출 직전에 쓴다.
---

# robot-check

대회 심사 로봇은 서비스 주소를 브라우저로 열고 제출한 3단계를 그대로 따라간다. 로봇은 `a`·`button` 클릭과 placeholder가 있는 입력만 할 수 있고, 전체 3분 안에 끝나야 한다. 이 스킬은 같은 흐름을 curl로 재현한다.

## 실행

```bash
.claude/skills/robot-check/robot_check.sh http://localhost:8000      # 로컬 (python3 server.py 를 먼저 띄움)
.claude/skills/robot-check/robot_check.sh https://<render 주소>       # 배포본
```

마지막 줄이 `OK`면 통과다. `FAIL:` 로 시작하는 줄은 어느 단계에서 무엇이 틀렸는지 알려 준다.

## 결과 읽기

- 1단계(화면 제약)는 키 없이도 통과해야 한다.
- 2·3단계는 Gemini를 부른다. 키가 없으면 `AI 해석에 실패했어요`가 보이며 실패한다. 이건 코드 버그가 아니라 키 문제다.
- 단계마다 걸린 초를 출력한다. Render 무료 플랜은 잠들어 있으면 첫 요청에 1분 가까이 걸릴 수 있다. 심사 직전에 한 번 돌려 깨워 둔다.
- 3단계 문장의 Gemini 해석이 흔들리면 같은 명령을 여러 번 돌려 매번 OK인지 본다.
