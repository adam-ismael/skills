# Test value and deletion

Use this pass for tests added, changed, or deleted by the pull request (PR). Also use it for an unchanged test when the change directly makes that test obsolete.

Treat tests as maintained code. Prefer the smallest suite that protects distinct behavior and gives useful failure signals. A test can help during red-green-refactor and still have no lasting regression value.

## Identify the signal

For each candidate test, answer these questions:

- What observable behavior or interaction contract does the test protect?
- Which trigger, input class, and plausible production defect make the test fail?
- Does the expected result come from an independent requirement, or does it repeat the production implementation?
- Which surviving test detects the same defect?
- Does this test add a distinct boundary, failure mode, consumer, test layer, or diagnostic signal?

A change-detector test restates how the current implementation works. It does not independently check required behavior. Common signals include:

- The expected value reproduces the production algorithm.
- Mocks replay internal calls without checking a required result or side effect.
- Assertions fix an internal call count or order that is not part of a contract.
- A snapshot fixes representation details that callers do not depend on.
- A behavior-preserving refactor requires mechanical changes to many tests.

Treat these signals as leads, not proof. An interaction, call count, order, or representation can be the required contract. Examples include retry limits, transaction boundaries, wire formats, audit events, and exactly-once side effects.

## Choose the smallest safe action

- **Delete** the test when it detects no plausible useful defect. Also delete it when another test detects the same defect and the candidate adds no distinct signal.
- **Consolidate** tests when they protect the same behavior and input class. Preserve separate cases when they represent distinct boundaries or improve diagnosis.
- **Rewrite** the test when the behavior matters but the assertion mirrors the implementation or derives its expected result from it.
- **Restore or strengthen** a test when the PR removes a distinct signal and no surviving test protects it.
- **Keep** the test when it protects a distinct requirement, boundary, error path, recovery path, external contract, side effect, permission, platform case, or historical regression trigger. Keep overlapping test layers when each provides useful speed, isolation, or diagnosis.

Similar setup, names, assertions, or line coverage do not prove redundancy. A passing suite after removal does not prove that the remaining tests detect the same defect.

When practical, create a temporary copy from `reviewed_head` and introduce a plausible bad production change there. Confirm that a surviving test still detects it. Keep the reviewed checkout unchanged.

If the evidence does not establish duplicated signal, missing signal, or an implementation-derived assertion, drop the corresponding finding. Ask one direct question only when an unknown contract could justify the test.

## Write the finding

Name the behavior or regression signal first.

For deletion or consolidation, identify the surviving protection or explain why the test detects no required behavior. State the concrete maintenance cost.

For rewriting, name the required behavior. Explain why the current assertion repeats the implementation, then identify an independent result or effect to check.

For restoration or strengthening, name the lost signal. State a plausible regression that can now pass and its concrete impact.

Recommend one action: delete, consolidate, rewrite, restore, or strengthen.

Group candidates that share one cause. Do not create one comment for every repeated test row.
