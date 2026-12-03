# Changes from the proposal

| Proposal | What was built | Reason |
|---|---|---|
| Chart.js, copied into the repository | The 30-day intake and weight charts are SVG drawn by the server. A data table is included for screen readers. | Two simple charts did not justify a JavaScript library. The page needs no download and no internet access. |
| Profile and goal saved as two records | Both are saved in **one transaction**. A refused goal saves nothing (UC-02, alternative 4a). | The proposal says "nothing is saved" when the goal is refused. |
| "Energy remaining" (FR-09) | Remaining = target − intake. Workouts are shown but **not added back**. | The activity factor in BR-02 already counts planned exercise. Adding workouts again would count it twice. |
| Editing an entry (FR-13) | When the amount changes, the values are scaled from the entry itself, not from the food database. | Past entries keep their values after a food is edited or deactivated (UC-07, 4a). |
| Logged recipe entry | Stores one serving's weight (total grams ÷ servings) and the per-serving values. | Lets the entry be edited in grams like any other entry. |
| Repository skeleton (22/10/2026, FastAPI and PostgreSQL) | Replaced by Flask and SQLite. | The proposal chose Flask and SQLite. The old skeleton was never developed further. |
| "The repository is created on 20/11/2026" (Sections 1.3 and 4) | The repository has existed since 22/10/2026 and has one skeleton commit from that day. The Flask work began on 03/12/2026. | The proposal's statement was wrong. The history is reported as it is. |
| Extra protection not in the proposal | CSRF token on every form; the redirect after login follows local paths only. | Basic web security for forms that change data. |

The scope did not change. Six Must use cases, the Should use case UC-06 and the Could weekly summary (FR-14) are
implemented.
