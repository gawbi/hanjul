"""parse.py 의 재시도·캐시 확인. Gemini 를 부르지 않고 urlopen 만 바꿔 끼운다(해석 정확도 검사가 아님)."""
import io
import json
import os
import urllib.error
from unittest import mock

import parse

os.environ["GEMINI_API_KEY"] = "test-only"
ANSWER = {"understood": True, "free": [], "busy": [{"days": ["화"], "start": 12, "end": 18}]}


def ok(*_a, **_k):
    return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(ANSWER)}]}}]}).encode())


def http(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


with mock.patch("time.sleep"):
    # 503 한 번 뒤 성공 → 결과가 나오고 두 번 불림
    with mock.patch("urllib.request.urlopen", side_effect=[http(503), ok()]) as m:
        s = parse.parse("문장A")
        assert "화-14" not in s and "화-10" in s and m.call_count == 2
    # 같은 문장(앞뒤 공백만 다름)은 캐시에서 → 부르지 않음, 돌려준 set 을 고쳐도 캐시는 그대로
    with mock.patch("urllib.request.urlopen") as m:
        s.add("x")
        assert "x" not in parse.parse("  문장A ") and m.call_count == 0
    # 400 은 다시 시도하지 않음
    with mock.patch("urllib.request.urlopen", side_effect=http(400)) as m:
        try:
            parse.parse("문장B")
            raise AssertionError("400 인데 예외가 안 남")
        except urllib.error.HTTPError:
            assert m.call_count == 1
    # 429 면 다음 모델로(한도가 모델마다 따로). 모든 모델이 429 면 예외, 실패는 캐시에 남지 않아 다음에 다시 부름
    with mock.patch("urllib.request.urlopen", side_effect=[http(429), ok()]) as m:
        assert parse.parse("문장E") and m.call_count == 2 and parse.last_error == ""
    with mock.patch("urllib.request.urlopen", side_effect=http(429)) as m:
        try:
            parse.parse("문장C")
            raise AssertionError("모든 모델이 429 인데 예외가 안 남")
        except urllib.error.HTTPError:
            assert m.call_count == len(parse.MODELS)
            assert all(model in parse.last_error for model in parse.MODELS)
    # 시간 초과도 다음 모델로
    with mock.patch("urllib.request.urlopen", side_effect=[TimeoutError("read"), ok()]) as m:
        assert parse.parse("문장F") and m.call_count == 2
    # 429 응답 본문의 한도 이름·재시도 시간을 last_error 에 남긴다
    body = json.dumps({"error": {"code": 429, "message": "quota", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier", "quotaValue": "20"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "37s"}]}}).encode()
    e429 = urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(body))
    assert parse._describe(e429) == ("HTTP 429 GenerateRequestsPerDayPerProjectPerModel-FreeTier 한도 20; 37s 뒤 재시도 가능", 37.0)
    # 일일 한도에 걸린 모델은 알려 준 시간 동안 건너뛴다(부르지 않음)
    parse._resting.clear()
    first = parse.MODELS[0]
    e429 = urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(body))
    with mock.patch("urllib.request.urlopen", side_effect=[e429, ok()]) as m:
        assert parse.parse("문장H") and m.call_count == 2
    urls = []

    def ok_record(req, **_k):
        urls.append(req.full_url)
        return ok()
    with mock.patch("urllib.request.urlopen", side_effect=ok_record):
        assert parse.parse("문장I") and f"/{first}:" not in urls[0]
    # 모든 모델이 쉬는 중이면 부르지 않고 바로 실패
    parse._resting.update({m: 9e18 for m in parse.MODELS})
    with mock.patch("urllib.request.urlopen") as m:
        try:
            parse.parse("문장J")
            raise AssertionError("모두 쉬는 중인데 예외가 안 남")
        except RuntimeError:
            assert m.call_count == 0
    parse._resting.clear()
    with mock.patch("urllib.request.urlopen", side_effect=ok) as m:
        assert parse.parse("문장C") and m.call_count == 1
    # 모델이 없으면(404) 다음 모델로 넘어간다
    with mock.patch("urllib.request.urlopen", side_effect=[http(404), ok()]) as m:
        assert parse.parse("문장D") and m.call_count == 2 and parse.last_error == ""
    # understood=false 는 ValueError
    ANSWER = {"understood": False, "free": [], "busy": []}
    with mock.patch("urllib.request.urlopen", side_effect=ok):
        try:
            parse.parse("점심 뭐 먹지")
            raise AssertionError("ValueError 가 안 남")
        except ValueError:
            pass

print("OK")
