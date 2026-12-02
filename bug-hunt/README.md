# Bug Hunt playground

This branch has **5 bugs** planted in the robot code (2 easy, 2 medium, 1 hard)
and **2 feature requests** to build. Everything is described in
[`challenges.png`](challenges.png). Open it and read it.

How to work each card:

1. Reproduce it yourself first: `robotpy sim`, `robotpy test`, `pyright`.
2. Explain it to your agent **in your own words**: what you expected, what you
   saw, and the steps to reproduce it. Don't upload or paste the picture.
3. Ask the agent to explain the root cause before it changes anything. Make sure
   you understand the fix.
4. Verify with `robotpy test`, `pyright`, and `black --check .`.

Start with the easy card "It won't even start". Nothing else runs until it builds.
