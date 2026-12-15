# License inventory — baseline, not a clearance certificate

Snapshot: `fa4cd02dc5227768f75b3d12d3501a40ded30a68` (buuk, 2026-12-15). This is a read-only manifest inventory, not an SBOM of a shipped build. No packages installed, no binary inspected. License metadata is evidence to verify against exact distribution license files, notices and bundled third-party components; absence of a copyleft label does not prove clearance. All entries OPEN pending exact artifact verification.

## Python

Direct runtime constraints: fastapi >=0.115.0, pydantic >=2.7.0, sqlalchemy >=2.0.36, uvicorn[standard] >=0.30.0. Dev: httpx >=0.27.0, pytest >=8.2.0, ruff >=0.6.0. Build: setuptools, wheel (wheel version and license not verified). Source: [pyproject](../../pyproject.toml). Four lock profiles exist under [requirements](../../.github/requirements); they are CI/preview constraints, not a production resolution. 42 lock declaration keys across four files; after normalizing the uvicorn[standard] extra to uvicorn, 41 distinct distribution/version pairs. Extras may resolve additional distributions. The review now has PyPI release metadata/description evidence for all 41 normalized distribution/version pairs. The final two required alternate URLs: pydantic_core 2.50.2 (underscore spelling), and the main watchfiles PyPI page, which currently lists 1.3.0 and MIT. This is stronger evidence than a family hypothesis but still not verification of actual wheel license files, third-party bundled code or final distributable.

