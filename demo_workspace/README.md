# Feedback-loop demo workspace

`src/calculator.py` intentionally contains a one-line bug: `add` subtracts.
The test in `tests/test_calculator.py` expects correct addition. This directory
is isolated from the main Harness project so an agent can safely demonstrate:

`run_tests -> observe failure -> read file -> write fix -> run_tests -> finish`
