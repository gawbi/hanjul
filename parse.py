"""가능한 시간 문장 하나(한국어 기본, 영어·베트남어·중국어도) → 가능한 칸 set. 해석만 Gemini 가 하고 계산은 overlap.to_slots 가 한다."""
import functools
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from overlap import to_slots

# 예시 문장은 PRD 완료 기준의 문장과 일부러 다르게 둔다(테스트 문장을 외워서 통과하지 않도록).
PROMPT = """너는 문장에서 한 주의 가능한 시간을 뽑아 JSON 하나만 출력한다.
형식: {"understood": true 또는 false, "free": [구간...], "busy": [구간...]}
구간: {"days": ["월","화","수","목","금","토","일" 중 고른 목록], "start": 정수, "end": 정수}
- start, end 는 9~22 사이의 정수 시각이고 start < end 이다. end 시각 자체는 포함하지 않는다.
- free: "~만 돼", "~ 가능"처럼 가능한 시간을 한정할 때만 쓴다. "다 돼", "~ 빼고 다 돼"처럼 한정하지 않으면 빈 목록.
- busy: "~ 빼고", "~는 안 돼", "~ 수업 있어"처럼 안 되는 시간.
- 시간 말: 오전 9~12, 점심 12~13, 오후 12~18, 저녁 18~22, 밤 20~22, 하루 종일 9~22, 평일 월~금, 주말 토·일.
- 숫자 시각은 24시간제로 바꾼다. 시간표가 9~22시라서 1~8시는 오후로 본다(4시 = 16, 저녁 7시 = 19, 3시까지 = end 15). 22시 후는 22로 자른다.
- 문장은 한국어가 아니어도 된다(영어, 베트남어, 중국어 등). 같은 규칙으로 해석하고 days 는 항상 위의 한국어 요일 글자로 쓴다.
- 문장이 여러 줄이면 한 사람이 차례로 쓴 것이다. 위 줄부터 적용하고, 아래 줄이 위 줄을 고치거나 더한다. 맨 마지막 결과 하나만 출력한다.
- 가능한 시간과 관련 없는 문장이면 {"understood": false, "free": [], "busy": []}.
예시:
"목요일 오전 빼고 다 가능" → {"understood": true, "free": [], "busy": [{"days": ["목"], "start": 9, "end": 12}]}
"주말만 되는데 일요일 저녁은 안 돼" → {"understood": true, "free": [{"days": ["토","일"], "start": 9, "end": 22}], "busy": [{"days": ["일"], "start": 18, "end": 22}]}
"Free on weekdays after 4, but not Friday" → {"understood": true, "free": [{"days": ["월","화","수","목","금"], "start": 16, "end": 22}], "busy": [{"days": ["금"], "start": 9, "end": 22}]}
"화요일 오후 빼고 다 돼(줄바꿈)아니 화요일 오후도 돼(줄바꿈)금요일은 안 돼" → {"understood": true, "free": [], "busy": [{"days": ["금"], "start": 9, "end": 22}]}
"오후 2시부터 5시까지만 돼" → {"understood": true, "free": [{"days": ["월","화","수","목","금","토","일"], "start": 14, "end": 17}], "busy": []}
"과제 언제까지야?" → {"understood": false, "free": [], "busy": []}
문장: """


def _env(name, default=None):
    """환경 변수를 먼저 보고, 없으면 같은 폴더의 .env 에서 읽는다."""
    if os.environ.get(name):
        return os.environ[name]
    env = Path(__file__).with_name(".env")
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip()
    return default


# 앞 모델이 없거나(404) 한도 초과(429)·과부하(5xx)·시간 초과면 차례로 시도할 모델.
# 무료 한도는 모델마다 따로 센다(2026-12 기준 일일 20회). 2.x 모델은 새 사용자에게 404 라 뺐다.
MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash")
DEADLINE = 25  # 한 번 해석에 쓰는 최대 초. 넘기면 남은 모델은 건너뛰고 실패로 돌려준다
last_error = ""  # 마지막 Gemini 오류 설명(키 값은 담지 않음). 서버의 /health 와 로그에서 보여 준다
_resting = {}  # 모델 → 이 시각(time.time)까지 부르지 않음. 429 는 Gemini 가 알려 준 시간만큼, 404 는 1시간


