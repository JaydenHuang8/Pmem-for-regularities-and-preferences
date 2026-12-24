# Patterns: dev0

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants fuller, more detailed answers | 26 | 1 | 10 | P7 | 0.95 | stable |
| P2 | wants a concrete example first, explanation after | 8 | 1 | 8 | P10 | 0.82 | stable |
| P3 | wants code written in Rust | 3 | 1 | 2 |  | 0.12 | outdated |
| P4 | wants a casual, friendly tone | 14 | 1 | 10 | P9 | 0.92 | stable |
| P5 | wants flowing prose instead of lists | 15 | 1 | 10 | P12 | 0.95 | stable |
| P6 | wants a formal, professional tone | 8 | 2 | 8 | P11 | 0.50 | stable |
| P7 | wants shorter, briefer answers | 1 | 3 | 3 | P1 | 0.03 | one_off |
| P8 | wants code written in JavaScript | 3 | 6 | 9 | P3 | 0.82 | stable |
| P9 | wants a formal, professional tone in casual chat | 2 | 6 | 8 | P4 | 0.04 | one_off |
| P10 | wants explanation first, code example after | 2 | 7 | 10 | P2 | 0.10 | one_off |
| P11 | wants a casual, chatty tone in work email | 2 | 7 | 10 | P6 | 0.15 | one_off |
| P12 | wants bulleted lists instead of flowing prose | 1 | 9 | 9 | P5 | 0.03 | one_off |
| P13 | wants shorter, briefer answers in casual chat | 1 | 10 | 10 | P1 | 0.08 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 6.00 |
| one-offs | 6.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.79 | 0.80 | 0.87 |
| with a one-off | 9 | 0.05 | 0.05 | 0.24 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d03e5 | coding | concise (says so) | False | 0.01 | 0.01 | 0.01 |
| d06e4 | casual_chat | formal (says so) | False | 0.01 | 0.03 | 0.03 |
| d07e1 | coding | explanation_first | True | 0.04 | 0.07 | 0.95 |
| d07e3 | work_email | casual | False | 0.04 | 0.10 | 0.10 |
| d08e2 | casual_chat | formal | False | 0.12 | 0.03 | 0.03 |
| d09e5 | planning | bullets (says so) | False | 0.01 | 0.01 | 0.01 |
| d10e0 | coding | explanation_first (says so) | False | 0.07 | 0.07 | 0.07 |
| d10e1 | casual_chat | concise | False | 0.03 | 0.03 | 0.03 |
| d10e3 | work_email | casual | True | 0.10 | 0.10 | 0.95 |
