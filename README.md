# llmstxt-linter

A small CLI that validates `llms.txt` files against the [open spec at llmstxt.org](https://llmstxt.org/). Python stdlib only — no installs, no dependencies, runs anywhere Python 3.9+ runs.

Built and maintained by [Doxia Axis](https://doxiaaxis.com) as part of our AI visibility audit toolkit.

## What is llms.txt?

[llms.txt](https://llmstxt.org/) is the emerging standard for helping AI systems discover and understand a website's content hierarchy. It sits at `/llms.txt` on your domain and tells AI crawlers — ChatGPT, Claude, Perplexity, Gemini — which pages matter, in what order, and how they relate.

Think `robots.txt` for the LLM era. Lower stakes than `robots.txt`, higher leverage for citation density.

## Why lint it?

Three reasons we use this internally:

1. **Spec drift.** The format is short, but operators frequently introduce subtle bugs — second H1s, links before any H2, malformed list items. Each bug reduces the file's parseability.
2. **Cross-team review.** Marketing writes the file, engineering deploys it, leadership reviews it. The linter catches drift before deploy.
3. **CI gating.** Wire the linter into pre-commit or PR checks. Each push validates the file against the spec.

## Install

No install required. Clone or download `llmstxt_lint.py` and run.

```bash
git clone https://github.com/Doxia-Axis/llmstxt-linter.git
cd llmstxt-linter
python3 llmstxt_lint.py --help
```

## Usage

Three input modes — local path, URL, or stdin.

```bash
# Local file
python3 llmstxt_lint.py path/to/llms.txt

# Remote URL
python3 llmstxt_lint.py https://doxiaaxis.com/llms.txt

# Pipe via stdin
cat llms.txt | python3 llmstxt_lint.py -
```

Exit codes:
- `0` — no errors (warnings are OK)
- `1` — at least one error
- `2` — failed to load input

## Sample output

```
linting: https://doxiaaxis.com/llms.txt
spec:    https://llmstxt.org/

  [WARN ] line 7: link 'Audit' uses URL '/audit' that is not absolute,
                  root-relative, or a mailto — readers may resolve incorrectly

summary: 0 error(s), 1 warning(s)
```

## What it checks

The linter validates:

| Check | Severity | What it catches |
|---|---|---|
| Required H1 at top of file | ERROR | File starts with content other than `# Project Name` |
| Single H1 | ERROR | Multiple H1 headings in the file |
| Blockquote summary recommended | WARN | No `> summary` line follows the H1 |
| Valid list-item format | ERROR | Items starting with `- [` that don't match `- [name](url)` or `- [name](url): description` |
| Absolute or root-relative URLs | WARN | Relative paths (`./foo`) that may resolve incorrectly |
| List items inside a named section | WARN | Links appearing before any H2 |
| Duplicate H2 sections | WARN | Two sections with the same title |
| At least one H2 | INFO | File has no named sections |

The linter is permissive — it does not enforce a specific section schema beyond the spec's recommendations, and it does not check link reachability (separate concern).

## Wire into CI

Pre-commit:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: llmstxt-lint
        name: Validate llms.txt
        entry: python3 path/to/llmstxt_lint.py public/llms.txt
        language: system
        files: '^public/llms\.txt$'
```

GitHub Actions:

```yaml
# .github/workflows/llmstxt.yml
name: Validate llms.txt
on: [pull_request, push]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: |
          curl -sL https://raw.githubusercontent.com/Doxia-Axis/llmstxt-linter/main/llmstxt_lint.py > /tmp/llmstxt_lint.py
          python3 /tmp/llmstxt_lint.py public/llms.txt
```

## Limitations

This is a small utility, not a parser. Specifically:

- **No reachability check.** The linter does not fetch each link's URL to verify it resolves. That's a separate concern (and a much slower check). If you want it, add `requests.get(url, timeout=5)` per link in `lint()`.
- **No deep markdown validation.** The linter checks the structural elements relevant to the llms.txt spec; it does not validate every markdown construct in the file.
- **Spec is young.** The llms.txt spec is evolving. The linter tracks the version current as of 2026-04-29; check for updates.

## Contributing

PRs welcome. Particularly:

- Reachability check (opt-in via `--check-links` flag)
- JSON output mode (`--format json`) for CI integration
- Integration with the canonical [llms.txt registry](https://llmstxt.org/)

## License

MIT. See [LICENSE](LICENSE).

## See also

- [Doxia Axis — what is GEO?](https://doxiaaxis.com/answers/what-is-geo)
- [Doxia Axis — what schema matters for AI visibility?](https://doxiaaxis.com/answers/what-schema-matters-for-ai-visibility)
- [llmstxt.org — the canonical spec](https://llmstxt.org/)
