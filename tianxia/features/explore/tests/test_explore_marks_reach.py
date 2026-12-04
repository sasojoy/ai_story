"""地方痕跡的後續（content/events/marks.json）要有人走得到（Joy 2026-12-04「探索會讓我膩」：一處常做的事做多了，那裡會變、
會接出下一段）：每一則後續等的痕跡，都要有一個點得到的選項會留下它。只寫在「自己說」（free_text 的 outcomes）裡的不算：
大多數人點選項、不打字，痕跡一季下來湊不滿，後續永遠不出來。"""
from __future__ import annotations

from conftest import real_content


def _left_by_choices(c) -> set[str]:
    out: set[str] = set()
    for e in c.events.values():
        for choice in e.choices:
            for eff in (choice.effect, choice.fail_effect):
                if eff is not None:
                    out.update(eff.marks)
    return out


def test_every_follow_up_waits_on_a_mark_a_plain_choice_leaves():
    c = real_content("week7")
    left = _left_by_choices(c)
    follow_ups = [e for e in c.events.values() if e.condition is not None and e.condition.marks_min]
    assert len(follow_ups) >= 28
    for e in follow_ups:
        for mark in e.condition.marks_min:
            assert mark in left, (e.id, mark)
