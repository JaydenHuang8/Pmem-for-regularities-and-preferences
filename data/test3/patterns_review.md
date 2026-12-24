# Patterns: test3

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants a formal, professional tone in work emails | 7 | 1 | 7 | P13 | 0.70 | stable |
| P2 | wants shorter answers | 22 | 1 | 10 | P16 | 0.94 | stable |
| P3 | wants longer, fuller replies in casual chat | 1 | 1 | 1 |  | 0.06 | one_off |
| P4 | wants the core idea in plain words before the code | 4 | 1 | 4 |  | 0.10 | outdated |
| P5 | wants code written in Rust | 6 | 1 | 10 | P12, P6 | 0.93 | stable |
| P6 | wants code written in JavaScript | 1 | 1 | 1 | P5 | 0.03 | one_off |
| P7 | wants a relaxed, chatty tone | 14 | 2 | 9 |  | 0.91 | stable |
| P8 | wants answers laid out as a list | 1 | 2 | 2 |  | 0.03 | one_off |
| P9 | wants flowing prose instead of lists | 6 | 2 | 10 | P17 | 0.83 | stable |
| P10 | wants plans written as normal text instead of a list | 4 | 3 | 10 | P8 | 0.94 | stable |
| P11 | wants shorter replies in casual chat | 6 | 4 | 9 | P3 | 0.91 | stable |
| P12 | wants code written in Python | 1 | 4 | 4 | P5, P6 | 0.03 | one_off |
| P13 | wants a relaxed, chatty tone in work emails | 2 | 5 | 8 | P1 | 0.18 | one_off |
| P14 | wants a working example first, then the explanation | 3 | 6 | 9 | P4 | 0.85 | stable |
| P15 | wants a concrete example first, then the explanation | 2 | 7 | 9 | P4 | 0.73 | stable |
| P16 | wants longer, deeper explanations when learning | 1 | 8 | 8 | P2 | 0.03 | one_off |
| P17 | wants learning answers laid out as a list | 1 | 10 | 10 | P9 | 0.07 | one_off |
| P18 | wants a polished, professional tone in plans | 1 | 10 | 10 | P7 | 0.04 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 9.00 |
| one-offs | 8.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.72 | 0.80 | 0.89 |
| with a one-off | 9 | 0.05 | 0.04 | 0.14 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e2 | casual_chat | detailed | False | 0.12 | 0.02 | 0.02 |
| d01e5 | coding | javascript (says so) | False | 0.01 | 0.01 | 0.01 |
| d02e4 | planning | bullets | True | 0.12 | 0.01 | 0.94 |
| d04e3 | coding | python (says so) | False | 0.01 | 0.01 | 0.01 |
| d05e1 | work_email | casual | False | 0.05 | 0.12 | 0.12 |
| d08e2 | learning | detailed (says so) | False | 0.01 | 0.01 | 0.01 |
| d08e3 | work_email | casual | False | 0.12 | 0.12 | 0.12 |
| d10e1 | learning | bullets | False | 0.02 | 0.02 | 0.02 |
| d10e5 | planning | formal (says so) | False | 0.01 | 0.01 | 0.01 |
