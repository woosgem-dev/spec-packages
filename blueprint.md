# spec-packages

> 언어 중립 스펙에서 멀티 언어 코드를 생성하는 패키지 시스템

## 개요

spec-packages는 소스코드 대신 **스펙(.yaml)**을 source of truth로 삼는 패키지 시스템이다. 하나의 스펙에서 여러 언어(TypeScript, Python, Go 등)의 구현체를 생성하고, 기존 패키지 생태계(npm, pypi 등)를 통해 배포한다.

소비자는 스펙의 존재를 몰라도 된다. 일반 npm/pip 패키지와 동일하게 사용한다. 스펙에서 직접 생성할 수도 있다.

### 핵심 아이디어

```
스펙 (.yaml)  →  코드 생성  →  언어별 구현체 + 테스트  →  기존 생태계 배포
     ↑                                                        ↓
유일한 "소스"                                        npm install / pip install
```

사람이 가전제품 스펙 시트를 보고 판단하듯, AI 에이전트가 스펙을 보고 코드를 생성한다. 세탁기 스펙 시트에 "C++로 짜세요"라고 안 써 있듯이, 이 스펙에도 특정 언어가 없다.

------

## 핵심 원칙

1. **Specs Are Source** -- 스펙이 유일한 소스, 코드는 산출물
2. **Language Neutral** -- 스펙은 특정 언어/프레임워크에 종속되지 않는다
3. **Pre-built First** -- 빌드된 코드가 있으면 생성하지 않고 가져다 쓴다
4. **Verify I/O, Ignore Internals** -- 입출력만 검증, 내부 구현은 무관
5. **Coexist With Ecosystem** -- 기존 패키지 매니저(npm, pip 등)와 공존하며 점진적 전환
6. **Cache Aggressively** -- 한 번 생성 + 검증된 코드는 재사용

------

## 패키지 구조

스펙이 source of truth다. 현실적으로 소스코드가 있어야 import가 되므로, 빌드된 코드를 함께 배포한다.

```
debounce/
  manifest.yaml              # 패키지 메타데이터 + 빌드 상태
  debounce.spec.yaml         # 동작 명세 (유일한 "소스", 언어 중립)
  generated/                 # 스펙에서 생성된 소스코드
    typescript/
      debounce.ts            # TS 구현체
      debounce.test.ts       # TS 테스트
    python/
      debounce.py            # Python 구현체
      test_debounce.py       # Python 테스트
    go/                      # (planned)
    ...
```

C 라이브러리가 소스코드 + 플랫폼별 바이너리를 함께 배포하듯,
spec-packages는 스펙 + 언어별 생성 코드를 함께 배포한다.

| 기존 생태계 비유 | spec-packages |
|---|---|
| C 소스코드 | spec.yaml |
| 플랫폼별 바이너리 (x86, arm) | 언어별 생성 코드 (ts, py, go) |
| `npm publish` / `pip publish` | 스펙 + 빌드된 코드 배포 |

------

## 언어 중립 타입 표기

스펙의 타입은 특정 언어 문법이 아닌 의사 표기법(pseudo notation)을 사용한다. 코드 생성 시 각 언어의 타입 시스템에 맞게 변환한다.

| 스펙 표기 | TypeScript | Python | Go |
|---|---|---|---|
| `string` | `string` | `str` | `string` |
| `integer` | `number` | `int` | `int` |
| `integer_ms` | `number` | `int` | `int64` |
| `boolean` | `boolean` | `bool` | `bool` |
| `callable` | `(...args) => any` | `Callable` | `func(...)` |
| `list<T>` | `T[]` | `List[T]` | `[]T` |
| `map<K, V>` | `Record<K, V>` | `Dict[K, V]` | `map[K]V` |
| `T \| none` | `T \| undefined` | `Optional[T]` | `*T` |
| `same_as(F)` | `Parameters<F>` | `ParamSpec` | 함수 시그니처 복사 |
| `return_type_of(F)` | `ReturnType<F>` | 제네릭 `T` | 반환 타입 추출 |
| `timestamp` | `Date` | `datetime` | `time.Time` |

------

## 스펙 포맷

### 유틸리티 스펙 예시 (시간 기반)

시간 기반 유틸리티는 타임라인 표기를 사용한다. `at` 값은 테스트 시작(t=0)으로부터의 절대 시간(ms)이며, 각 언어의 fake timer를 사용하여 검증한다.

```yaml
# packages/debounce/debounce.spec.yaml

spec:
  name: debounce
  purpose: 연속 호출을 지연시켜 마지막(또는 첫) 호출만 실행한다

signature:
  generics:
    F:
      constraint: callable
  input:
    - name: fn
      type: F
    - name: wait
      type: integer_ms
    - name: options
      type: DebouncedOptions
      optional: true

test_cases:
  - name: T1 - 기본 trailing 디바운스
    given:
      wait: 100
    when:
      - { call: [1], at: 0 }
      - { call: [2], at: 30 }
      - { call: [3], at: 60 }
      - { wait_until: 160 }
    then:
      call_count: 1
      called_with: [3]
      called_at: 160
```

### 로직 스펙 예시

