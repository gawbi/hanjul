#!/usr/bin/env bash
# 심사 로봇이 따라갈 3단계를 curl로 재현한다. 사용법: robot_check.sh <서비스 주소>
set -u
B=${1:?사용법: robot_check.sh http://localhost:8000}
B=${B%/}
fail() { echo "FAIL: $*"; exit 1; }
C="curl -s --max-time 90"   # Render 무료 플랜이 깨어나는 시간까지 기다린다

RESP=$(mktemp); trap 'rm -f "$RESP"' EXIT
add() {  # add <room> <name> <sentence> → 응답 시간(초). 응답 본문은 $RESP 에 남긴다(오류 문구는 여기에만 나옴)
  $C -o "$RESP" -w '%{time_total}' -d "room=$1" --data-urlencode "name=$2" --data-urlencode "sentence=$3" "$B/add"
}
check_add_error() {
  grep -q "AI 해석에 실패" "$RESP" && fail "$1: Gemini 호출 실패 (키나 모델 확인)"
  grep -q "이해하지 못했어요" "$RESP" && fail "$1: Gemini가 문장을 이해하지 못함"
  return 0
}

# 1단계: 첫 화면과 예시 방
FIRST=$($C -L "$B/") || fail "첫 화면에 접속하지 못함"
echo "$FIRST" | grep -q 'href="/demo"' || fail "첫 화면에 '예시 모임으로 체험하기' 링크가 없음"
LOC=$($C -o /dev/null -w '%{redirect_url}' "$B/demo")
ROOM=${LOC##*room=}
[ -n "$ROOM" ] && [ "$ROOM" != "$LOC" ] || fail "/demo 가 예시 방으로 보내지 않음"
P=$($C "$B/?room=$ROOM")
for s in 'placeholder="이름 (예: 민수)"' 'placeholder="예: 화요일 오후 빼고 다 돼"' '<button>추가</button>' '모두 되는 시간 (3명)'; do
  echo "$P" | grep -qF "$s" || fail "예시 방에 없음: $s"
done
echo "$P" | grep -qiE '<select|<script|target="_blank"|type="file"|contenteditable' && fail "로봇이 다루지 못하는 요소가 있음"
N=$(echo "$P" | grep -oE '<(a|button|input|textarea)[ >]' | wc -l)
[ "$N" -le 60 ] || fail "인터랙티브 요소가 60개를 넘음 ($N개)"
echo "1단계 통과: 예시 방 $ROOM, 인터랙티브 요소 ${N}개"

# 2단계: 민준 추가
T=$(add "$ROOM" "민준" "화요일 오후 빼고 다 돼")
check_add_error "2단계"
P=$($C "$B/?room=$ROOM")
for s in "모두 되는 시간 (4명)" "<li>월 18:00~22:00</li>" "<li>목 18:00~22:00</li>"; do
  echo "$P" | grep -qF "$s" || fail "2단계 결과에 없음: $s"
done
echo "2단계 통과 (${T}초)"

# 3단계: 같은 이름으로 고치기
T=$(add "$ROOM" "민준" "월요일은 안 돼")
check_add_error "3단계"
P=$($C "$B/?room=$ROOM")
echo "$P" | grep -qF "모두 되는 시간 (4명)" && echo "$P" | grep -qF "<li>목 18:00~22:00</li>" || fail "3단계: 모두 되는 시간이 목 18:00~22:00 이 아님"
echo "$P" | grep -qF "<li>월 18:00~22:00</li>" && fail "3단계: 고친 뒤에도 월요일이 남아 있음"
[ "$(echo "$P" | grep -c '<b>민준</b>')" -eq 1 ] || fail "3단계: 민준이 덮어쓰이지 않고 중복됨"
echo "3단계 통과 (${T}초)"
echo OK