def _post(req, timeout):
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _retryable(e):
    """다음 모델로 넘어가도 될 오류인가. 400·403 은 요청·키 문제라 모델을 바꿔도 같다."""
    if isinstance(e, urllib.error.HTTPError):
        return e.code in (404, 429) or e.code >= 500
    return isinstance(e, (urllib.error.URLError, TimeoutError))


def _describe(e):
    """오류를 (한 줄 설명, 다시 불러도 되는 때까지 초 또는 None) 으로. 429 면 걸린 한도 이름을 붙인다."""
    if not isinstance(e, urllib.error.HTTPError):
        return type(e).__name__, None
    try:
        err = json.loads(e.read())["error"]
    except Exception:
        return f"HTTP {e.code}", None
    bits, delay = [], None
    for d in err.get("details") or []:
        for v in d.get("violations") or []:
            if v.get("quotaId"):
                bits.append(f"{v['quotaId']} 한도 {v.get('quotaValue', '?')}")
        if d.get("retryDelay"):
            bits.append(f"{d['retryDelay']} 뒤 재시도 가능")
            try:
                delay = float(str(d["retryDelay"]).rstrip("s"))
            except ValueError:
                pass
    return f"HTTP {e.code} " + ("; ".join(bits) if bits else str(err.get("message", ""))[:200]), delay


def _ask(sentence):
    """Gemini REST 호출. 키가 없거나 네트워크·API 오류면 ValueError 가 아닌 예외를 그대로 올린다."""
    global last_error
    key = _env("GEMINI_API_KEY")
    if not key:
        last_error = "GEMINI_API_KEY 없음"
        raise RuntimeError("GEMINI_API_KEY 가 없습니다 (.env 또는 환경 변수)")
    first = _env("GEMINI_MODEL")
    models = ([first] if first else []) + [m for m in MODELS if m != first]
    now = time.time()
    ready = [m for m in models if _resting.get(m, 0) <= now]
    if not ready:
        # 모두 한도 초과 중: 부르지 않고 바로 실패(지난 오류 설명은 그대로 둔다)
        raise RuntimeError("모든 모델이 한도 초과 또는 사용 불가 상태입니다")
    start = time.monotonic()
    errors = []
    for model in ready:
        left = DEADLINE - (time.monotonic() - start)
        if errors and left < 3:
            break
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps({"contents": [{"parts": [{"text": PROMPT + sentence}]}],
                             "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        try:
            data = _post(req, timeout=min(15, left))
            last_error = ""
            return data
        except Exception as e:
            text, delay = _describe(e)
            errors.append(f"{model}: {text}")
            last_error = " / ".join(errors)
            if isinstance(e, urllib.error.HTTPError) and e.code == 429 and delay:
                _resting[model] = time.time() + min(delay, 86400)
            elif isinstance(e, urllib.error.HTTPError) and e.code == 404:
                _resting[model] = time.time() + 3600
            if not _retryable(e):
                raise
            failure = e
    raise failure


def parse(sentence):
    """문장 → 칸 set. 문장을 이해하지 못했거나 응답 형식이 틀리면 ValueError."""
    return set(_parse_cached(sentence.strip()))


# 같은 문장은 실제 Gemini 결과를 다시 쓴다(빠르고 매번 같은 결과). 예외는 lru_cache 가 저장하지 않는다.
# shortcut: 서버 메모리에만 있어 재시작하면 비워진다. 해석 프롬프트를 바꾸면 서버를 다시 띄운다.
@functools.lru_cache(maxsize=1024)
def _parse_cached(sentence):
    data = _ask(sentence)
    try:
        r = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
        if r.get("understood") is not True:
            raise ValueError("가능한 시간과 관련 없는 문장입니다")
        return frozenset(to_slots(r.get("free") or [], r.get("busy") or []))
    except (KeyError, IndexError, TypeError, AttributeError) as e:
        raise ValueError(f"응답 형식이 맞지 않습니다: {e!r}") from e


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('사용법: python3 parse.py "화요일 오후 빼고 다 돼"')
    try:
        print(json.dumps(sorted(parse(sys.argv[1])), ensure_ascii=False))
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