```yaml
spec:
  name: cancelOrder
  purpose: 주문을 취소하고 재고를 복구한다

signature:
  input:
    - name: orderId
      type: string
    - name: reason
      type: string
      optional: true
  output:
    type: CancelResult
    shape:
      orderId: string
      status: "cancelled"
      restoredItems: list<Item>
      cancelledAt: timestamp

behavior:
  - "이미 취소된 주문이면 에러"
  - "배송 시작된 주문이면 에러"
  - "취소 성공 시 주문 상태를 cancelled로 변경"

edge_cases:
  - id: E1
    input: { orderId: "non-existent" }
    expect: "OrderNotFoundError"

test_cases:
  - name: "T1 - 정상 취소"
    given:
      order: { id: "ord-1", status: "confirmed", items: [{id: "p-1", qty: 2}] }
    when: { orderId: "ord-1", reason: "고객 변심" }
    then:
      output: { status: "cancelled", restoredItems: [{id: "p-1", qty: 2}] }
      side_effects:
        - "order.status == cancelled"
        - "product p-1 재고 +2"
```

------

## 패키지 Manifest

```yaml
# debounce/manifest.yaml

package:
  name: debounce
  version: 1.1.0
  description: 연속 호출을 지연시켜 마지막(또는 첫) 호출만 실행하는 유틸리티
  category: utils
  license: MIT

specs:
  - debounce.spec.yaml

exports:
  functions: [debounce]
  types: [DebouncedOptions, DebouncedFunction]

# 빌드 상태: 어떤 언어로 빌드되었고, 테스트를 통과했는지 추적
builds:
  typescript:
    status: available            # available | untested | failing | planned
    path: generated/typescript/debounce.ts
    test: generated/typescript/debounce.test.ts
    test_runner: vitest
    test_result: 16/16 passed
    spec_version: 1.1.0          # 이 빌드가 기반한 스펙 버전
    built_at: 2026-02-11
  python:
    status: available
    path: generated/python/debounce.py
    test: generated/python/test_debounce.py
    test_runner: pytest
    test_result: 22/22 passed
    spec_version: 1.1.0
    built_at: 2026-02-11
  go:
    status: planned

# 기존 패키지 매니저에 배포
distribution:
  registry: spec-packages
  npm: "@spec-pkg/debounce"
  pypi: "spec-pkg-debounce"
```

------

## 빌드 상태

| Status | 의미 | 사용 가능 여부 |
|---|---|---|
| `available` | 빌드 완료, 테스트 통과 | O |
| `untested` | 코드 생성됨, 테스트 미실행 | 주의 |
| `failing` | 코드 생성됨, 테스트 실패 | X |
| `planned` | 빌드 예정, 코드 아직 없음 | X |

`spec_version`으로 빌드 신선도를 추적한다. 스펙이 1.2.0으로 올라갔는데 빌드가 1.1.0 기반이면 재생성이 필요하다.

------

## 소비 방식

spec-packages의 소비 방식은 두 가지다.

| 방식 | 대상 | 설명 |
|---|---|---|
| **빌드된 코드 사용** | 대부분의 소비자 | `npm install @spec-pkg/debounce`처럼 기존 생태계를 통해 설치 |
| **스펙에서 직접 생성** | 지원 안 되는 언어, 커스텀 필요 시 | AI 에이전트가 스펙을 읽고 타겟 언어에 맞게 생성 |

빌드된 코드를 쓰는 소비자는 스펙의 존재를 몰라도 된다. 일반 npm/pip 패키지와 동일하게 사용한다.

------

## 배포 모델

spec-packages는 기존 패키지 생태계와 공존한다.

```
스펙 패키지 (source of truth)
  ├── npm에 TS/JS 빌드 배포     →  npm install @spec-pkg/debounce
  ├── PyPI에 Python 빌드 배포   →  pip install spec-pkg-debounce
  ├── Go modules 배포           →  go get ...
  └── 스펙에서 직접 생성        →  AI 에이전트가 생성
```

각 언어의 패키지 매니저에 맞게 배포하므로, 소비자는 spec-packages의 존재를 알 필요가 없다.

------

## CLI

```
spec-pkg build <name> --target <language>
  -> 스펙 패키지의 특정 언어 빌드 생성 + 테스트 + manifest 업데이트
  -> 예: spec-pkg build debounce --target go
  ->   1. debounce.spec.yaml 읽기
  ->   2. Go 구현체 + 테스트 생성
  ->   3. 테스트 실행
  ->   4. 통과 시 manifest.yaml의 builds.go 업데이트 (status: available)

spec-pkg status [name]
  -> 패키지 빌드 상태 조회
  -> 예: debounce  ts:available  py:available  go:planned  rust:planned

spec-pkg publish <name>
  -> 스펙 + 빌드된 코드를 레지스트리에 배포
  -> npm, pypi 등 각 언어 패키지 매니저에도 배포 (distribution 설정에 따라)

spec-pkg validate [name]
  -> 빌드 신선도 확인 (spec_version vs 현재 스펙 버전)
  -> 빌드 상태 확인 (failing인 언어가 있는가)
```

------

## 검증

| 검증 | 설명 | 심각도 |
|---|---|---|
| 빌드 신선도 | builds.spec_version과 현재 스펙 버전이 일치하는가 | warning |
| 빌드 상태 | builds.status가 failing인 언어가 있는가 | warning |
| 스펙 완전성 | test_cases가 edge_cases를 모두 커버하는가 | warning |
| 타입 중립성 | 스펙에 특정 언어 문법이 포함되어 있지 않은가 | warning |

------

## 전환 스펙트럼

```
기존 패키지 전용      전환 가능           spec-packages 전용
----------------------------------------------------
React              lodash             debounce
Express            dayjs              formatDate
Next.js            zod                groupBy
                                      cloneDeep
```

간단한 순수 유틸부터 spec-packages로 전환. 생태계가 성숙하면 점진적으로 비중 확대.
