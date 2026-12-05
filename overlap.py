"""요일×시간 칸 계산. 네트워크를 쓰지 않는 순수 함수만 둔다.

칸 하나는 "화-14"(화요일 14:00~15:00) 같은 문자열이다.
"""
from collections import Counter

DAYS = ("월", "화", "수", "목", "금", "토", "일")
HOURS = range(9, 22)  # 칸 시작 시각 9~21, 칸 하나 = 1시간
ALL = {f"{d}-{h}" for d in DAYS for h in HOURS}


def _cells(blocks):
    """[{"days": [...], "start": 9, "end": 12}, ...] → 칸 set. 형식이 틀리면 ValueError."""
    out = set()
    for b in blocks:
        try:
            days, start, end = b["days"], b["start"], b["end"]
        except (KeyError, TypeError) as e:
            raise ValueError(f"구간 형식이 잘못됨: {b!r}") from e
        # bool 은 int 의 하위 클래스라 type(...) is int 로 걸러낸다
        if not (type(start) is int and type(end) is int and 9 <= start < end <= 22):
            raise ValueError(f"시간 범위가 잘못됨: {start}~{end}")
        if not isinstance(days, list) or not days or any(d not in DAYS for d in days):
            raise ValueError(f"요일이 잘못됨: {days!r}")
        out |= {f"{d}-{h}" for d in days for h in range(start, end)}
    return out


def to_slots(free, busy):
    """free 가 비어 있으면 전체 칸에서, 아니면 free 칸에서 시작해 busy 칸을 뺀다."""
    base = _cells(free) if free else set(ALL)
    return base - _cells(busy)


def best(people):
    """{이름: 칸 set} → (동시에 되는 사람 수의 최댓값 n, 그 칸들). 아무도 없으면 (0, set())."""
    count = Counter(s for slots in people.values() for s in slots)
    if not count:
        return 0, set()
    n = max(count.values())
    return n, {s for s, c in count.items() if c == n}


def ranges(slots):
    """이어진 칸을 합쳐 요일 순·시간 순으로 ["수 18:00~20:00", ...] 를 만든다."""
    out = []
    for d in DAYS:
        hours = sorted(int(s.split("-")[1]) for s in slots if s.split("-")[0] == d)
        i = 0
        while i < len(hours):
            j = i
            while j + 1 < len(hours) and hours[j + 1] == hours[j] + 1:
                j += 1
            out.append(f"{d} {hours[i]:02d}:00~{hours[j] + 1:02d}:00")
            i = j + 1
    return out
