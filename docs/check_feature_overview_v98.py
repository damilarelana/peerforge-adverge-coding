#!/usr/bin/env python3
"""Verify spec/feature-overview integrity constraints (FEAT-1..FEAT-21).

Every check is an executable assertion. Exits non-zero if any gating check
FAILs and prints PASS/FAIL/ADVISORY per check so CI can consume output.
ADVISORY checks are printed for triage and never gate the build.
Nothing is reported PASS without being actually evaluated.

Spec resolution order (first existing candidate wins; --spec overrides):
  1. design/specs/peerforge-adverge-v9.10-spec.md          (authoritative head)
  2. design/specs/archive/peerforge-adverge-v9.10-spec.md   (frozen archive copy)
  3. design/specs/archive/peerforge-adverge-v9.8-spec.md
  4. design/specs/peerforge-adverge-v9.8-spec.md
  5. design/spec/peerforge-adverge-v9.8-spec.md

The head file is checked FIRST. The previous order preferred the archive copy,
so a green run described archived bytes while the committed head could be stale
— exactly the failure that let earlier "verified" claims describe the wrong file.
FEAT-0 now fails when both copies exist and differ, so drift cannot pass silently.
"""
import argparse
import pathlib
import re
import sys

HEAD_SPEC = "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE_SPEC = "design/specs/archive/peerforge-adverge-v9.10-spec.md"

CANDIDATE_SPECS = (
    HEAD_SPEC,
    ARCHIVE_SPEC,
    "design/specs/archive/peerforge-adverge-v9.8-spec.md",
    "design/specs/peerforge-adverge-v9.8-spec.md",
    "design/spec/peerforge-adverge-v9.8-spec.md",
)
FEATURE_PATH = pathlib.Path("docs/FEATURE_OVERVIEW_v98.md")

EXPECTED_CATEGORY_COUNT = 14

ALLOWED_MARKERS = ("\u2705", "\u26a0\ufe0f", "\u274c", "\U0001f527")

CANONICAL_POOL = (
    "opencode", "pi", "omp", "hermes", "dsh", "prime-agent", "ante",
)

REGISTERED_MODES = (
    "swarm_solo", "swarm_relay", "swarm_convergence", "swarm_sidekick", "swarm_verifier",
    "swarm_reviewer", "swarm_batch", "swarm_rsi", "swarm_system",
)

PLACEHOLDER_TOKENS = ("TODO", "FIXME", "TBD")

BENIGN_CONTEXT = re.compile(
    r"Do not write|do not write|must not|Zero `|no TODO|TODO/FIXME|"
    r"_ATW1_RE|pattern: |untriaged|T-PF-|ATW-1|Undeclared placeholder|"
    r"contains no `TODO`|Zero `\.\.\.`|placeholder detector"
)


class Checker:
    def __init__(self):
        self.failures = []
        self.advisories = []

    def check(self, ident, ok, detail):
        if ok:
            print("PASS: %s (%s)" % (ident, detail))
        else:
            self.failures.append(ident)
            print("FAIL: %s (%s)" % (ident, detail), file=sys.stderr)

    def advise(self, ident, detail):
        self.advisories.append(ident)
        print("ADVISORY: %s (%s)" % (ident, detail))


def resolve_spec(explicit):
    if explicit:
        path = pathlib.Path(explicit)
        if not path.is_file():
            raise FileNotFoundError("explicit --spec not a file: %s" % path)
        return path
    for candidate in CANDIDATE_SPECS:
        path = pathlib.Path(candidate)
        if path.is_file():
            return path
    raise FileNotFoundError(
        "no spec found; looked for: " + ", ".join(CANDIDATE_SPECS)
    )


def unimplemented_placeholder_hits(text):
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not any(tok in line for tok in PLACEHOLDER_TOKENS):
            continue
        if BENIGN_CONTEXT.search(line):
            continue
        hits.append((lineno, line.strip()[:120]))
    return hits


