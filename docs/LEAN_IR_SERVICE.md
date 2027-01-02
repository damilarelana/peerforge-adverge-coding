# Local Lean IR service

The upstream [IR Tool](https://github.com/pengzhang91/lean-ir-tool) translates a
Lean statement to checked English. It is a CLI over one project: it reads
`ir.toml`, `Tables/`, and a compiled Lean project, writes `Readings/*.md`, and
exits. Running it when a reader opens a page pays Lean/GF cold start every time.

`scripts/lean_ir_service.py` is a loopback service around that CLI:

- one configured project per process;
- a content fingerprint over `ir.toml`, `Tables/*.tsv`, and `lean/**/*.lean`;
- a warm cache of `Readings/*.md`;
- typed `not_configured`, `reader_failed`, `timeout`, `bad_page`, and
  `page_not_found` responses;
- no arbitrary path reads and no arbitrary Lean input.

It does **not** translate arbitrary Lean text. The upstream tool needs the
project's own words and tables; a request without a configured project is a
typed refusal, never an invented reading.

## Install (local)

The host needs Lean (via elan) and GF 3.12. A GF Ubuntu 24.04 package can be
extracted without root:

```sh
curl -L -o /tmp/gf.deb \
  https://github.com/GrammaticalFramework/gf-core/releases/download/release-3.12/gf-3.12-ubuntu-24.04.deb
mkdir -p ~/.local/share/peerforge/gf
dpkg-deb -x /tmp/gf.deb ~/.local/share/peerforge/gf
export GF_BIN="$HOME/.local/share/peerforge/gf/usr/bin/gf"
export LD_LIBRARY_PATH="$HOME/.local/share/peerforge/gf/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

Clone the tool and point the service at a project:

```sh
git clone --depth 1 https://github.com/pengzhang91/lean-ir-tool ~/.local/share/peerforge/lean-ir-tool
cd /path/to/ir-project
(cd lean && lake build)
python3 /path/to/repo/development/code/scripts/lean_ir_service.py \
  --tool ~/.local/share/peerforge/lean-ir-tool \
  --project "$PWD" \
  --gf "$GF_BIN" \
  --port 7711 --warm
```

`--warm` pays the cold start once at startup. The service then serves the
cached readings.

## Contract

| method | path | result |
|---|---|---|
| GET | `/health` | `configured`, `missing`, `ready`, `fingerprint`, `pages`, `last_error` |
| POST | `/warm` | re-run `reader.py --write --all` and `glossary.py --write` |
| GET | `/pages` | every `Readings/*.md` as `{name,title,text,bytes}` |
| GET | `/page?name=Outputs` | one page; 400 on an unsafe name, 404 when absent |

Loopback only. There is no network egress, no upload, and no arbitrary file
read. A page is capped at 1 MB.

## Reading the output in the final-output canvas

A code block may carry a `gloss` string. The shared final-output canvas renders
that English reading first and keeps the formal source behind a closed
`summary`:

```json
{"type":"code","lang":"lean","text":"theorem t : True := by trivial",
 "gloss":"The proposition t is true."}
```

The service is the producer of that text. The task declares the mapping
explicitly in `tasks/<id>/lean_ir_map.json`:

```json
{"version": 1, "artifacts": {"final/Proof.lean": "Outputs"}}
```

`adverge/lean_ir_client.py` reads that file, asks `/page?name=Outputs`, and
attaches the text as `gloss` to that exact artifact. An artifact without a
mapping is not attached to a page; a service outage is absence, not a guess.
The reader then falls back to the labelled source, which is why it never
invents an English reading.

## Verified against upstream

On 2026-12-11 the upstream example was run from a temporary checkout with GF
3.12 and Lean 4.36:

- `lake build` passed;
- `reader.py --write --all` reported **2/2 readings checked**;
- the negative control was rejected by the kernel and the variant was accepted.

The service's own tests use a fake tool, so they exercise the cache, health,
page reads and HTTP contract without Lean or GF:

```sh
python3 -m pytest -q tests/test_lean_ir_service.py
```
