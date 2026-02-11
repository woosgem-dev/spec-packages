"""
throttle - spec-packages Implementation (Python)

Spec: throttle v1.0.0
Purpose: Limits invocations to at most once per wait interval.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional, TypeVar

T = TypeVar("T")


@dataclass
class ThrottledOptions:
    """Throttle options."""

    leading: bool = True
    trailing: bool = True


class ThrottledFunction:
    """
    Throttled callable.

    Accepts the same parameters as the original fn.
    Provides cancel, flush, and pending methods.
    """

    def __init__(
        self,
        fn: Callable[..., Any],
        wait: int,
        options: Optional[ThrottledOptions] = None,
    ) -> None:
        # --- Input validation ---
        if not callable(fn):
            raise TypeError(f"Expected a callable, got {type(fn).__name__}")

        # Normalize wait: non-numeric or NaN → 0, negative → 0
        if not isinstance(wait, (int, float)) or (
            isinstance(wait, float) and math.isnan(wait)
        ):
            wait = 0
        wait = max(int(wait), 0)

        if options is None:
            options = ThrottledOptions()

        self._fn = fn
        self._wait: int = wait  # ms
        self._leading = options.leading
        self._trailing = options.trailing

        # --- Internal state ---
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        self._last_args: Optional[tuple] = None
        self._last_kwargs: Optional[dict] = None
        self._pending = False
        self._leading_executed = False
        self._has_trailing_args = False

        # Time function (returns ms). Replaceable for testing.
        self._time_func_ms: Callable[[], int] = lambda: int(time.monotonic() * 1000)

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        with self._lock:
            self._last_args = args
            self._last_kwargs = kwargs

            is_first_call = not self._pending

            if is_first_call:
                self._pending = True
                self._leading_executed = False
                self._has_trailing_args = False

                if self._leading:
                    self._leading_executed = True
                    self._invoke_fn(args, kwargs)

                # Trailing timer (does NOT reset on subsequent calls)
                self._cancel_timer()
                self._timer = threading.Timer(
                    self._wait / 1000.0, self._on_trailing_timeout
                )
                self._timer.daemon = True
                self._timer.start()
            else:
                # Subsequent call: update args only, don't reset timer
                self._has_trailing_args = True

    def cancel(self) -> None:
        """Cancel pending trailing invocation."""
        with self._lock:
            self._cancel_timer()
            self._reset_state()

    def flush(self) -> Any:
        """Immediately invoke pending trailing call and return its result."""
        with self._lock:
            if not self._pending or self._last_args is None:
                return None

            # Leading already handled the only call, nothing to flush
            if self._leading_executed and not self._has_trailing_args:
                self._reset_state()
                return None

            self._cancel_timer()
            args = self._last_args
            kwargs = self._last_kwargs or {}
            result = self._invoke_fn(args, kwargs)
            self._reset_state()
            return result

    def pending(self) -> bool:
        """Whether the throttle period is currently active."""
        with self._lock:
            return self._pending

    # --- Private methods ---

    def _on_trailing_timeout(self) -> None:
        """Called when the trailing timer expires."""
        with self._lock:
            if not self._pending:
                return

            if self._trailing and self._last_args is not None:
                # Skip trailing if leading handled the only call
                if self._leading_executed and not self._has_trailing_args:
                    self._reset_state()
                    return
                args = self._last_args
                kwargs = self._last_kwargs or {}
                self._invoke_fn(args, kwargs)

            self._reset_state()

    def _invoke_fn(self, args: tuple, kwargs: dict) -> Any:
        """Invoke fn. On exception, reset state and propagate."""
        try:
            return self._fn(*args, **kwargs)
        except Exception:
            self._cancel_timer()
            self._reset_state()
            raise

    def _cancel_timer(self) -> None:
        """Cancel the trailing timer."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _reset_state(self) -> None:
        """Reset internal state."""
        self._pending = False
        self._last_args = None
        self._last_kwargs = None
        self._leading_executed = False
        self._has_trailing_args = False


def throttle(
    fn: Callable[..., Any],
    wait: int = 0,
    options: Optional[ThrottledOptions] = None,
) -> ThrottledFunction:
    """
    throttle factory function.

    Args:
        fn: Target callable to throttle
        wait: Throttle interval (milliseconds)
        options: ThrottledOptions

    Returns:
        ThrottledFunction
    """
    return ThrottledFunction(fn, wait, options)
