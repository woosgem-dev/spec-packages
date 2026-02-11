"""
debounce - Test Suite (Python / pytest)

Spec: debounce v1.1.0
Tests: T1 ~ T16 (모든 시나리오)

시간 제어 전략:
  threading.Timer를 FakeTimer로 대체하여, advance_time()으로 시간을 수동 진행한다.
  모든 시간 단위는 정수 ms로 통일하여 부동소수점 오차를 제거한다.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional, Tuple

import pytest

from debounce import DebouncedFunction, DebouncedOptions, debounce


# =============================================================================
# Fake Timer Infrastructure
# =============================================================================


class FakeTimerManager:
    """
    threading.Timer를 대체하는 가짜 타이머 관리자.
    모든 시간은 정수 ms로 관리한다.
    """

    def __init__(self) -> None:
        self._current_time_ms: int = 0
        self._timers: List[FakeTimer] = []

    @property
    def current_time_ms(self) -> int:
        return self._current_time_ms

    def register(self, timer: "FakeTimer") -> None:
        self._timers.append(timer)

    def advance_time(self, ms: int) -> None:
        """시간을 ms만큼 진행하고, 만료된 타이머를 실행한다."""
        target = self._current_time_ms + ms
        while True:
            earliest: Optional[FakeTimer] = None
            for t in self._timers:
                if t._cancelled or t._executed:
                    continue
                if t._fire_at_ms <= target:
                    if earliest is None or t._fire_at_ms < earliest._fire_at_ms:
                        earliest = t

            if earliest is None:
                break

            self._current_time_ms = earliest._fire_at_ms
            earliest._executed = True
            earliest._function(*earliest._args, **earliest._kwargs)

        self._current_time_ms = target


class FakeTimer:
    """threading.Timer 대체. interval은 초(float)로 받고, ms(int)로 변환하여 저장한다."""

    daemon: bool = False

    def __init__(
        self,
        interval: float,
        function: Callable,
        args: Optional[tuple] = None,
        kwargs: Optional[dict] = None,
        *,
        manager: FakeTimerManager,
    ) -> None:
        self._interval = interval  # 초 단위
        self._function = function
        self._args = args or ()
        self._kwargs = kwargs or {}
        self._manager = manager
        self._cancelled = False
        self._executed = False
        # 발화 시각: 현재 ms + interval을 ms로 변환 (반올림하여 정수)
        self._fire_at_ms: int = manager.current_time_ms + round(interval * 1000)

    def start(self) -> None:
        self._manager.register(self)

    def cancel(self) -> None:
        self._cancelled = True

    def is_alive(self) -> bool:
        return not self._cancelled and not self._executed


# =============================================================================
# Test Helper
# =============================================================================


@dataclass
class CallRecord:
    args: tuple
    kwargs: dict
    at_ms: int
    return_value: Any = None


class SpyFn:
    """호출 기록을 남기는 스파이 함수. 호출 시각(ms)도 기록한다."""

    def __init__(
        self,
        manager: FakeTimerManager,
        return_value: Any = None,
        side_effect: Optional[Exception] = None,
    ) -> None:
        self._manager = manager
        self._calls: List[CallRecord] = []
        self._return_value = return_value
        self._side_effect = side_effect

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        record = CallRecord(
            args=args,
            kwargs=kwargs,
            at_ms=self._manager.current_time_ms,
            return_value=self._return_value,
        )
        self._calls.append(record)
        if self._side_effect is not None:
            raise self._side_effect
        return self._return_value

    @property
    def call_count(self) -> int:
        return len(self._calls)

    @property
    def calls(self) -> List[CallRecord]:
        return list(self._calls)

    @property
    def last_call(self) -> Optional[CallRecord]:
        return self._calls[-1] if self._calls else None


class DebouncedTestHarness:
    """테스트 하네스: FakeTimer 기반 시간 제어."""

    def __init__(
        self,
        wait: int,
        options: Optional[DebouncedOptions] = None,
        fn: Any = None,
        side_effect: Optional[Exception] = None,
    ) -> None:
        self.manager = FakeTimerManager()
        self.spy: Optional[SpyFn] = None

        if fn is None:
            self.spy = SpyFn(self.manager, side_effect=side_effect)
            target = self.spy
        else:
            target = fn

        # FakeTimer factory
        self._fake_timer_factory = (
            lambda interval, function, args=None, kwargs=None: FakeTimer(
                interval, function, args=args, kwargs=kwargs, manager=self.manager
            )
        )

        # 원본 Timer를 저장
        self._original_timer = threading.Timer

        # DebouncedFunction 생성 (threading.Timer를 패치한 상태에서)
        threading.Timer = self._fake_timer_factory
        try:
            self.df = DebouncedFunction(target, wait, options)
            # 시간 함수를 FakeTimerManager의 정수 ms로 교체
            self.df._time_func_ms = lambda: self.manager.current_time_ms
        finally:
            threading.Timer = self._original_timer

    def call(self, *args: Any, at: int = 0, **kwargs: Any) -> None:
        """특정 시각(ms)에 디바운스 함수를 호출한다."""
        if at > self.manager.current_time_ms:
            self.advance_to(at)

        threading.Timer = self._fake_timer_factory
        try:
            self.df(*args, **kwargs)
        finally:
            threading.Timer = self._original_timer

    def cancel(self, at: int = 0) -> None:
        if at > self.manager.current_time_ms:
            self.advance_to(at)
        self.df.cancel()

    def flush(self, at: int = 0) -> Any:
        if at > self.manager.current_time_ms:
            self.advance_to(at)

        threading.Timer = self._fake_timer_factory
        try:
            return self.df.flush()
        finally:
            threading.Timer = self._original_timer

    def check_pending(self, at: int = 0) -> bool:
        if at > self.manager.current_time_ms:
            self.advance_to(at)
        return self.df.pending()

    def wait_until(self, ms: int) -> None:
        """시간을 특정 ms까지 진행한다."""
        self.advance_to(ms)

    def advance_to(self, ms: int) -> None:
        """현재 시각에서 ms까지 시간을 진행한다."""
        delta = ms - self.manager.current_time_ms
        if delta > 0:
            threading.Timer = self._fake_timer_factory
            try:
                self.manager.advance_time(delta)
            finally:
                threading.Timer = self._original_timer


# =============================================================================
# Test Cases: T1 ~ T16
# =============================================================================


class TestT01BasicTrailingDebounce:
    """T1 - 기본 trailing 디바운스"""

    def test_T01_기본_trailing_디바운스(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.call(2, at=30)
        h.call(3, at=60)
        h.wait_until(160)

        # then
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (3,)
        assert h.spy.last_call.at_ms == 160


class TestT02LeadingMode:
    """T2 - leading 모드"""

    def test_T02_leading_모드(self) -> None:
        # given: wait=100, leading=true, trailing=false
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(leading=True, trailing=False),
        )

        # when
        h.call(1, at=0)
        h.call(2, at=30)
        h.call(3, at=60)
        h.wait_until(200)

        # then
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 0


class TestT03LeadingPlusTrailing:
    """T3 - leading + trailing 모드"""

    def test_T03_leading_trailing_모드(self) -> None:
        # given: wait=100, leading=true, trailing=true
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(leading=True, trailing=True),
        )

        # when
        h.call("a", at=0)
        h.call("b", at=30)
        h.call("c", at=60)
        h.wait_until(200)

        # then
        assert h.spy.call_count == 2
        assert h.spy.calls[0].args == ("a",)
        assert h.spy.calls[0].at_ms == 0
        assert h.spy.calls[1].args == ("c",)
        assert h.spy.calls[1].at_ms == 160


class TestT04LeadingTrailingSingleCall:
    """T4 - leading + trailing, 단일 호출"""

    def test_T04_leading_trailing_단일호출(self) -> None:
        # given: wait=100, leading=true, trailing=true
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(leading=True, trailing=True),
        )

        # when
        h.call(1, at=0)
        h.wait_until(200)

        # then: leading으로 1번만 실행 (trailing 중복 없음)
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 0


class TestT05MaxWaitForceExecution:
    """T5 - max_wait 강제 실행"""

    def test_T05_max_wait_강제실행(self) -> None:
        # given: wait=100, max_wait=150
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(max_wait=150),
        )

        # when
        h.call(1, at=0)
        h.call(2, at=50)
        h.call(3, at=100)
        h.call(4, at=140)
        h.wait_until(300)

        # then
        assert h.spy.call_count == 2
        # 첫 번째 호출: max_wait=150에 강제 실행, 마지막 인자 [4]
        assert h.spy.calls[0].args == (4,)
        assert h.spy.calls[0].at_ms == 150
        # 두 번째 호출: trailing 실행 (last_call_time=140 + wait=100 = 240)
        assert h.spy.calls[1].args == (4,)
        assert h.spy.calls[1].at_ms == 240


class TestT06MaxWaitPlusLeading:
    """T6 - max_wait + leading 조합"""

    def test_T06_max_wait_leading_조합(self) -> None:
        # given: wait=100, leading=true, trailing=true, max_wait=150
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(leading=True, trailing=True, max_wait=150),
        )

        # when
        h.call(1, at=0)
        h.call(2, at=50)
        h.call(3, at=100)
        h.call(4, at=140)
        h.wait_until(300)

        # then
        assert h.spy.call_count == 3
        # leading 즉시 실행
        assert h.spy.calls[0].args == (1,)
        assert h.spy.calls[0].at_ms == 0
        # max_wait 강제 실행
        assert h.spy.calls[1].args == (4,)
        assert h.spy.calls[1].at_ms == 150
        # trailing 실행
        assert h.spy.calls[2].args == (4,)
        assert h.spy.calls[2].at_ms == 240


class TestT07Cancel:
    """T7 - cancel 동작"""

    def test_T07_cancel_동작(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.cancel(at=50)
        h.wait_until(200)

        # then
        assert h.spy.call_count == 0


class TestT08CancelThenRecall:
    """T8 - cancel 후 재호출"""

    def test_T08_cancel_후_재호출(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.cancel(at=50)
        h.call(2, at=80)
        h.wait_until(200)

        # then
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (2,)
        assert h.spy.last_call.at_ms == 180


class TestT09Flush:
    """T9 - flush 동작"""

    def test_T09_flush_동작(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.flush(at=50)

        # then
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 50


class TestT10FlushNoTrailingDuplicate:
    """T10 - flush 후 trailing 중복 방지"""

    def test_T10_flush_후_trailing_중복방지(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.flush(at=50)
        h.wait_until(200)

        # then
        assert h.spy.call_count == 1


class TestT11CancelThenFlush:
    """T11 - cancel 후 flush"""

    def test_T11_cancel_후_flush(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when
        h.call(1, at=0)
        h.cancel(at=50)
        h.flush(at=60)

        # then
        assert h.spy.call_count == 0


class TestT12PendingState:
    """T12 - pending 상태"""

    def test_T12_pending_상태(self) -> None:
        # given: wait=100
        h = DebouncedTestHarness(wait=100)

        # when / then
        pending_results = []

        # at=0: 호출 전 pending 확인
        p1 = h.check_pending(at=0)
        pending_results.append(p1)

        # at=10: 호출
        h.call(1, at=10)

        # at=20: 호출 후 pending 확인
        p2 = h.check_pending(at=20)
        pending_results.append(p2)

        # at=120: wait_until 후 pending 확인 (trailing이 실행되어 pending=false)
        h.wait_until(120)
        p3 = h.check_pending(at=120)
        pending_results.append(p3)

        # then
        assert pending_results == [False, True, False]


class TestT13WaitZero:
    """T13 - wait가 0일 때"""

    def test_T13_wait_zero(self) -> None:
        # given: wait=0
        h = DebouncedTestHarness(wait=0)

        # when
        h.call(1, at=0)
        h.call(2, at=0)
        h.wait_until(1)

        # then
        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (2,)


class TestT14LeadingFalseTrailingFalse:
    """T14 - leading false + trailing false"""

    def test_T14_both_false(self) -> None:
        # given: wait=100, leading=false, trailing=false
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(leading=False, trailing=False),
        )

        # when
        h.call(1, at=0)
        h.call(2, at=50)
        h.wait_until(200)

        # then: fn이 절대 실행되지 않는다
        assert h.spy.call_count == 0


class TestT15NonCallableFn:
    """T15 - fn이 callable이 아닌 경우"""

    def test_T15_non_callable_error(self) -> None:
        # given: fn=42, wait=100
        # when / then: 즉시 TypeError 발생
        with pytest.raises(TypeError):
            debounce(42, 100)

    def test_T15_non_callable_with_string(self) -> None:
        with pytest.raises(TypeError):
            debounce("not a function", 100)

    def test_T15_non_callable_with_none(self) -> None:
        with pytest.raises(TypeError):
            debounce(None, 100)


class TestT16FnExceptionPropagation:
    """T16 - fn 실행 중 예외"""

    def test_T16_exception_propagation(self) -> None:
        # given: fn이 에러를 발생시키는 callable
        error = RuntimeError("test error")
        h = DebouncedTestHarness(wait=100, side_effect=error)

        # when
        h.call(1, at=0)

        # then: wait_until로 타이머 만료 시 예외가 전파된다
        with pytest.raises(RuntimeError, match="test error"):
            h.wait_until(100)

        # pending은 false로 리셋됨
        assert h.df.pending() is False


# =============================================================================
# Edge Case 보충 테스트
# =============================================================================


class TestEdgeCases:
    """스펙 edge_cases 보충 검증"""

    def test_E2_negative_wait(self) -> None:
        """E2 - wait가 음수일 때 0으로 취급"""
        h = DebouncedTestHarness(wait=-1)
        h.call(1, at=0)
        h.wait_until(1)
        assert h.spy.call_count == 1

    def test_E4_max_wait_less_than_wait(self) -> None:
        """E4 - max_wait < wait이면 max_wait를 wait으로 조정"""
        h = DebouncedTestHarness(
            wait=100,
            options=DebouncedOptions(max_wait=50),
        )
        # max_wait가 100으로 조정됨을 확인
        assert h.df._max_wait == 100

    def test_flush_returns_fn_result(self) -> None:
        """flush()는 fn의 반환값을 돌려준다"""
        manager = FakeTimerManager()
        spy = SpyFn(manager, return_value=42)

        fake_timer_factory = (
            lambda interval, function, args=None, kwargs=None: FakeTimer(
                interval, function, args=args, kwargs=kwargs, manager=manager
            )
        )

        original_timer = threading.Timer
        threading.Timer = fake_timer_factory
        try:
            df = DebouncedFunction(spy, 100)
            df._time_func_ms = lambda: manager.current_time_ms
        finally:
            threading.Timer = original_timer

        threading.Timer = fake_timer_factory
        try:
            df(1)
        finally:
            threading.Timer = original_timer

        threading.Timer = fake_timer_factory
        try:
            result = df.flush()
        finally:
            threading.Timer = original_timer

        assert result == 42

    def test_flush_no_pending_returns_none(self) -> None:
        """대기 중인 호출이 없으면 flush()는 None을 반환"""
        h = DebouncedTestHarness(wait=100)
        result = h.flush(at=0)
        assert result is None
