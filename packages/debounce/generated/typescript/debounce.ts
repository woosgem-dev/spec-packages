// =============================================================================
// debounce v1.1.0
// Generated from debounce.spec.yaml
// =============================================================================

export interface DebouncedOptions {
  /** 대기 시작 시 즉시 실행 (첫 호출에 실행) */
  leading?: boolean;
  /** 대기 종료 후 실행 (마지막 호출로 실행) */
  trailing?: boolean;
  /** 최대 대기 시간. 이 시간이 지나면 강제 실행. */
  maxWait?: number | undefined;
}

export interface DebouncedFunction<T extends (...args: never[]) => unknown> {
  /** 디바운스된 호출 */
  (...args: Parameters<T>): void;
  /** 대기 중인 호출을 취소한다 */
  cancel(): void;
  /** 대기 중인 호출을 즉시 실행하고 결과를 반환한다 */
  flush(): ReturnType<T> | undefined;
  /** 현재 대기 중인 호출이 있는지 반환한다 */
  pending(): boolean;
}

export function debounce<T extends (...args: never[]) => unknown>(
  fn: T,
  wait: number,
  options?: DebouncedOptions,
): DebouncedFunction<T> {
  // Error handling: fn이 callable이 아니면 즉시 에러
  if (typeof fn !== 'function') {
    throw new TypeError('Expected a function');
  }

  // wait가 숫자가 아니거나 NaN이면 0으로 취급, 음수도 0으로
  let waitMs = typeof wait === 'number' && !Number.isNaN(wait) ? wait : 0;
  if (waitMs < 0) {
    waitMs = 0;
  }

  const leading = options?.leading ?? false;
  const trailing = options?.trailing ?? true;

  // max_wait 처리: max_wait < wait이면 wait 값으로 조정
  let maxWait: number | undefined = options?.maxWait ?? undefined;
  if (maxWait !== undefined) {
    if (maxWait < waitMs) {
      maxWait = waitMs;
    }
  }

  let timerId: ReturnType<typeof setTimeout> | undefined;
  let maxTimerId: ReturnType<typeof setTimeout> | undefined;
  let lastArgs: Parameters<T> | undefined;
  let lastResult: ReturnType<T> | undefined;
  let lastCallTime: number | undefined;
  let firstCallTime: number | undefined;
  let isPending = false;
  // leading이 호출된 직후인지 추적 (단일 호출 시 trailing 중복 방지)
  let leadingInvoked = false;
  // 호출이 여러번 발생했는지 (leading 이후 추가 호출이 있었는지)
  let hasSubsequentCalls = false;

  function invokeFunc(): ReturnType<T> {
    const args = lastArgs!;
    // 내부 상태 초기화
    lastArgs = undefined;
    lastCallTime = undefined;
    firstCallTime = undefined;
    isPending = false;
    leadingInvoked = false;
    hasSubsequentCalls = false;

    clearTimers();

    // fn 실행 - 예외가 발생하면 그대로 전파
    const result = (fn as (...args: Parameters<T>) => ReturnType<T>)(...args);
    lastResult = result;
    return result;
  }

  function clearTimers(): void {
    if (timerId !== undefined) {
      clearTimeout(timerId);
      timerId = undefined;
    }
    if (maxTimerId !== undefined) {
      clearTimeout(maxTimerId);
      maxTimerId = undefined;
    }
  }

  function trailingEdge(): void {
    timerId = undefined;

    // trailing 실행 조건:
    // 1. trailing이 true여야 함
    // 2. 대기 중인 인자가 있어야 함
    // 3. leading + trailing 모드에서 단일 호출인 경우 실행하지 않음
    if (trailing && lastArgs !== undefined) {
      if (leadingInvoked && !hasSubsequentCalls) {
        // leading으로 이미 실행했고, 추가 호출이 없었으면 trailing 스킵
        lastArgs = undefined;
        lastCallTime = undefined;
        firstCallTime = undefined;
        isPending = false;
        leadingInvoked = false;
        hasSubsequentCalls = false;
        clearTimers();
        return;
      }
      invokeFunc();
    } else {
      // trailing이 false이거나 args가 없으면 정리만
      lastArgs = undefined;
      lastCallTime = undefined;
      firstCallTime = undefined;
      isPending = false;
      leadingInvoked = false;
      hasSubsequentCalls = false;
      clearTimers();
    }
  }

  function maxWaitExpired(): void {
    maxTimerId = undefined;
    if (lastArgs !== undefined) {
      // maxWait에 의한 강제 실행
      const now = Date.now();
      const args = lastArgs;
      const savedLastCallTime = lastCallTime;

      // 타이머 정리
      if (timerId !== undefined) {
        clearTimeout(timerId);
        timerId = undefined;
      }

      lastArgs = undefined;
      lastCallTime = undefined;
      firstCallTime = undefined;
      leadingInvoked = false;
      hasSubsequentCalls = false;

      const result = (fn as (...args: Parameters<T>) => ReturnType<T>)(...args);
      lastResult = result;

      // maxWait 실행 후에도 trailing 대기를 유지한다.
      // trailing은 "마지막 호출 시점 + wait"에 실행되어야 한다.
      // remaining = wait - (now - lastCallTime)
      const elapsed = savedLastCallTime !== undefined ? now - savedLastCallTime : 0;
      const remainingWait = Math.max(waitMs - elapsed, 0);

      lastArgs = args;
      isPending = true;
      firstCallTime = now;
      leadingInvoked = false;
      hasSubsequentCalls = false;

      timerId = setTimeout(trailingEdge, remainingWait);

      if (maxWait !== undefined) {
        maxTimerId = setTimeout(maxWaitExpired, maxWait);
      }
    }
  }

  const debounced = function (this: unknown, ...args: Parameters<T>): void {
    const now = Date.now();
    lastArgs = args;
    lastCallTime = now;

    const isFirstCall = !isPending;

    if (isFirstCall) {
      firstCallTime = now;
      isPending = true;
      leadingInvoked = false;
      hasSubsequentCalls = false;

      if (leading) {
        leadingInvoked = true;
        // leading 즉시 실행 - 하지만 lastArgs는 유지해야 trailing 판단 가능
        const result = (fn as (...args: Parameters<T>) => ReturnType<T>)(...args);
        lastResult = result;
      }

      // trailing 타이머 시작
      timerId = setTimeout(trailingEdge, waitMs);

      // maxWait 타이머 시작
      if (maxWait !== undefined) {
        maxTimerId = setTimeout(maxWaitExpired, maxWait);
      }
    } else {
      // 재호출: 타이머 리셋
      hasSubsequentCalls = true;

      if (timerId !== undefined) {
        clearTimeout(timerId);
      }
      timerId = setTimeout(trailingEdge, waitMs);
      // maxWait 타이머는 리셋하지 않음 (첫 호출 기준)
    }
  } as DebouncedFunction<T>;

  debounced.cancel = function (): void {
    clearTimers();
    lastArgs = undefined;
    lastCallTime = undefined;
    firstCallTime = undefined;
    isPending = false;
    leadingInvoked = false;
    hasSubsequentCalls = false;
  };

  debounced.flush = function (): ReturnType<T> | undefined {
    if (!isPending || lastArgs === undefined) {
      return undefined;
    }
    return invokeFunc();
  };

  debounced.pending = function (): boolean {
    return isPending;
  };

  return debounced;
}
