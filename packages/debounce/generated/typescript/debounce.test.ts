// =============================================================================
// debounce v1.1.0 - Test Suite
// Generated from debounce.spec.yaml (T1~T16)
// =============================================================================

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { debounce } from './debounce';

describe('debounce', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  // ---------------------------------------------------------------------------
  // T1 - 기본 trailing 디바운스
  // covers: [trailing_default]
  // ---------------------------------------------------------------------------
  it('T1 - 기본 trailing 디바운스', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 30
    vi.advanceTimersByTime(30);
    debounced(2);

    // at: 60
    vi.advanceTimersByTime(30);
    debounced(3);

    // wait_until: 160
    vi.advanceTimersByTime(100);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(3);
  });

  // ---------------------------------------------------------------------------
  // T2 - leading 모드
  // covers: [leading_mode]
  // ---------------------------------------------------------------------------
  it('T2 - leading 모드', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100, { leading: true, trailing: false });

    // at: 0
    debounced(1);

    // at: 30
    vi.advanceTimersByTime(30);
    debounced(2);

    // at: 60
    vi.advanceTimersByTime(30);
    debounced(3);

    // wait_until: 200
    vi.advanceTimersByTime(140);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(1);
  });

  // ---------------------------------------------------------------------------
  // T3 - leading + trailing 모드
  // covers: [leading_mode]
  // ---------------------------------------------------------------------------
  it('T3 - leading + trailing 모드', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const debounced = debounce(fn, 100, { leading: true, trailing: true });

    // at: 0
    debounced('a');

    // at: 30
    vi.advanceTimersByTime(30);
    debounced('b');

    // at: 60
    vi.advanceTimersByTime(30);
    debounced('c');

    // wait_until: 200
    vi.advanceTimersByTime(140);

    expect(fn).toHaveBeenCalledTimes(2);
    expect(callLog).toEqual([
      { args: ['a'], at: 0 },
      { args: ['c'], at: 160 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T4 - leading + trailing, 단일 호출
  // covers: [leading_mode, E10]
  // ---------------------------------------------------------------------------
  it('T4 - leading + trailing, 단일 호출', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100, { leading: true, trailing: true });

    // at: 0
    debounced(1);

    // wait_until: 200
    vi.advanceTimersByTime(200);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(1);
  });

  // ---------------------------------------------------------------------------
  // T5 - max_wait 강제 실행
  // covers: [max_wait]
  // ---------------------------------------------------------------------------
  it('T5 - max_wait 강제 실행', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const debounced = debounce(fn, 100, { maxWait: 150 });

    // at: 0
    debounced(1);

    // at: 50
    vi.advanceTimersByTime(50);
    debounced(2);

    // at: 100
    vi.advanceTimersByTime(50);
    debounced(3);

    // at: 140
    vi.advanceTimersByTime(40);
    debounced(4);

    // wait_until: 300
    vi.advanceTimersByTime(160);

    expect(fn).toHaveBeenCalledTimes(2);
    expect(callLog).toEqual([
      { args: [4], at: 150 },
      { args: [4], at: 240 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T6 - max_wait + leading 조합
  // covers: [max_wait, leading_mode]
  // ---------------------------------------------------------------------------
  it('T6 - max_wait + leading 조합', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const debounced = debounce(fn, 100, {
      leading: true,
      trailing: true,
      maxWait: 150,
    });

    // at: 0
    debounced(1);

    // at: 50
    vi.advanceTimersByTime(50);
    debounced(2);

    // at: 100
    vi.advanceTimersByTime(50);
    debounced(3);

    // at: 140
    vi.advanceTimersByTime(40);
    debounced(4);

    // wait_until: 300
    vi.advanceTimersByTime(160);

    expect(fn).toHaveBeenCalledTimes(3);
    expect(callLog).toEqual([
      { args: [1], at: 0 },
      { args: [4], at: 150 },
      { args: [4], at: 240 },
    ]);
  });

  // ---------------------------------------------------------------------------
  // T7 - cancel 동작
  // covers: [cancel]
  // ---------------------------------------------------------------------------
  it('T7 - cancel 동작', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 50 - cancel
    vi.advanceTimersByTime(50);
    debounced.cancel();

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(0);
  });

  // ---------------------------------------------------------------------------
  // T8 - cancel 후 재호출
  // covers: [cancel]
  // ---------------------------------------------------------------------------
  it('T8 - cancel 후 재호출', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 50 - cancel
    vi.advanceTimersByTime(50);
    debounced.cancel();

    // at: 80
    vi.advanceTimersByTime(30);
    debounced(2);

    // wait_until: 200
    vi.advanceTimersByTime(120);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(callLog).toEqual([{ args: [2], at: 180 }]);
  });

  // ---------------------------------------------------------------------------
  // T9 - flush 동작
  // covers: [flush]
  // ---------------------------------------------------------------------------
  it('T9 - flush 동작', () => {
    const fn = vi.fn();
    const callLog: { args: unknown[]; at: number }[] = [];
    const start = Date.now();

    fn.mockImplementation((...args: unknown[]) => {
      callLog.push({ args, at: Date.now() - start });
    });

    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 50 - flush
    vi.advanceTimersByTime(50);
    debounced.flush();

    expect(fn).toHaveBeenCalledTimes(1);
    expect(callLog).toEqual([{ args: [1], at: 50 }]);
  });

  // ---------------------------------------------------------------------------
  // T10 - flush 후 trailing 중복 방지
  // covers: [flush, E5]
  // ---------------------------------------------------------------------------
  it('T10 - flush 후 trailing 중복 방지', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 50 - flush
    vi.advanceTimersByTime(50);
    debounced.flush();

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(1);
  });

  // ---------------------------------------------------------------------------
  // T11 - cancel 후 flush
  // covers: [cancel, flush, E6]
  // ---------------------------------------------------------------------------
  it('T11 - cancel 후 flush', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // at: 50 - cancel
    vi.advanceTimersByTime(50);
    debounced.cancel();

    // at: 60 - flush
    vi.advanceTimersByTime(10);
    debounced.flush();

    expect(fn).toHaveBeenCalledTimes(0);
  });

  // ---------------------------------------------------------------------------
  // T12 - pending 상태
  // covers: [pending]
  // ---------------------------------------------------------------------------
  it('T12 - pending 상태', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100);
    const pendingResults: boolean[] = [];

    // at: 0 - check_pending
    pendingResults.push(debounced.pending());

    // at: 10
    vi.advanceTimersByTime(10);
    debounced(1);

    // at: 20 - check_pending
    vi.advanceTimersByTime(10);
    pendingResults.push(debounced.pending());

    // wait_until: 120
    vi.advanceTimersByTime(100);

    // at: 120 - check_pending
    pendingResults.push(debounced.pending());

    expect(pendingResults).toEqual([false, true, false]);
  });

  // ---------------------------------------------------------------------------
  // T13 - wait가 0일 때
  // covers: [E1]
  // ---------------------------------------------------------------------------
  it('T13 - wait가 0일 때', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 0);

    // at: 0
    debounced(1);
    debounced(2);

    // wait_until: 1
    vi.advanceTimersByTime(1);

    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith(2);
  });

  // ---------------------------------------------------------------------------
  // T14 - leading false + trailing false
  // covers: [E3]
  // ---------------------------------------------------------------------------
  it('T14 - leading false + trailing false', () => {
    const fn = vi.fn();
    const debounced = debounce(fn, 100, {
      leading: false,
      trailing: false,
    });

    // at: 0
    debounced(1);

    // at: 50
    vi.advanceTimersByTime(50);
    debounced(2);

    // wait_until: 200
    vi.advanceTimersByTime(150);

    expect(fn).toHaveBeenCalledTimes(0);
  });

  // ---------------------------------------------------------------------------
  // T15 - fn이 callable이 아닌 경우
  // covers: [error_handling, E8]
  // ---------------------------------------------------------------------------
  it('T15 - fn이 callable이 아닌 경우', () => {
    expect(() => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      debounce(42 as any, 100);
    }).toThrow(TypeError);
  });

  // ---------------------------------------------------------------------------
  // T16 - fn 실행 중 예외
  // covers: [error_handling, E9]
  // ---------------------------------------------------------------------------
  it('T16 - fn 실행 중 예외', () => {
    const fn = vi.fn().mockImplementation(() => {
      throw new Error('fn error');
    });
    const debounced = debounce(fn, 100);

    // at: 0
    debounced(1);

    // wait_until: 100 - fn이 실행되면서 예외 발생
    expect(() => {
      vi.advanceTimersByTime(100);
    }).toThrow('fn error');

    // 예외 후 pending은 false
    expect(debounced.pending()).toBe(false);
  });
});
