# spec-packages

한국어 | **[English](./README.en.md)**

언어 중립 스펙, 멀티 언어 구현.

YAML로 스펙을 한 번 작성하면 TypeScript, Python, Go 등 다양한 언어의 구현체를 얻을 수 있습니다.

## 작동 방식

```
spec (.yaml)  →  코드 생성  →  구현체 + 테스트  →  npm / pypi 배포
```

하나의 `.spec.yaml` 파일에 동작, 시그니처, 테스트 케이스를 정의합니다. 언어별 문법이 필요 없습니다. 구현체는 언어별로 생성되며 스펙에 대해 검증됩니다.

## 패키지 구조

```
packages/
  debounce/
    debounce.spec.yaml         # 동작 스펙 (단일 진실 공급원)
    manifest.yaml              # 메타데이터 + 빌드 상태
    generated/
      typescript/              # 생성된 TS 구현체 + 테스트
      python/                  # 생성된 Python 구현체 + 테스트
```

## 사용 가능한 패키지

| 패키지 | 설명 | TypeScript | Python | Go |
|--------|------|:---:|:---:|:---:|
| `debounce` | 호출이 멈출 때까지 실행을 지연 | ✅ | ✅ | planned |
| `throttle` | 일정 간격으로 최대 1회만 실행 | ✅ | ✅ | planned |

## 스펙 형식

스펙은 동작, 타입 시그니처, 테스트 케이스를 기술하는 언어 중립 YAML 파일입니다.

```yaml
spec:
  name: debounce
  purpose: Delays repeated calls and executes only the last (or first)

signature:
  input:
    - name: fn
      type: F
    - name: wait
      type: integer_ms

test_cases:
  - name: basic trailing debounce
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
```

## 라이선스

MIT
