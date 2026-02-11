# spec-packages

Language-neutral specs, multi-language implementations.

Write a spec once in YAML. Get implementations in TypeScript, Python, Go, and more.

## How It Works

```
spec (.yaml)  →  code generation  →  implementations + tests  →  publish to npm / pypi
```

A single `.spec.yaml` defines behavior, signatures, and test cases — no language-specific syntax. Implementations are generated per language and verified against the spec.

## Package Structure

```
packages/
  debounce/
    debounce.spec.yaml         # Behavior spec (source of truth)
    manifest.yaml              # Metadata + build status
    generated/
      typescript/              # Generated TS implementation + tests
      python/                  # Generated Python implementation + tests
```

## Available Packages

| Package | Description | TypeScript | Python | Go |
|---------|-------------|:---:|:---:|:---:|
| `debounce` | Delays execution until calls stop for a given duration | ✅ | ✅ | planned |

## Usage

Consume packages through your language's package manager — no spec knowledge required.

```bash
# npm
npm install @spec-pkg/debounce

# pip
pip install spec-pkg-debounce
```

Or generate directly from the spec for unsupported languages.

## Spec Format

Specs are language-neutral YAML files describing behavior, type signatures, and test cases.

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

## License

MIT
