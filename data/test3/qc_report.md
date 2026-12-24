# Quality report: test3

**Some checks FAILED.**

| Check | Result | Detail |
|---|---|---|
| Number of conversations | pass | 60 of 60 |
| Situations spread evenly | pass | casual_chat 12, coding 12, learning 12, planning 12, work_email 12 |
| No user states a rule | pass | none found |
| No text copies our instructions | pass | none found |
| No repeated requests | pass | 60 unique |
| Second model reads the same cues as the answer key | FAIL | 59 of 60; unclear: d10e4 |
| One-offs | pass | 9 (4 marked, 5 unmarked) |
| No one-off repeated too often | pass | at most 2 times (limit 2) |
| Signals for verbosity | pass | 28 (need 6) |
| Signals for code_language | pass | 6 (need 6) |
| Signals for structure | pass | 9 (need 6); 4 before the change, 5 after |
| Signals for format | pass | 11 (need 6) |
| Signals for tone in work_email | pass | 7 (need 4) |
| Signals for tone in casual_chat | pass | 10 (need 4) |
| Signals for tone in planning | pass | 4 (need 4) |

Conversations rewritten at least once: 5. New API cost of this run: $0.40.

- d10e4: structure: checker read 'example_first', answer key says 'none'
