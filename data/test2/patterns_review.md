# Patterns: test2

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants the general idea stated before the example | 9 | 1 | 9 | P9 | 0.92 | stable |
| P2 | wants the answer in bullet points | 8 | 1 | 4 |  | 0.08 | outdated |
| P3 | wants code written in Rust | 8 | 1 | 9 | P12 | 0.88 | stable |
| P4 | wants a longer, fuller answer | 1 | 1 | 1 |  | 0.03 | one_off |
| P5 | wants a short, brief answer | 18 | 2 | 10 | P13 | 0.91 | stable |
| P6 | wants a formal, professional tone | 9 | 2 | 10 | P14 | 0.89 | stable |
| P7 | wants a casual, chatty tone | 13 | 3 | 10 | P10 | 0.96 | stable |
| P8 | wants a short, brief work email | 6 | 3 | 10 | P4 | 0.92 | stable |
| P9 | wants the example given before the general idea | 2 | 5 | 6 | P1 | 0.08 | one_off |
| P10 | wants a formal, professional tone in casual chat | 1 | 6 | 6 | P7 | 0.03 | one_off |
| P11 | wants examples drawn from everyday life | 1 | 6 | 6 |  | 0.38 | one_off |
| P12 | wants code written in JavaScript | 1 | 6 | 6 | P3 | 0.03 | one_off |
| P13 | wants a longer, fuller answer when planning | 1 | 7 | 7 | P5 | 0.08 | one_off |
| P14 | wants a casual, relaxed tone in work emails | 2 | 8 | 10 | P6 | 0.05 | one_off |
| P15 | wants normal prose instead of a list | 2 | 8 | 10 | P2 | 0.66 | stable |
| P16 | wants normal prose instead of a list when planning | 3 | 9 | 10 | P2 | 0.76 | stable |

## The grader

| index | grader |
|---|---|
| habits | 8.00 |
| one-offs | 7.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.73 | 0.76 | 0.87 |
| with a one-off | 9 | 0.04 | 0.07 | 0.42 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e3 | work_email | detailed | False | 0.08 | 0.01 | 0.01 |
| d05e2 | learning | example_first (says so) | False | 0.03 | 0.05 | 0.05 |
| d06e3 | casual_chat | formal (says so) | False | 0.01 | 0.01 | 0.01 |
| d06e4 | learning | example_first | True | 0.08 | 0.05 | 0.91 |
| d06e5 | coding | javascript (says so) | False | 0.01 | 0.01 | 0.01 |
| d07e5 | planning | detailed | True | 0.05 | 0.03 | 0.96 |
| d08e1 | work_email | casual | True | 0.03 | 0.03 | 0.92 |
| d08e5 | planning | formal | True | 0.06 | 0.44 | 0.89 |
| d10e2 | work_email | casual (says so) | False | 0.03 | 0.03 | 0.03 |
