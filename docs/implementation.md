# Architecture and requirements

The [approved specification](project_specs_group8.md) defines three roles and eight functional requirements.

## Requirement coverage

| Requirement | Implementation |
|---|---|
| FR-01: account management | Admin creates, edits, assigns roles and locks accounts through Accounts. |
| FR-02: activity logs | System log provides event filters and pagination; request status and timings are recorded. |
| FR-03: feedback performance | Data Scientist views accuracy, precision, recall, F1, confusion matrix, coverage and time/version filters. |
| FR-04: model updates | Upload creates a validated candidate; activation is explicit; archives support rollback. |
| FR-05: feedback export | Dataset & feedback exports reviewed observations and full history as CSV. |
| FR-06: defect prediction | User enters 21 metrics or imports CSV and receives a probability, label, threshold and model version. |
| FR-07: observed feedback | Users review their own predictions as Correct/Incorrect; the latest review replaces an earlier review. |
| FR-08: personal history | Server-side ownership checks restrict history and details to the signed-in User. |

## Components

The browser calls authenticated FastAPI endpoints. The server loads a scikit-learn bundle into memory for inference. Local JSON/JSONL stores accounts, predictions, reviews and events; feedbacks.csv is regenerated from the latest reviews.

The offline CLI and notebook train models separately from the web interface. A bundle contains a classifier, the ordered feature schema, threshold and evaluation metadata.

Model upload runs validation in a separate process. Activation verifies the validated artifact hash and expected active version before replacing disk and memory. Rollback validates an archive again. Historical predictions retain their original version and explanation.

## Authentication

Passwords use PBKDF2 hashes. Opaque server-side sessions use HttpOnly, SameSite cookies and Secure cookies over HTTPS. API role checks enforce access; users cannot submit another account's identity to obtain permissions. Account changes revoke affected sessions, and a server restart revokes all sessions.

## Feedback interpretation

For a predicted label `p`, Correct sets the observed label to `p` and Incorrect sets it to `1 - p`. Unreviewed rows are excluded from feedback metrics. Exported history retains unreviewed records with empty observed labels.

User feedback is an observation that requires supporting test evidence. Offline holdout evaluation and feedback performance are reported separately.

## Explanations and monitoring

Individual explanations replace one metric at a time with its reference median and measure the probability change. These effects do not add together and do not identify a code defect's cause.

Permutation importance measures the ROC-AUC change when each metric is shuffled on a fixed reference sample. The sample may overlap training data, so it is not an independent quality benchmark.

Performance groups predictions by date and version using the latest feedback. F1 needs at least five reviews per period/version. Input monitoring uses all selected predictions; PSI requires at least 30 inputs and is a signal to inspect the distribution.

## Operations and checks

Run one application worker. Sessions and update locks are process-local. Web activation updates the serving model immediately; local CLI activation requires restarting a running server. Logs record actions and status without passwords or session tokens.

The API suite covers role boundaries, ownership, feedback, exports, validation, activation, rollback, restart persistence, CSV transactions and monitoring. Launcher tests cover arguments, busy ports and preservation of existing directories. Browser checks operate on disposable workspaces.

See [deployment](deployment.md), [dataset evaluation](dataset-training.md) and the [user guide](user-guide.md).
