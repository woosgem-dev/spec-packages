"""
throttle - Test Suite (Python / pytest)

Spec: throttle v1.0.0
Tests: T1 ~ T15 + edge case supplements

Time control strategy:
  threading.Timer is replaced with FakeTimer, and time is manually advanced
  via advance_time(). All time units are integer ms to eliminate float errors.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Callable, List, Optional

import pytest

from throttle import ThrottledFunction, ThrottledOptions, throttle


# =============================================================================
# Fake Timer Infrastructure
# =============================================================================


class FakeTimerManager:
    """
    Fake timer manager that replaces threading.Timer.
    All times are managed as integer ms.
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
        """Advance time by ms and fire expired timers."""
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
    """Replaces threading.Timer. Receives interval in seconds, stores as integer ms."""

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
        self._interval = interval
        self._function = function
        self._args = args or ()
        self._kwargs = kwargs or {}
        self._manager = manager
        self._cancelled = False
        self._executed = False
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
    """Spy function that records calls with timestamps (ms)."""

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


class ThrottledTestHarness:
    """Test harness: FakeTimer-based time control."""

    def __init__(
        self,
        wait: int,
        options: Optional[ThrottledOptions] = None,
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

        self._original_timer = threading.Timer

        # Create ThrottledFunction with patched threading.Timer
        threading.Timer = self._fake_timer_factory
        try:
            self.df = ThrottledFunction(target, wait, options)
            self.df._time_func_ms = lambda: self.manager.current_time_ms
        finally:
            threading.Timer = self._original_timer

    def call(self, *args: Any, at: int = 0, **kwargs: Any) -> None:
        """Call the throttled function at a specific time (ms)."""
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
        """Advance time to the specified ms."""
        self.advance_to(ms)

    def advance_to(self, ms: int) -> None:
        """Advance time from current to the specified ms."""
        delta = ms - self.manager.current_time_ms
        if delta > 0:
            threading.Timer = self._fake_timer_factory
            try:
                self.manager.advance_time(delta)
            finally:
                threading.Timer = self._original_timer


# =============================================================================
# Test Cases: T1 ~ T15
# =============================================================================


class TestT01BasicThrottle:
    """T1 - Basic throttle (leading + trailing)"""

    def test_T01_basic_throttle(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.call(2, at=30)
        h.call(3, at=60)
        h.wait_until(200)

        assert h.spy.call_count == 2
        assert h.spy.calls[0].args == (1,)
        assert h.spy.calls[0].at_ms == 0
        assert h.spy.calls[1].args == (3,)
        assert h.spy.calls[1].at_ms == 100


class TestT02LeadingOnly:
    """T2 - Leading only"""

    def test_T02_leading_only(self) -> None:
        h = ThrottledTestHarness(
            wait=100,
            options=ThrottledOptions(leading=True, trailing=False),
        )

        h.call(1, at=0)
        h.call(2, at=30)
        h.call(3, at=60)
        h.wait_until(200)

        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 0


class TestT03TrailingOnly:
    """T3 - Trailing only"""

    def test_T03_trailing_only(self) -> None:
        h = ThrottledTestHarness(
            wait=100,
            options=ThrottledOptions(leading=False, trailing=True),
        )

        h.call(1, at=0)
        h.call(2, at=30)
        h.call(3, at=60)
        h.wait_until(200)

        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (3,)
        assert h.spy.last_call.at_ms == 100


class TestT04LeadingTrailingSingleCall:
    """T4 - Leading + trailing, single call"""

    def test_T04_single_call_no_trailing_duplicate(self) -> None:
        h = ThrottledTestHarness(
            wait=100,
            options=ThrottledOptions(leading=True, trailing=True),
        )

        h.call(1, at=0)
        h.wait_until(200)

        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 0


class TestT05MultipleIntervals:
    """T5 - Multiple throttle intervals"""

    def test_T05_multiple_intervals(self) -> None:
        h = ThrottledTestHarness(wait=100)

        # Interval 1
        h.call(1, at=0)
        h.call(2, at=50)
        h.wait_until(200)

        # Interval 2
        h.call(3, at=200)
        h.wait_until(400)

        assert h.spy.call_count == 3
        assert h.spy.calls[0].args == (1,)
        assert h.spy.calls[0].at_ms == 0
        assert h.spy.calls[1].args == (2,)
        assert h.spy.calls[1].at_ms == 100
        assert h.spy.calls[2].args == (3,)
        assert h.spy.calls[2].at_ms == 200


class TestT06CancelPreventsTrailing:
    """T6 - Cancel prevents trailing"""

    def test_T06_cancel_prevents_trailing(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.call(2, at=30)
        h.cancel(at=50)
        h.wait_until(200)

        assert h.spy.call_count == 1
        assert h.spy.last_call.args == (1,)
        assert h.spy.last_call.at_ms == 0


class TestT07CancelThenRecall:
    """T7 - Cancel then recall"""

    def test_T07_cancel_then_recall(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.cancel(at=50)
        h.call(2, at=80)
        h.wait_until(200)

        assert h.spy.call_count == 2
        assert h.spy.calls[0].args == (1,)
        assert h.spy.calls[0].at_ms == 0
        assert h.spy.calls[1].args == (2,)
        assert h.spy.calls[1].at_ms == 80


class TestT08Flush:
    """T8 - Flush"""

    def test_T08_flush(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.call(2, at=30)
        h.flush(at=50)

        assert h.spy.call_count == 2
        assert h.spy.calls[0].args == (1,)
        assert h.spy.calls[0].at_ms == 0
        assert h.spy.calls[1].args == (2,)
        assert h.spy.calls[1].at_ms == 50


class TestT09FlushNoTrailingDuplicate:
    """T9 - Flush no trailing duplicate"""

    def test_T09_flush_no_trailing_duplicate(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.call(2, at=30)
        h.flush(at=50)
        h.wait_until(200)

        assert h.spy.call_count == 2


class TestT10CancelThenFlush:
    """T10 - Cancel then flush"""

    def test_T10_cancel_then_flush(self) -> None:
        h = ThrottledTestHarness(wait=100)

        h.call(1, at=0)
        h.cancel(at=50)
        h.flush(at=60)

        assert h.spy.call_count == 1


class TestT11PendingState:
    """T11 - Pending state"""

    def test_T11_pending_state(self) -> None:
        h = ThrottledTestHarness(wait=100)
        pending_results = []

        p1 = h.check_pending(at=0)
        pending_results.append(p1)

        h.call(1, at=10)

        p2 = h.check_pending(at=20)
        pending_results.append(p2)

        h.wait_until(120)

        p3 = h.check_pending(at=120)
        pending_results.append(p3)

        assert pending_results == [False, True, False]


class TestT12WaitZero:
    """T12 - Wait is 0"""

    def test_T12_wait_zero(self) -> None:
        h = ThrottledTestHarness(wait=0)

        h.call(1, at=0)
        h.call(2, at=0)
        h.wait_until(1)

        assert h.spy.call_count == 2


class TestT13LeadingFalseTrailingFalse:
    """T13 - Leading false + trailing false"""

    def test_T13_both_false(self) -> None:
        h = ThrottledTestHarness(
            wait=100,
            options=ThrottledOptions(leading=False, trailing=False),
        )

        h.call(1, at=0)
        h.call(2, at=50)
        h.wait_until(200)

        assert h.spy.call_count == 0


class TestT14NonCallableFn:
    """T14 - Non-callable fn"""

    def test_T14_non_callable_error(self) -> None:
        with pytest.raises(TypeError):
            throttle(42, 100)

    def test_T14_non_callable_string(self) -> None:
        with pytest.raises(TypeError):
            throttle("not a function", 100)

    def test_T14_non_callable_none(self) -> None:
        with pytest.raises(TypeError):
            throttle(None, 100)


class TestT15FnExceptionPropagation:
    """T15 - Exception during fn execution"""

    def test_T15_exception_propagation_leading(self) -> None:
        error = RuntimeError("test error")
        h = ThrottledTestHarness(wait=100, side_effect=error)

        # Leading invocation throws immediately
        with pytest.raises(RuntimeError, match="test error"):
            h.call(1, at=0)

        assert h.df.pending() is False


# =============================================================================
# Edge Case Supplements
# =============================================================================


class TestEdgeCases:
    """Additional edge case verifications"""

    def test_E2_negative_wait(self) -> None:
        """E2 - Negative wait treated as 0"""
        h = ThrottledTestHarness(wait=-1)
        h.call(1, at=0)
        h.wait_until(1)
        assert h.spy.call_count == 1

    def test_flush_returns_fn_result(self) -> None:
        """flush() returns fn's return value"""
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
            df = ThrottledFunction(spy, 100, ThrottledOptions(leading=False))
            df._time_func_ms = lambda: manager.current_time_ms
        finally:
            threading.Timer = original_timer

        threading.Timer = fake_timer_factory
        try:
            df(1)
            df(2)
        finally:
            threading.Timer = original_timer

        threading.Timer = fake_timer_factory
        try:
            result = df.flush()
        finally:
            threading.Timer = original_timer

        assert result == 42

    def test_flush_no_pending_returns_none(self) -> None:
        """flush() returns None when nothing is pending"""
        h = ThrottledTestHarness(wait=100)
        result = h.flush(at=0)
        assert result is None

    def test_flush_after_leading_single_call_returns_none(self) -> None:
        """flush() returns None when leading already handled the only call"""
        h = ThrottledTestHarness(wait=100)
        h.call(1, at=0)
        result = h.flush(at=50)
        assert result is None
        assert h.spy.call_count == 1  # only the leading call
