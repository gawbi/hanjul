from overlap import ALL, best, ranges, to_slots

# 전체 칸: 7요일 × 13시간
assert len(ALL) == 91

# "화요일 오후 빼고 다 돼"
a = to_slots([], [{"days": ["화"], "start": 12, "end": 18}])
assert len(a) == 85 and "화-14" not in a and "화-18" in a and "화-11" in a

# "평일 저녁만 되는데 수요일은 안 돼"
b = to_slots([{"days": ["월", "화", "수", "목", "금"], "start": 18, "end": 22}],
             [{"days": ["수"], "start": 9, "end": 22}])
assert b == {f"{d}-{h}" for d in "월화목금" for h in range(18, 22)}

assert best({"A": a, "B": b}) == (2, b)
assert best({"A": {"월-9"}, "B": {"화-9"}}) == (1, {"월-9", "화-9"})
assert best({}) == (0, set())
assert best({"A": set()}) == (0, set())

assert ranges({"수-18", "수-19", "금-9"}) == ["수 18:00~20:00", "금 09:00~10:00"]
assert ranges({"월-9", "월-11"}) == ["월 09:00~10:00", "월 11:00~12:00"]
assert ranges(set()) == []

# AI 출력 검증: 잘못된 값은 모두 ValueError
bad = [
    [{"days": ["월"], "start": 8, "end": 30}],    # 범위 밖
    [{"days": ["월"], "start": 12, "end": 12}],   # start == end
    [{"days": ["월"], "start": True, "end": 12}],  # bool
    [{"days": ["월"], "start": 9.5, "end": 12}],  # 정수 아님
    [{"days": ["월화"], "start": 9, "end": 12}],   # 요일 이름 아님
    [{"days": "월", "start": 9, "end": 12}],      # 목록 아님
    [{"days": [], "start": 9, "end": 12}],        # 빈 요일
    [{"start": 9, "end": 12}],                    # 키 없음
    ["월요일"],                                    # 구간이 dict 아님
]
for blocks in bad:
    for args in ((blocks, []), ([], blocks)):
        try:
            to_slots(*args)
        except ValueError:
            pass
        else:
            raise SystemExit(f"ValueError 가 나지 않음: {args}")

print("OK")
