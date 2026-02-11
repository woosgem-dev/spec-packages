// =============================================================================
// throttle v1.0.0
// Generated from throttle.spec.yaml
// =============================================================================

export interface ThrottledOptions {
  /** 스로틀 주기 시작 시 즉시 실행 (첫 호출에 실행) */
  leading?: boolean;
  /** 스로틀 주기 종료 후 실행 (마지막 호출로 실행) */
  trailing?: boolean;
}

export interface ThrottledFunction<T extends (...args: never[]) => unknown> {
  /** 스로틀된 호출 */
  (...args: Parameters<T>): void;
  /** 대기 중인 trailing 호출을 취소한다 */
  cancel(): void;
  /** 대기 중인 trailing 호출을 즉시 실행하고 결과를 반환한다 */
  flush(): ReturnType<T> | undefined;
  /** 현재 스로틀 주기가 활성 상태인지 반환한다 */
  pending(): boolean;
}

export function throttle<T extends (...args: never[]) => unknown>(
  fn: T,
  wait: number,
  options?: ThrottledOptions,
): ThrottledFunction<T> {
  // Error handling: fn이 callable이 아니면 즉시 에러
  if (typeof fn !== 'function') {
    throw new TypeError('Expected a function');
  }

  // wait 정규화: 숫자가 아니거나 NaN이면 0, 음수도 0
  let waitMs = typeof wait === 'number' && !Number.isNaN(wait) ? wait : 0;
  if (waitMs < 0) {
    waitMs = 0;
  }

  const leading = options?.leading ?? true;
  const trailing = options?.trailing ?? true;

  let timerId: ReturnType<typeof setTimeout> | undefined;
  let lastArgs: Parameters<T> | undefined;
  let lastResult: ReturnType<T> | undefined;
  let isPending = false;
  let leadingInvoked = false;
  let hasTrailingArgs = false;

  function clearTimer(): void {
    if (timerId !== undefined) {
      clearTimeout(timerId);
      timerId = undefined;
    }
  }

  function resetState(): void {
    clearTimer();
    lastArgs = undefined;
    isPending = false;
    leadingInvoked = false;
    hasTrailingArgs = false;
  }

  function invokeFunc(): ReturnType<T> {
    const args = lastArgs!;
    resetState();
    // fn 실행 - 예외 발생 시 상태는 이미 초기화됨, 그대로 전파
    const result = (fn as (...args: Parameters<T>) => ReturnType<T>)(...args);
    lastResult = result;
    return result;
  }

  function trailingEdge(): void {
    timerId = undefined;

    if (trailing && lastArgs !== undefined) {
      // leading + trailing 모드에서 단일 호출이면 trailing 스킵
      if (leadingInvoked && !hasTrailingArgs) {
        resetState();
        return;
      }
      invokeFunc();
    } else {
      resetState();
    }
  }

  const throttled = function (this: unknown, ...args: Parameters<T>): void {
    lastArgs = args;

    const isFirstCall = !isPending;

    if (isFirstCall) {
      isPending = true;
      leadingInvoked = false;
      hasTrailingArgs = false;

      if (leading) {
        leadingInvoked = true;
        try {
          const result = (fn as (...args: Parameters<T>) => ReturnType<T>)(...args);
          lastResult = result;
        } catch (e) {
          resetState();
          throw e;
        }
      }

      // trailing 타이머 시작 (후속 호출이 와도 리셋하지 않음)
      timerId = setTimeout(trailingEdge, waitMs);
    } else {
      // 후속 호출: 인자만 갱신, 타이머 리셋 안 함
      hasTrailingArgs = true;
    }
  } as ThrottledFunction<T>;

  throttled.cancel = function (): void {
    resetState();
  };

  throttled.flush = function (): ReturnType<T> | undefined {
    if (!isPending || lastArgs === undefined) {
      return undefined;
    }
    // leading으로 이미 실행했고 후속 호출이 없으면, 실행할 것이 없다
    if (leadingInvoked && !hasTrailingArgs) {
      resetState();
      return undefined;
    }
    return invokeFunc();
  };

  throttled.pending = function (): boolean {
    return isPending;
  };

  return throttled;
}
