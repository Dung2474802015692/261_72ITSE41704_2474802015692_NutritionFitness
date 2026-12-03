# Lecturer feedback on the proposal and how it is addressed

The proposal received **7/10**. The Guidelines (Section 9) state that the Final Report is marked partly on whether
the feedback was acted on. This file records each point and what is done about it. The final report repeats this
table.

## Strengths noted by the lecturer

- 14 testable functional requirements with value limits.
- 8 measurable non-functional requirements.
- 4 business rules with cited formulas.
- 7 use cases with specifications.
- 12 example test cases.
- IEEE references.

All of these are kept. The 12 test cases now have automated tests that pass (see `docs/test-log.md`).

## Points to improve

| # | Feedback | Can it still be fixed? | Action in the final submission |
|---|---|---|---|
| 1 | Submitted very late (19–20/11/2026, Week 10 instead of Week 3), despite reminders | No | Stated plainly in Chapter 1 (time scope) and Chapter 4 (limitations). No excuse is offered. |
| 2 | The plan covers 10 days, not 10 weeks | No, for the past | Chapter 4 shows the **actual** timeline with real dates, taken from the Git history, next to the planned one. No weekly rows are invented for weeks in which no work was done. |
| 3 | No use-case diagram or other figures | **Yes** | Chapter 3 adds a UML use-case diagram, a class diagram that matches `src/nutrilog`, sequence diagrams for UC-02 and UC-03, an ERD that matches `schema.sql`, the layered architecture and screenshots. Each is numbered, captioned and referred to in the text. |
| 4 | Table numbering errors ("Table .", Table 2 listed before Table 1) | **Yes** | Cause: the caption numbers were Word fields that had not been refreshed in the same order as the list of tables. In the final report, captions and cross-references are written as fixed text and checked by a script (each number appears once, in order, and every "Table n" or "Figure n" in the text has a caption). |
| 5 | Repository created on 20/11 | Correction needed | The proposal said the repository would be created on 20/11/2026. In fact it was created on **22/10/2026** with one skeleton commit (FastAPI and PostgreSQL). Development resumed on **03/12/2026**. The final report corrects the proposal's statement and shows the commit history as it is. |

## What this means for the rubric

- **Collaborative development and version control (CLO2):** the history cannot show commits spread over five weeks.
  The report says so and does not change any commit date.
- **System design and user interface (CLO3):** points 3 and 4 above are the main gains still available.
