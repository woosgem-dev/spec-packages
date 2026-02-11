"""
debounce - Manifest-Driven Architecture Implementation (Python)

Spec: debounce v1.1.0
Purpose: 연속 호출을 지연시켜 마지막(또는 첫) 호출만 실행한다.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional, TypeVar

T = TypeVar("T")


@dataclass
class DebouncedOptions:
    """디바운스 옵션."""

    leading: bool = False
    trailing: bool = True
    max_wait: Optional[int] = None


class DebouncedFunction:
    """
    디바운스된 callable.

    원본 fn과 동일한 파라미터를 받으며,
    추가로 cancel, flush, pending 메서드를 제공한다.
    """

    def __init__(
        self,
        fn: Callable[..., Any],
        wait: int,
        options: Optional[DebouncedOptions] = None,
    ) -> None:
        # --- 입력 검증 ---
        if not callable(fn):
            raise TypeError(f"Expected a callable, got {type(fn).__name__}")

        # wait 정규화: 숫자가 아니거나 NaN이면 0으로 취급
        if not isinstance(wait, (int, float)) or (
            isinstance(wait, float) and math.isnan(wait)
        ):
            wait = 0
        wait = max(int(wait), 0)  # 음수는 0으로 취급

        if options is None:
            options = DebouncedOptions()

        # max_wait 정규화: max_wait < wait이면 wait로 조정
        max_wait = options.max_wait
        if max_wait is not None:
            if not isinstance(max_wait, (int, float)) or (
                isinstance(max_wait, float) and math.isnan(max_wait)
            ):
                max_wait = None
            else:
                max_wait = max(int(max_wait), wait)

        self._fn = fn
        self._wait: int = wait  # ms
        self._leading = options.leading
        self._trailing = options.trailing
        self._max_wait: Optional[int] = max_wait  # ms

        # --- 내부 상태 ---
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        self._max_timer: Optional[threading.Timer] = None
        self._last_args: Optional[tuple] = None
        self._last_kwargs: Optional[dict] = None
        self._last_call_time_ms: Optional[int] = None  # 마지막 호출 시각 (ms)
        self._first_call_time_ms: Optional[int] = None  # 첫 호출 시각 (ms)
        self._pending = False
        self._leading_executed = False  # leading 실행 여부

        # 시간 함수 (ms 단위 반환). 테스트에서 교체 가능.
        self._time_func_ms: Callable[[], int] = lambda: int(time.monotonic() * 1000)

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        with self._lock:
            now_ms = self._time_func_ms()
            self._last_args = args
            self._last_kwargs = kwargs
            self._last_call_time_ms = now_ms

            is_first_call = not self._pending

            # 처음 호출 시 first_call_time 기록
            if is_first_call:
                self._first_call_time_ms = now_ms
                self._leading_executed = False

            self._pending = True

            # leading 모드: 첫 호출 시 즉시 실행
            if self._leading and is_first_call:
                self._leading_executed = True
                self._invoke_fn(args, kwargs)

            # 기존 trailing 타이머 취소 후 재설정
            self._cancel_timer()
            self._timer = threading.Timer(
                self._wait / 1000.0, self._on_trailing_timeout
            )
            self._timer.daemon = True
            self._timer.start()

            # max_wait 타이머: 첫 호출 시에만 설정
            if self._max_wait is not None and is_first_call:
                self._cancel_max_timer()
                self._max_timer = threading.Timer(
                    self._max_wait / 1000.0, self._on_max_wait_timeout
                )
                self._max_timer.daemon = True
                self._max_timer.start()

    def cancel(self) -> None:
        """대기 중인 호출을 취소한다."""
        with self._lock:
            self._cancel_timer()
            self._cancel_max_timer()
            self._reset_state()

    def flush(self) -> Any:
        """대기 중인 호출을 즉시 실행하고 결과를 반환한다."""
        with self._lock:
            if not self._pending or self._last_args is None:
                return None

            self._cancel_timer()
            self._cancel_max_timer()

            args = self._last_args
            kwargs = self._last_kwargs or {}
            result = self._invoke_fn(args, kwargs)
            self._reset_state()
            return result

    def pending(self) -> bool:
        """현재 대기 중인 호출이 있는지 반환한다."""
        with self._lock:
            return self._pending

    # --- Private methods ---

    def _on_trailing_timeout(self) -> None:
        """trailing 타이머 만료 시 호출."""
        with self._lock:
            if not self._pending:
                return

            self._cancel_max_timer()

            if self._trailing:
                # leading+trailing에서 호출이 1번만 있었으면 trailing 실행하지 않음
                if (
                    self._leading_executed
                    and self._first_call_time_ms == self._last_call_time_ms
                ):
                    self._reset_state()
                    return
                args = self._last_args
                kwargs = self._last_kwargs or {}
                self._invoke_fn(args, kwargs)

            self._reset_state()

    def _on_max_wait_timeout(self) -> None:
        """max_wait 타이머 만료 시 호출 (강제 실행)."""
        with self._lock:
            if not self._pending:
                return

            # trailing 타이머 리셋
            self._cancel_timer()

            args = self._last_args
            kwargs = self._last_kwargs or {}
            now_ms = self._time_func_ms()

            # max_wait 강제 실행
            self._invoke_fn(args, kwargs)

            # max_wait 실행 후 새로운 대기 주기 시작
            self._first_call_time_ms = self._time_func_ms()
            self._leading_executed = True  # 이미 실행했으므로 leading 취급

            # 새 trailing 타이머: 마지막 호출 시점으로부터의 남은 대기 시간 (정수 ms 연산)
            if self._last_call_time_ms is not None:
                remaining_ms = (self._last_call_time_ms + self._wait) - now_ms
                remaining_ms = max(remaining_ms, 0)
            else:
                remaining_ms = self._wait

            self._timer = threading.Timer(
                remaining_ms / 1000.0, self._on_trailing_timeout
            )
            self._timer.daemon = True
            self._timer.start()

            # max_wait 타이머는 재설정하지 않음 (새로운 호출이 와야 재시작)
            self._max_timer = None

    def _invoke_fn(self, args: tuple, kwargs: dict) -> Any:
        """fn을 실행한다. 예외 발생 시 상태를 초기화하고 전파한다."""
        try:
            return self._fn(*args, **kwargs)
        except Exception:
            self._cancel_timer()
            self._cancel_max_timer()
            self._reset_state()
            raise

    def _cancel_timer(self) -> None:
        """trailing 타이머를 취소한다."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _cancel_max_timer(self) -> None:
        """max_wait 타이머를 취소한다."""
        if self._max_timer is not None:
            self._max_timer.cancel()
            self._max_timer = None

    def _reset_state(self) -> None:
        """내부 상태를 초기화한다."""
        self._pending = False
        self._last_args = None
        self._last_kwargs = None
        self._last_call_time_ms = None
        self._first_call_time_ms = None
        self._leading_executed = False


def debounce(
    fn: Callable[..., Any],
    wait: int = 0,
    options: Optional[DebouncedOptions] = None,
) -> DebouncedFunction:
    """
    debounce 팩토리 함수.

    Args:
        fn: 디바운스할 대상 callable
        wait: 지연 시간 (밀리초)
        options: DebouncedOptions

    Returns:
        DebouncedFunction
    """
    return DebouncedFunction(fn, wait, options)
