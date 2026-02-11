// =============================================================================
// throttle v1.0.0 - Test Suite
// Generated from throttle.spec.yaml (T1~T15)
// =============================================================================

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { throttle } from './throttle';

describe('throttle', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  // ---------------------------------------------------------------------------
  // T1 - 기본 스로틀 (leading + trailing)
  // covers: [default_behavior]
  // ---------------------------------------------------------------------------
  it('T1 - 기본 스로틀 (leading + trailing)', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 60
    vi.advanceTimersByTime(30);
    throttled(3);

    // wait_until: 200
    vi.advanceTimersByTime(140);

    expect(fn).toHaveBeenCalledTimes(2);
    expect(callLog).toEqual([
      { args: [1], at: 0 },
      { args: [3], at: 100 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T2 - leading only
  // covers: [leading_mode]
  // ---------------------------------------------------------------------------
  it('T2 - leading only', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100, { leading: true, trailing: false });

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 60
    vi.advanceTimersByTime(30);
    throttled(3);

    // wait_until: 200
    vi.advanceTimersByTime(140);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(1);
  });

  // ---------------------------------------------------------------------------
  // T3 - trailing only
  // covers: [trailing_mode]
  // ---------------------------------------------------------------------------
  it('T3 - trailing only', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const throttled = throttle(fn, 100, { leading: false, trailing: true });

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 60
    vi.advanceTimersByTime(30);
    throttled(3);

    // wait_until: 200
    vi.advanceTimersByTime(140);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(callLog).toEqual([
      { args: [3], at: 100 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T4 - leading + trailing, 단일 호출
  // covers: [leading_mode, E4]
  // ---------------------------------------------------------------------------
  it('T4 - leading + trailing, 단일 호출', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100, { leading: true, trailing: true });

    // at: 0
    throttled(1);

    // wait_until: 200
    vi.advanceTimersByTime(200);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(1);
  });

  // ---------------------------------------------------------------------------
  // T5 - 여러 스로틀 주기
  // covers: [default_behavior, timer_no_reset]
  // ---------------------------------------------------------------------------
  it('T5 - 여러 스로틀 주기', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const throttled = throttle(fn, 100);

    // 주기 1
    throttled(1);             // at: 0 - leading
    vi.advanceTimersByTime(50);
    throttled(2);             // at: 50 - trailing args
    vi.advanceTimersByTime(150);  // at: 200 - trailing fires at 100

    // 주기 2
    throttled(3);             // at: 200 - leading
    vi.advanceTimersByTime(200);  // at: 400 - trailing (단일 호출, 스킵)

    expect(fn).toHaveBeenCalledTimes(3);
    expect(callLog).toEqual([
      { args: [1], at: 0 },
      { args: [2], at: 100 },
      { args: [3], at: 200 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T6 - cancel로 trailing 실행 방지
  // covers: [cancel]
  // ---------------------------------------------------------------------------
  it('T6 - cancel로 trailing 실행 방지', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 50 - cancel
    vi.advanceTimersByTime(20);
    throttled.cancel();

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(1);
  });

  // ---------------------------------------------------------------------------
  // T7 - cancel 후 재호출
  // covers: [cancel]
  // ---------------------------------------------------------------------------
  it('T7 - cancel 후 재호출', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 50 - cancel
    vi.advanceTimersByTime(50);
    throttled.cancel();

    // at: 80 - 새 주기
    vi.advanceTimersByTime(30);
    throttled(2);

    // wait_until: 200
    vi.advanceTimersByTime(120);

    expect(fn).toHaveBeenCalledTimes(2);
    expect(callLog).toEqual([
      { args: [1], at: 0 },
      { args: [2], at: 80 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T8 - flush 동작
  // covers: [flush]
  // ---------------------------------------------------------------------------
  it('T8 - flush 동작', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 50 - flush
    vi.advanceTimersByTime(20);
    throttled.flush();

    expect(fn).toHaveBeenCalledTimes(2);
    expect(callLog).toEqual([
      { args: [1], at: 0 },
      { args: [2], at: 50 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T9 - flush 후 trailing 중복 방지
  // covers: [flush, E5]
  // ---------------------------------------------------------------------------
  it('T9 - flush 후 trailing 중복 방지', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 30
    vi.advanceTimersByTime(30);
    throttled(2);

    // at: 50 - flush
    vi.advanceTimersByTime(20);
    throttled.flush();

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(2);
  });

  // ---------------------------------------------------------------------------
  // T10 - cancel 후 flush
  // covers: [cancel, flush, E6]
  // ---------------------------------------------------------------------------
  it('T10 - cancel 후 flush', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100);

    // at: 0
    throttled(1);

    // at: 50 - cancel
    vi.advanceTimersByTime(50);
    throttled.cancel();

    // at: 60 - flush (nothing to flush)
    vi.advanceTimersByTime(10);
    throttled.flush();

    expect(fn).toHaveBeenCalledTimes(1);
  });

  // ---------------------------------------------------------------------------
  // T11 - pending 상태
  // covers: [pending]
  // ---------------------------------------------------------------------------
  it('T11 - pending 상태', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100);
    const pendingResults: boolean[] = [];

    // at: 0 - check_pending
    pendingResults.push(throttled.pending());

    // at: 10
    vi.advanceTimersByTime(10);
    throttled(1);

    // at: 20 - check_pending
    vi.advanceTimersByTime(10);
    pendingResults.push(throttled.pending());

    // wait_until: 120
    vi.advanceTimersByTime(100);

    // at: 120 - check_pending
    pendingResults.push(throttled.pending());

    expect(pendingResults).toEqual([false, true, false]);
  });

  // ---------------------------------------------------------------------------
  // T12 - wait가 0일 때
  // covers: [E1]
  // ---------------------------------------------------------------------------
  it('T12 - wait가 0일 때', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 0);

    // at: 0
    throttled(1);
    throttled(2);

    // wait_until: 1
    vi.advanceTimersByTime(1);

    expect(fn).toHaveBeenCalledTimes(2);
  });

  // ---------------------------------------------------------------------------
  // T13 - leading false + trailing false
  // covers: [E3]
  // ---------------------------------------------------------------------------
  it('T13 - leading false + trailing false', () => {
    const fn = vi.fn();
    const throttled = throttle(fn, 100, {
      leading: false,
      trailing: false,
    });

    // at: 0
    throttled(1);

    // at: 50
    vi.advanceTimersByTime(50);
    throttled(2);

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(0);
  });

  // ---------------------------------------------------------------------------
  // T14 - fn이 callable이 아닌 경우
  // covers: [error_handling, E7]
  // ---------------------------------------------------------------------------
  it('T14 - fn이 callable이 아닌 경우', () => {
    expect(() => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      throttle(42 as any, 100);
    }).toThrow(TypeError);
  });

  // ---------------------------------------------------------------------------
  // T15 - fn 실행 중 예외
  // covers: [error_handling, E8]
  // ---------------------------------------------------------------------------
  it('T15 - fn 실행 중 예외 (leading)', () => {
    const fn = vi.fn().mockImplementation(() => {
      throw new Error('fn error');
    });
    const throttled = throttle(fn, 100);

    // leading 실행 시 예외가 즉시 전파된다
    expect(() => {
      throttled(1);
    }).toThrow('fn error');

    // 예외 후 pending은 false
    expect(throttled.pending()).toBe(false);
  });
});
