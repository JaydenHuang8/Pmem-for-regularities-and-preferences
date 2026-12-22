# M0: Scaffolding (Dec 22, 2026)

**Done:** config, schemas, cached Claude wrapper, Qwen wrapper, stubs, episode store with
situation filter, 6 of 11 conditions, judge format and parsing, results writer.

**Check:** the dry run (1 day, 2 episodes, 3 eval items, 6 conditions) writes 18 rows, and
13 tests pass. All of it used stub models, so the scores mean nothing.

**Not tested yet:** the Qwen and bge-small wrappers (need the GPU) and real Claude calls
(need the key).

**Placeholders:** user generator (M1), judge validation (M2), text_profile (M3), real distillation
data and adapter training (M4), patterns, grader and gating (M5), hybrid (M6).

**Deviations from the plan**
- Added `check_setup.py` and `tests/`.
- Temperature is never sent to Claude: Haiku 5.5 and Sonnet 5.6 don't accept it. Reruns are
  reproducible through the cache instead.
- Added result columns: `one_off_seen` (had the one-off happened by this checkpoint?),
  `n_episodes_dropped`, `adapter`, `is_stub`.

**Questions raised, all approved by Jayden on Dec 22, 2026 and now implemented**
1. The hybrid and its adapter-only comparison are evaluated before the night's consolidation.
2. Probes for one-offs that haven't happened yet are left out of the one-off rate.
3. The judge records `follows_old_value` on drift probes.
