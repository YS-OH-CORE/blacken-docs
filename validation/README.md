# Issue #442 validation

Prepared by **Youngseok Oh (YS-OH-CORE), with Codex assistance** for
[blacken-docs issue #442](https://github.com/adamchainz/blacken-docs/issues/442).

This branch contains independent verification instructions. It does not change
the proposed product code, the upstream CI workflow, or the MIT license.

| Revision | Exact source |
| --- | --- |
| Original | `0e24d94e36839eb3ec8dcf1fd843c107bc534a3f` in `adamchainz/blacken-docs` |
| Proposed fix | `d28bf0041d8231db0b4524d8fe056ddcbe35c199` in `YS-OH-CORE/blacken-docs` |
| Verification workflow | The run's `GITHUB_SHA`, on `validation/issue-442` |

The workflow revision identifies the verification instructions, not the product
revision being tested. Product code is checked out at the two fixed SHAs in
separate directories. Only pushes to exactly `validation/issue-442` trigger the
new workflow. It uses standard Ubuntu 24.04
runners, read-only repository permissions, and no uploaded artifacts or caches.

The Python 3.10–3.15 matrix runs the upstream tox command, then requires 100%
statement and branch coverage in each job. A separate Python 3.12 job requires:

1. Original source and tests: **76 passed**, exit 0.
2. Original source with only the proposed test file overlaid: **85 passed and
   exactly seven specified failures**, exit 1, with zero errors or skips.
3. Proposed source and tests: **92 passed**, exit 0.

The script checks exact failed test IDs and restores the original test file.
An infrastructure error or an unrelated test failure does not count as a
successful reproduction. Local Windows/Python 3.12 dry runs reproduced all three
outcomes and the tox run reached 100% coverage. Linux and other Python version
results are established by the corresponding public workflow runs.

## Reproduce

With Git, Python 3.12, and uv 0.12.9 available, start in this validation checkout:

```sh
git clone https://github.com/adamchainz/blacken-docs.git original
git -C original checkout --detach 0e24d94e36839eb3ec8dcf1fd843c107bc534a3f
git clone https://github.com/YS-OH-CORE/blacken-docs.git proposed
git -C proposed checkout --detach d28bf0041d8231db0b4524d8fe056ddcbe35c199
python .github/scripts/validate_issue_442.py --original original --patched proposed
cd proposed
uvx --with tox-uv tox run -f py312
uvx --from 'coverage[toml]==7.15.4' coverage combine
uvx --from 'coverage[toml]==7.15.4' coverage report --fail-under=100
```

Project dependencies use each revision's `uv.lock`. The action SHA pins come
from upstream `.github/workflows/main.yml` at the original revision, including
setup-uv v8.1.0. Upstream does not pin the uv binary version; this workflow pins
**uv 0.12.9**, the version used for the local dry run. Coverage **7.15.4** matches
`uv.lock` and the locally verified reporting tool. The tox/tox-uv invocation
retains upstream's tool resolution behavior.

These tests do not establish upstream adoption, maintainer acceptance, or actual
use in a deployed project. Those outcomes remain unverified.

한국어: 영석(Youngseok Oh)이 Codex의 도움을 받아 작성한 독립 검증입니다.
원본·수정본 소스 SHA와 검증 workflow SHA를 구분하며, 정확한 회귀 실패와
수정 후 통과를 확인합니다. 실제 사용과 upstream 수락 여부는 미확인입니다.
