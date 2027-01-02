# PONYTAIL contract (Part 47, Part 129)

Anti-slop rules applied to every draft before verification.

1. **No decoration.** A function that exists only to be called by itself, a
   comment that restates the code, or a wrapper around one expression is
   removed.
2. **No speculative generality.** No `**kwargs` plumbing, registry, or plugin
   hook unless the task names one.
3. **No dead branches.** `if False:`, unreachable `return`, and catch-all
   `except:` are defects.
4. **No tautological tests.** `assert True`, `assert 1 == 1`, and a test that
   calls nothing are rejected.
5. **Name what you return.** Annotate return types; a function without a
   contract is not finished.
6. **One screen.** A module that needs more than a screen to understand is a
   split, not a comment.

The gate is deterministic: `adverge/phases/critique.py` and
`adverge/subsystems/assertion_scorer.py` implement these checks; the contract
text is the human explanation, not a second source of truth.