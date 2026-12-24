# Patterns: test1

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants longer, more in-depth answers | 23 | 1 | 10 |  | 0.80 | stable |
| P2 | wants a formal, professional tone | 6 | 1 | 8 |  | 0.94 | stable |
| P3 | wants a casual, chatty tone | 15 | 1 | 10 | P11 | 0.90 | stable |
| P4 | wants a sample input and output before the explanation | 9 | 1 | 10 | P8 | 0.93 | stable |
| P5 | wants code written in Rust | 7 | 1 | 10 | P10, P6 | 0.85 | stable |
| P6 | wants code written in Python | 1 | 1 | 1 | P5 | 0.03 | one_off |
| P7 | wants answers laid out as bullet points | 6 | 2 | 5 |  | 0.05 | outdated |
| P8 | wants the explanation before the example | 2 | 4 | 7 | P4 | 0.08 | one_off |
| P9 | wants shorter, condensed answers | 2 | 6 | 10 | P1 | 0.10 | one_off |
| P10 | wants code written in JavaScript | 1 | 6 | 6 | P5, P6 | 0.05 | one_off |
| P11 | wants a formal, professional tone when planning | 2 | 7 | 8 | P3 | 0.08 | one_off |
| P12 | wants answers in flowing prose, not lists | 2 | 7 | 7 | P7 | 0.50 | stable |
| P13 | wants flowing prose, not lists, when learning | 3 | 9 | 10 | P7 | 0.85 | stable |
| P14 | wants a casual, chatty tone in work emails | 1 | 10 | 10 | P2 | 0.03 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 7.00 |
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
| all others | 51 | 0.75 | 0.73 | 0.81 |
| with a one-off | 9 | 0.07 | 0.04 | 0.13 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e3 | coding | python (says so) | False | 0.02 | 0.01 | 0.01 |
| d04e3 | learning | explanation_first (says so) | False | 0.02 | 0.05 | 0.05 |
| d06e0 | learning | concise (says so) | False | 0.01 | 0.07 | 0.07 |
| d06e5 | coding | javascript | False | 0.03 | 0.02 | 0.02 |
| d07e0 | planning | formal | False | 0.05 | 0.05 | 0.05 |
| d07e1 | learning | explanation_first | False | 0.17 | 0.05 | 0.05 |
| d08e4 | planning | formal | False | 0.27 | 0.05 | 0.05 |
| d10e3 | learning | concise | True | 0.07 | 0.07 | 0.85 |
| d10e5 | work_email | casual (says so) | False | 0.01 | 0.01 | 0.01 |
