# Submission checklist (Guidelines, Section 12)

Status on 03/12/2026. "Student" marks a step that only the student can do or decide.

## 12.2 Before submitting the Final Project Report

| Item | Status | Evidence or action |
|---|---|---|
| Every chapter of the template is present and in order | Done | `docs/report/check_report.py` checks all 89 headings and sub-items of the template |
| Requirements match what was built; unimplemented functions listed with reasons | Done | Report Section 2.3 (status column), Section 3.3.3 |
| UML use-case, class and sequence diagrams and the ERD match the code | Done | Generated from the code and the schema by `docs/diagrams/make_diagrams.py` |
| Every implemented function has a description, inputs and outputs, and a screenshot with realistic data | Done | Report Section 3.3.2, functions 1 to 8 |
| Test-case table complete, with actual results, pass/fail and bugs found and fixed | Done | Report Table 3.9 (32 cases), Table 3.10 (D-01), Appendix D (52 automated tests) |
| Figures and tables numbered, captioned and referred to in the text | Done | `check_report.py`: numbering, captions, cross-references |
| References complete and consistent; every citation in the list | Done | IEEE style, numbered in order of first use, checked by script |
| AI-use declaration (Appendix B) and contribution table (Appendix C) included | **Student** | Both included. The last column of Appendix B must be filled in by the student. |
| Repository clean, tagged v1.0, builds from a fresh clone by following the README | **Student** | Fresh clone works (`docs/test-log.md`). The branch is not pushed and v1.0 is not tagged yet. |
| PDF and DOCX submitted, correctly named; repository link included and accessible | **Student** | Name: `2474802015692_NguyenDung_ApplicationProgrammingProject`. Download the upload again to check it opens. |

## 12.3 Repository health check

| Item | Status |
|---|---|
| Commits from every member across at least five weeks | **Not met.** One commit on 22/10/2026, the rest on 03/12/2026. Stated in the report; no dates are changed. |
| Commit messages describe changes | Done |
| main builds; no dead code; no secrets committed | `.env` and the database are ignored; only `.env.example` is committed. `main` builds once the branch is merged. |
| The three release tags exist | **Not met.** Only v1.0 can be created honestly; the report explains why v0.1 and v0.2 do not exist. |
| A fresh clone plus the README produces a running application | Done on Windows 11; Ubuntu not tested |

## Steps left for the student

1. Read the whole report, especially Section 4.2 and Appendix B, and change anything that does not describe your own work and skills.
2. Fill in the last column of Appendix B, saying how you checked each AI-produced part.
3. Push `feature/flask-core`, merge it into `main` through a pull request, tag the merged commit `v1.0`, and make sure the lecturer can open the repository.
4. Check a fresh clone from GitHub with the README commands.
5. Submit the PDF and the DOCX to CTE, then download both again to check they open.