| Package@version | Lock profile(s) | License lead / release page | Status |
| --- | --- | --- | --- |
| altgraph@0.17.5 | windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/altgraph/0.17.5/) | OPEN |
| annotated-doc@0.0.5 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/annotated-doc/0.0.5/) | OPEN |
| annotated-types@0.8.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/annotated-types/0.8.0/) | OPEN |
| anyio@4.15.1 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/anyio/4.15.1/) | OPEN |
| certifi@2026.10.23 | saved-branch-browser | MPL-2.0 — [PyPI release](https://pypi.org/project/certifi/2026.10.23/) | OPEN |
| click@8.5.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/click/8.5.0/) | OPEN |
| colorama@0.4.6 | windows-preview-win-amd64 | BSD-3-Clause (description; metadata says BSD) — [PyPI release](https://pypi.org/project/colorama/0.4.6/) | OPEN |
| fastapi@0.162.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/fastapi/0.162.0/) | OPEN |
| greenlet@3.5.6 | saved-branch-browser, windows-preview-win-amd64 | MIT AND PSF-2.0 — [PyPI release](https://pypi.org/project/greenlet/3.5.6/) | OPEN |
| h11@0.16.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/h11/0.16.0/) | OPEN |
| httpcore@1.0.9 | saved-branch-browser | BSD-3-Clause — [PyPI release](https://pypi.org/project/httpcore/1.0.9/) | OPEN |
| httptools@0.9.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/httptools/0.9.0/) | OPEN |
| httpx@0.28.1 | saved-branch-browser | BSD-3-Clause — [PyPI release](https://pypi.org/project/httpx/0.28.1/) | OPEN |
| idna@3.20 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/idna/3.20/) | OPEN |
| iniconfig@2.3.1 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/iniconfig/2.3.1/) | OPEN |
| opentelemetry-api@1.45.2 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | Apache-2.0 — [PyPI release](https://pypi.org/project/opentelemetry-api/1.45.2/) | OPEN |
| packaging@26.3 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | Apache-2.0 OR BSD-2-Clause — [PyPI release](https://pypi.org/project/packaging/26.3/) | OPEN |
| pefile@2024.8.26 | windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pefile/2024.8.26/) | OPEN |
| playwright@1.64.1 | saved-branch-browser, windows-preview-win-amd64 | Apache-2.0 — [PyPI release](https://pypi.org/project/playwright/1.64.1/) | OPEN |
| pluggy@1.7.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pluggy/1.7.0/) | OPEN |
| pydantic-core@2.50.2 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT (release metadata) — [PyPI release](https://pypi.org/project/pydantic_core/2.50.2/) | OPEN |
| pydantic@2.14.2 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pydantic/2.14.2/) | OPEN |
| pyee@13.0.1 | saved-branch-browser | MIT — [PyPI release](https://pypi.org/project/pyee/13.0.1/) | OPEN |
| pyee@14.0.0 | windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pyee/14.0.0/) | OPEN |
| pygments@2.21.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-2-Clause — [PyPI release](https://pypi.org/project/pygments/2.21.0/) | OPEN |
| pyinstaller-hooks-contrib@2026.9 | windows-preview-win-amd64 | GPL-2.0-or-later standard hooks; Apache-2.0 runtime hooks (description) — [PyPI release](https://pypi.org/project/pyinstaller-hooks-contrib/2026.9/) | OPEN |
| pyinstaller@6.22.3 | windows-preview-win-amd64 | GPLv2-or-later with bundling exception; selected Apache-2.0 files (upstream docs) — [PyPI release](https://pypi.org/project/pyinstaller/6.22.3/) | OPEN |
| pytest@9.2.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pytest/9.2.0/) | OPEN |
| python-dotenv@1.2.4 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/python-dotenv/1.2.4/) | OPEN |
| pywin32-ctypes@0.2.3 | windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/pywin32-ctypes/0.2.3/) | OPEN |
| pyyaml@6.0.3 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/pyyaml/6.0.3/) | OPEN |
| ruff@0.17.3 | saved-branch-browser | MIT — [PyPI release](https://pypi.org/project/ruff/0.17.3/) | OPEN |
| setuptools@84.2.1 | windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/setuptools/84.2.1/) | OPEN |
| sqlalchemy@2.1.6 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/sqlalchemy/2.1.6/) | OPEN |
| starlette@1.10.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/starlette/1.10.0/) | OPEN |
| typing-extensions@4.16.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | PSF-2.0 — [PyPI release](https://pypi.org/project/typing-extensions/4.16.0/) | OPEN |
| typing-inspection@0.4.4 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT — [PyPI release](https://pypi.org/project/typing-inspection/0.4.4/) | OPEN |
| uvicorn@0.54.0 | saved-branch-browser | BSD-3-Clause — [PyPI release](https://pypi.org/project/uvicorn/0.54.0/) | OPEN |
| uvicorn[standard]@0.54.0 | fast-ci-linux, gen2-linux-arm64, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/uvicorn/0.54.0/) | OPEN |
| uvloop@0.23.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser | MIT and Apache 2.0 dual license (description; confirm exact expression) — [PyPI release](https://pypi.org/project/uvloop/0.23.0/) | OPEN |
| watchfiles@1.3.0 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | MIT (PyPI current 1.3.0 release metadata and [upstream license](https://github.com/samuelcolvin/watchfiles/blob/main/LICENSE)) — [PyPI current release](https://pypi.org/project/watchfiles/) | OPEN |
| websockets@17.4 | fast-ci-linux, gen2-linux-arm64, saved-branch-browser, windows-preview-win-amd64 | BSD-3-Clause — [PyPI release](https://pypi.org/project/websockets/17.4/) | OPEN |

Special checks: Python interpreter PSF and bundled components (SQLite, OpenSSL, Tcl/Tk if included, other native libraries), PyInstaller bootloader exception and hook contents, PyInstaller dependencies, Chromium/Playwright browser redistribution if bundled, C++17 native compilers/runtime and linked dynamic/static libraries, system redistributables. PyInstaller 6.22.3 [upstream exception](https://www.pyinstaller.org/en/stable/license.html) expressly permits commercial bundled applications subject to their own dependencies; this is NOT blanket clearance of the bundle. certifi/MPL candidate and any modified files merit separate review. Check actual wheels, .dist-info licenses, bundled Rust/C/C++ code, notices and Python runtime DLLs. No requirement or license is changed.

## JavaScript

Direct runtime: @tanstack/react-query ^5.67.3, react ^18.3.1, react-dom ^18.3.1, react-router-dom ^7.18.7. Dev: @testing-library/jest-dom, react, user-event (scoped packages), @types/react, @types/react-dom, @vitejs/plugin-react, jsdom, typescript, vite, vitest (see [package.json](../../web/package.json)). [package-lock](../../web/package-lock.json) has 231 non-root entries, each declares a license: MIT 212, ISC 8, Apache-2.0 5, BSD-2-Clause 2, BSD-3-Clause 2, MIT-0 1, CC-BY-4.0 1. No GPL/AGPL label in that lock. caniuse-lite 1.0.30001817 CC-BY-4.0 deserves attribution and data-scope check; it may be build-time only, verify generated output. Flags are lock metadata, not proof of inclusion/exclusion from a real bundle. Preserve license text/copyright notices and Apache notices where applicable. Review exact JS chunks, extracted assets, fonts/icons and bundled third-party code.

| Lock path | Version | Declared license | Lock dev flag | Optional |
| --- | --- | --- | --- | --- |
| `node_modules/@adobe/css-tools` | 4.4.4 | MIT | dev | no |
| `node_modules/@asamuzakjp/css-color` | 3.2.0 | MIT | dev | no |
| `node_modules/@asamuzakjp/css-color/node_modules/lru-cache` | 10.4.3 | ISC | dev | no |
| `node_modules/@babel/code-frame` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/compat-data` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/core` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/generator` | 7.29.8 | MIT | dev | no |
| `node_modules/@babel/helper-compilation-targets` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-globals` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-module-imports` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-module-transforms` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-plugin-utils` | 7.28.6 | MIT | dev | no |
| `node_modules/@babel/helper-string-parser` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-validator-identifier` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helper-validator-option` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/helpers` | 7.29.10 | MIT | dev | no |
| `node_modules/@babel/parser` | 7.29.9 | MIT | dev | no |
| `node_modules/@babel/plugin-transform-react-jsx-self` | 7.27.1 | MIT | dev | no |
| `node_modules/@babel/plugin-transform-react-jsx-source` | 7.27.1 | MIT | dev | no |
| `node_modules/@babel/runtime` | 7.29.2 | MIT | dev | no |
| `node_modules/@babel/template` | 7.29.7 | MIT | dev | no |
| `node_modules/@babel/traverse` | 7.29.10 | MIT | dev | no |
| `node_modules/@babel/types` | 7.29.8 | MIT | dev | no |
| `node_modules/@csstools/color-helpers` | 5.1.0 | MIT-0 | dev | no |
| `node_modules/@csstools/css-calc` | 2.1.4 | MIT | dev | no |
| `node_modules/@csstools/css-color-parser` | 3.1.0 | MIT | dev | no |
| `node_modules/@csstools/css-parser-algorithms` | 3.0.5 | MIT | dev | no |
| `node_modules/@csstools/css-tokenizer` | 3.0.4 | MIT | dev | no |
| `node_modules/@esbuild/aix-ppc64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/android-arm` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/android-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/android-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/darwin-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/darwin-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/freebsd-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/freebsd-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-arm` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-ia32` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-loong64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-mips64el` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-ppc64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-riscv64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-s390x` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/linux-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/netbsd-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/netbsd-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/openbsd-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/openbsd-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/openharmony-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/sunos-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/win32-arm64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/win32-ia32` | 0.25.12 | MIT | dev | yes |
| `node_modules/@esbuild/win32-x64` | 0.25.12 | MIT | dev | yes |
| `node_modules/@jridgewell/gen-mapping` | 0.3.13 | MIT | dev | no |
| `node_modules/@jridgewell/remapping` | 2.3.5 | MIT | dev | no |
| `node_modules/@jridgewell/resolve-uri` | 3.1.2 | MIT | dev | no |
| `node_modules/@jridgewell/sourcemap-codec` | 1.5.5 | MIT | dev | no |
| `node_modules/@jridgewell/trace-mapping` | 0.3.31 | MIT | dev | no |
| `node_modules/@rolldown/pluginutils` | 1.0.0-beta.27 | MIT | dev | no |
| `node_modules/@rollup/rollup-android-arm-eabi` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-android-arm64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-darwin-arm64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-darwin-x64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-freebsd-arm64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-freebsd-x64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-arm-gnueabihf` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-arm-musleabihf` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-arm64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-arm64-musl` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-loong64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-loong64-musl` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-ppc64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-ppc64-musl` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-riscv64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-riscv64-musl` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-s390x-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-x64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-linux-x64-musl` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-openbsd-x64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-openharmony-arm64` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-win32-arm64-msvc` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-win32-ia32-msvc` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-win32-x64-gnu` | 4.60.1 | MIT | dev | yes |
| `node_modules/@rollup/rollup-win32-x64-msvc` | 4.60.1 | MIT | dev | yes |
| `node_modules/@standard-schema/spec` | 1.1.0 | MIT | dev | no |
| `node_modules/@tanstack/query-core` | 5.96.1 | MIT | not marked dev | no |
| `node_modules/@tanstack/react-query` | 5.96.1 | MIT | not marked dev | no |
| `node_modules/@testing-library/dom` | 10.4.1 | MIT | dev | no |
| `node_modules/@testing-library/jest-dom` | 6.9.1 | MIT | dev | no |
| `node_modules/@testing-library/jest-dom/node_modules/dom-accessibility-api` | 0.6.3 | MIT | dev | no |
| `node_modules/@testing-library/react` | 16.3.2 | MIT | dev | no |
| `node_modules/@testing-library/user-event` | 14.6.1 | MIT | dev | no |
| `node_modules/@types/aria-query` | 5.0.4 | MIT | dev | no |
| `node_modules/@types/babel__core` | 7.20.5 | MIT | dev | no |
| `node_modules/@types/babel__generator` | 7.27.0 | MIT | dev | no |
| `node_modules/@types/babel__template` | 7.4.4 | MIT | dev | no |
| `node_modules/@types/babel__traverse` | 7.28.0 | MIT | dev | no |
| `node_modules/@types/chai` | 5.2.3 | MIT | dev | no |
| `node_modules/@types/deep-eql` | 4.0.2 | MIT | dev | no |
| `node_modules/@types/estree` | 1.0.8 | MIT | dev | no |
| `node_modules/@types/prop-types` | 15.7.15 | MIT | devOptional | no |
| `node_modules/@types/react` | 18.3.28 | MIT | devOptional | no |
| `node_modules/@types/react-dom` | 18.3.7 | MIT | dev | no |
| `node_modules/@vitejs/plugin-react` | 4.7.0 | MIT | dev | no |
| `node_modules/@vitest/expect` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/mocker` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/pretty-format` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/runner` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/snapshot` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/spy` | 4.1.12 | MIT | dev | no |
| `node_modules/@vitest/utils` | 4.1.12 | MIT | dev | no |
| `node_modules/agent-base` | 7.1.4 | MIT | dev | no |
| `node_modules/ansi-regex` | 5.0.1 | MIT | dev | no |
| `node_modules/ansi-styles` | 5.2.0 | MIT | dev | no |
| `node_modules/aria-query` | 5.3.0 | Apache-2.0 | dev | no |
| `node_modules/assertion-error` | 2.0.1 | MIT | dev | no |
| `node_modules/asynckit` | 0.4.0 | MIT | dev | no |
| `node_modules/baseline-browser-mapping` | 2.11.30 | Apache-2.0 | dev | no |
| `node_modules/browserslist` | 4.29.4 | MIT | dev | no |
| `node_modules/call-bind-apply-helpers` | 1.0.2 | MIT | dev | no |
| `node_modules/caniuse-lite` | 1.0.30001817 | CC-BY-4.0 | dev | no |
| `node_modules/chai` | 6.3.0 | MIT | dev | no |
| `node_modules/combined-stream` | 1.0.8 | MIT | dev | no |
| `node_modules/convert-source-map` | 2.0.0 | MIT | dev | no |
| `node_modules/cookie` | 1.1.1 | MIT | not marked dev | no |
| `node_modules/css.escape` | 1.5.1 | MIT | dev | no |
| `node_modules/cssstyle` | 4.6.0 | MIT | dev | no |
| `node_modules/cssstyle/node_modules/rrweb-cssom` | 0.8.0 | MIT | dev | no |
| `node_modules/csstype` | 3.2.3 | MIT | devOptional | no |
| `node_modules/data-urls` | 5.0.0 | MIT | dev | no |
| `node_modules/debug` | 4.4.3 | MIT | dev | no |
| `node_modules/decimal.js` | 10.6.0 | MIT | dev | no |
| `node_modules/delayed-stream` | 1.0.0 | MIT | dev | no |
| `node_modules/dequal` | 2.0.3 | MIT | dev | no |
| `node_modules/dom-accessibility-api` | 0.5.16 | MIT | dev | no |
| `node_modules/dunder-proto` | 1.0.1 | MIT | dev | no |
| `node_modules/electron-to-chromium` | 1.5.461 | ISC | dev | no |
| `node_modules/entities` | 6.0.1 | BSD-2-Clause | dev | no |
| `node_modules/es-define-property` | 1.0.1 | MIT | dev | no |
| `node_modules/es-errors` | 1.3.0 | MIT | dev | no |
| `node_modules/es-module-lexer` | 2.3.2 | MIT | dev | no |
| `node_modules/es-object-atoms` | 1.1.1 | MIT | dev | no |
| `node_modules/es-set-tostringtag` | 2.1.0 | MIT | dev | no |
| `node_modules/esbuild` | 0.25.12 | MIT | dev | no |
| `node_modules/escalade` | 3.2.0 | MIT | dev | no |
| `node_modules/estree-walker` | 3.0.3 | MIT | dev | no |
| `node_modules/expect-type` | 1.3.0 | Apache-2.0 | dev | no |
| `node_modules/fdir` | 6.5.0 | MIT | dev | no |
| `node_modules/form-data` | 4.0.6 | MIT | dev | no |
| `node_modules/fsevents` | 2.3.3 | MIT | dev | yes |
| `node_modules/function-bind` | 1.1.2 | MIT | dev | no |
| `node_modules/gensync` | 1.0.0-beta.2 | MIT | dev | no |
| `node_modules/get-intrinsic` | 1.3.0 | MIT | dev | no |
| `node_modules/get-proto` | 1.0.1 | MIT | dev | no |
| `node_modules/gopd` | 1.2.0 | MIT | dev | no |
| `node_modules/has-symbols` | 1.1.0 | MIT | dev | no |
| `node_modules/has-tostringtag` | 1.0.2 | MIT | dev | no |
| `node_modules/hasown` | 2.0.4 | MIT | dev | no |
| `node_modules/html-encoding-sniffer` | 4.0.0 | MIT | dev | no |
| `node_modules/http-proxy-agent` | 7.0.2 | MIT | dev | no |
| `node_modules/https-proxy-agent` | 7.0.6 | MIT | dev | no |
| `node_modules/iconv-lite` | 0.6.3 | MIT | dev | no |
| `node_modules/indent-string` | 4.0.0 | MIT | dev | no |
| `node_modules/is-potential-custom-element-name` | 1.0.1 | MIT | dev | no |
| `node_modules/js-tokens` | 4.0.0 | MIT | not marked dev | no |
| `node_modules/jsdom` | 25.0.1 | MIT | dev | no |
| `node_modules/jsesc` | 3.1.0 | MIT | dev | no |
| `node_modules/json5` | 2.2.3 | MIT | dev | no |
| `node_modules/loose-envify` | 1.4.0 | MIT | not marked dev | no |
| `node_modules/lru-cache` | 5.1.1 | ISC | dev | no |
| `node_modules/lz-string` | 1.5.0 | MIT | dev | no |
| `node_modules/magic-string` | 0.30.21 | MIT | dev | no |
| `node_modules/math-intrinsics` | 1.1.0 | MIT | dev | no |
| `node_modules/mime-db` | 1.52.0 | MIT | dev | no |
| `node_modules/mime-types` | 2.1.35 | MIT | dev | no |
| `node_modules/min-indent` | 1.0.1 | MIT | dev | no |
| `node_modules/ms` | 2.1.3 | MIT | dev | no |
| `node_modules/nanoid` | 3.3.20 | MIT | dev | no |
| `node_modules/node-releases` | 2.0.59 | MIT | dev | no |
| `node_modules/nwsapi` | 2.2.23 | MIT | dev | no |
| `node_modules/obug` | 2.2.1 | MIT | dev | no |
| `node_modules/parse5` | 7.3.0 | MIT | dev | no |
| `node_modules/pathe` | 2.0.3 | MIT | dev | no |
| `node_modules/picocolors` | 1.1.1 | ISC | dev | no |
| `node_modules/picomatch` | 4.0.4 | MIT | dev | no |
| `node_modules/postcss` | 8.5.31 | MIT | dev | no |
| `node_modules/pretty-format` | 27.5.1 | MIT | dev | no |
| `node_modules/punycode` | 2.3.1 | MIT | dev | no |
| `node_modules/react` | 18.3.1 | MIT | not marked dev | no |
| `node_modules/react-dom` | 18.3.1 | MIT | not marked dev | no |
| `node_modules/react-is` | 17.0.2 | MIT | dev | no |
| `node_modules/react-refresh` | 0.17.0 | MIT | dev | no |
| `node_modules/react-router` | 7.18.7 | MIT | not marked dev | no |
| `node_modules/react-router-dom` | 7.18.7 | MIT | not marked dev | no |
| `node_modules/redent` | 3.0.0 | MIT | dev | no |
| `node_modules/rollup` | 4.60.1 | MIT | dev | no |
| `node_modules/rrweb-cssom` | 0.7.1 | MIT | dev | no |
| `node_modules/safer-buffer` | 2.1.2 | MIT | dev | no |
| `node_modules/saxes` | 6.0.0 | ISC | dev | no |
| `node_modules/scheduler` | 0.23.2 | MIT | not marked dev | no |
| `node_modules/semver` | 6.3.1 | ISC | dev | no |
| `node_modules/set-cookie-parser` | 2.7.3 | MIT | not marked dev | no |
| `node_modules/siginfo` | 2.0.0 | ISC | dev | no |
| `node_modules/source-map-js` | 1.2.2 | BSD-3-Clause | dev | no |
| `node_modules/stackback` | 0.0.2 | MIT | dev | no |
| `node_modules/std-env` | 4.3.0 | MIT | dev | no |
| `node_modules/strip-indent` | 3.0.0 | MIT | dev | no |
| `node_modules/symbol-tree` | 3.2.4 | MIT | dev | no |
| `node_modules/tinybench` | 2.9.0 | MIT | dev | no |
| `node_modules/tinyexec` | 1.3.1 | MIT | dev | no |
| `node_modules/tinyglobby` | 0.2.15 | MIT | dev | no |
| `node_modules/tinyrainbow` | 3.2.0 | MIT | dev | no |
| `node_modules/tldts` | 6.1.86 | MIT | dev | no |
| `node_modules/tldts-core` | 6.1.86 | MIT | dev | no |
| `node_modules/tough-cookie` | 5.1.2 | BSD-3-Clause | dev | no |
| `node_modules/tr46` | 5.1.1 | MIT | dev | no |
| `node_modules/typescript` | 5.9.3 | Apache-2.0 | dev | no |
| `node_modules/update-browserslist-db` | 1.3.4 | MIT | dev | no |
| `node_modules/vite` | 6.4.6 | MIT | dev | no |
| `node_modules/vitest` | 4.1.12 | MIT | dev | no |
| `node_modules/w3c-xmlserializer` | 5.0.0 | MIT | dev | no |
| `node_modules/webidl-conversions` | 7.0.0 | BSD-2-Clause | dev | no |
| `node_modules/whatwg-encoding` | 3.1.1 | MIT | dev | no |
| `node_modules/whatwg-mimetype` | 4.0.0 | MIT | dev | no |
| `node_modules/whatwg-url` | 14.2.0 | MIT | dev | no |
| `node_modules/why-is-node-running` | 2.3.0 | MIT | dev | no |
| `node_modules/ws` | 8.22.0 | MIT | dev | no |
| `node_modules/xml-name-validator` | 5.0.0 | Apache-2.0 | dev | no |
| `node_modules/xmlchars` | 2.2.0 | MIT | dev | no |
| `node_modules/yallist` | 3.1.1 | ISC | dev | no |

## Next gate

Generate per-platform SBOM from locked actual install and final distributable, compare to this list, inspect exact licenses/NOTICE files; map runtime/dev/build components and copied upstream data. Identify missing metadata, multi-license expressions, attribution, source-offer, patent, share-alike and redistribution requirements. Verify public preview and release artifact separately. Retain evidence privately if contracts or personal identity are involved. No license clearance granted.

## Follow-up verification (2026-12-15)

- Exact metadata and descriptions were checked using the linked version-specific PyPI pages, not installed wheels. The initial two unavailable exact URLs were resolved via the alternate PyPI routes documented above. All 41 remain OPEN for wheel-level and final-payload verification. The PyInstaller hooks package release description distinguishes GPL standard hooks from Apache-licensed runtime hooks; inspect which files ship. [PyInstaller license](https://www.pyinstaller.org/en/stable/license.html), [certifi upstream LICENSE](https://github.com/certifi/python-certifi/blob/master/LICENSE), [Mozilla MPL FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/). MPL obligations apply at covered-file level; do not infer a requirement to open the entire engine. Runtime/chunk/wheel inventory remains mandatory.
- The 231 npm entries are lock records, not necessarily every module included in emitted JS. No further full build needed for this planning patch. [Follow-up evidence](FOLLOWUP_EVIDENCE.md) records exposure and provenance checks.