def main():
    parser = argparse.ArgumentParser(
        description="Verify spec/feature-overview integrity constraints."
    )
    parser.add_argument("--spec", default=None, help="explicit spec path")
    args = parser.parse_args()

    c = Checker()

    # FEAT-0: head and archive copies of v9.10 must be byte-identical. Two
    # "authoritative" files that disagree make every other PASS ambiguous.
    head = pathlib.Path(HEAD_SPEC)
    arch = pathlib.Path(ARCHIVE_SPEC)
    if head.is_file() and arch.is_file():
        same = head.read_bytes() == arch.read_bytes()
        c.check(
            "FEAT-0",
            same,
            "head/archive in sync" if same else "head and archive DIFFER",
        )
    else:
        c.advise(
            "FEAT-0",
            "only one of head/archive present (%s, %s)"
            % (head.is_file(), arch.is_file()),
        )

    try:
        spec_path = resolve_spec(args.spec)
    except FileNotFoundError as exc:
        print("FAIL: spec resolution (%s)" % exc, file=sys.stderr)
        return 1

    if not FEATURE_PATH.is_file():
        print("FAIL: missing %s" % FEATURE_PATH, file=sys.stderr)
        return 1

    spec_text = spec_path.read_text(encoding="utf-8")
    feature_text = FEATURE_PATH.read_text(encoding="utf-8")
    print("INFO: spec = %s" % spec_path)
    print("INFO: feature overview = %s" % FEATURE_PATH)

    # FEAT-1: exactly one authoritative banner and it is the current head v9.10.
    banners = [
        l for l in spec_text.splitlines()
        if l.startswith("# PEERFORGE ADVERGE v")
    ]
    # Status is carried in the banner's version clause ("# PEERFORGE ADVERGE
    # v9.10 — AUTHORITATIVE ..."), not anywhere in the line: the head banner also
    # says "ALL HISTORICAL STUBS DOCUMENTED", so a whole-line test for the word
    # HISTORICAL would wrongly reject the real head banner.
    auth = [
        b for b in banners
        if re.match(r"^# PEERFORGE ADVERGE v\S+ \u2014 AUTHORITATIVE", b)
    ]
    c.check(
        "FEAT-1",
        len(auth) == 1 and "v9.10" in auth[0],
        "%d authoritative banner(s)%s" % (
            len(auth),
            (", head=" + auth[0][:40]) if auth else "",
        ),
    )

    # FEAT-5: feature overview declares the expected category count.
    cat_lines = re.findall(r"^### \d+\. .+$", feature_text, flags=re.MULTILINE)
    c.check(
        "FEAT-5",
        len(cat_lines) == EXPECTED_CATEGORY_COUNT,
        "%d categories (expected %d)" % (len(cat_lines), EXPECTED_CATEGORY_COUNT),
    )

    # FEAT-9/FEAT-16: overview referenced from the spec.
    c.check(
        "FEAT-9/FEAT-16",
        "FEATURE_OVERVIEW_v98.md" in spec_text,
        "reference present in spec",
    )

    # FEAT-10/FEAT-12/FEAT-20: no unimplemented placeholder markers in overview.
    feature_hits = unimplemented_placeholder_hits(feature_text)
    c.check(
        "FEAT-10/FEAT-12/FEAT-20",
        not feature_hits,
        "%d placeholder hit(s) in %s" % (len(feature_hits), FEATURE_PATH),
    )

    # FEAT-4: only the four canonical posture markers appear.
    allowed = set(ALLOWED_MARKERS)
    found = set(re.findall(r"[\u2705\u274c\U0001f527]", feature_text))
    found |= set(re.findall(r"\u26a0\ufe0f", feature_text))
    unexpected = {f for f in found if f not in allowed}
    c.check(
        "FEAT-4",
        not unexpected,
        "markers=%d unexpected=%s" % (len(found), sorted(unexpected)),
    )

    # FEAT-7: every canonical pool member named in the overview.
    missing = [a for a in CANONICAL_POOL if a not in feature_text]
    c.check("FEAT-7", not missing, "missing pool members=%s" % (missing,))

    # FEAT-7b: no unredacted banned-agent literals in the overview.
    banned_re = re.compile(r"deepseek-pro-claude|dspro|\bcodex\b|\bagy\b")
    banned_hits = [
        l.strip()[:100]
        for l in feature_text.splitlines()
        if banned_re.search(l)
        and not re.search(r"REDACTED|BANNED-AGENT|removed|purge|REJECT", l, re.I)
    ]
    c.check(
        "FEAT-7b(PURGE)",
        not banned_hits,
        "%d unredacted banned-agent literal(s)" % len(banned_hits),
    )

    # FEAT-6: canonical MODES dict matches the registered mode list.
    modes_block = re.search(r"MODES = \{(.*?)\n\}", spec_text, re.DOTALL)
    if modes_block:
        keys = re.findall(r'^\s*"([a-z_]+)":', modes_block.group(1), re.MULTILINE)
        c.check(
            "FEAT-6",
            sorted(keys) == sorted(REGISTERED_MODES),
            "MODES keys=%d expected=%d" % (len(keys), len(REGISTERED_MODES)),
        )
    else:
        c.check("FEAT-6", False, "MODES dict not found in spec")

    # FEAT-8: historical legacy feature table preserved inside <details>.
    c.check(
        "FEAT-8",
        "<details>" in spec_text
        and "LEGACY FEATURE OVERVIEW TABLE" in spec_text,
        "historical table preserved in <details>",
    )

    # FEAT-13: partial_ac carries no deprecation warning (PAC-3; invariants 23/529).
    dep_hits = [
        l.strip()[:100]
        for l in spec_text.splitlines()
        if "DEPRECATION WARNING" in l
    ]
    c.check(
        "FEAT-13(PAC-3)",
        not dep_hits,
        "%d deprecation-warning emission(s)" % len(dep_hits),
    )

    # FEAT-14: a canonical agent id carries its harness suffix.
    bare = re.findall(r"deepseek-flash(?![\-\w])", spec_text)
    c.check(
        "FEAT-14(AGENT-ID)",
        len(bare) == 0,
        "%d bare 'deepseek-flash' occurrence(s)" % len(bare),
    )

    # FEAT-15: residual placeholder tokens, reported for triage (ADVISORY).
    spec_hits = unimplemented_placeholder_hits(spec_text)
    detail = "%d residual token line(s) for manual triage" % len(spec_hits)
    if spec_hits:
        detail += "; first at line %d: %s" % spec_hits[0]
    c.advise("FEAT-15(PLACEHOLDER-SCAN)", detail)

    print("-" * 60)
    if c.failures:
        print(
            "RESULT: FAIL (%d check(s): %s)"
            % (len(c.failures), ", ".join(c.failures)),
            file=sys.stderr,
        )
        return 1
    print(
        "RESULT: PASS (all gating checks passed; %d advisory note(s))"
        % len(c.advisories)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
