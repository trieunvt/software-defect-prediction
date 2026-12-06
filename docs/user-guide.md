# User guide

Start the application and sign in with the account assigned to your role. Demo credentials are listed in the README.

## CSV prediction

1. As User, open New prediction and expand Assess multiple modules from CSV.
2. Select `demo-assets/modules-invalid.csv` and click Preview CSV. Row 3 reports a missing `loc` value; Run remains disabled.
3. Select `modules-valid.csv` and preview again. It contains 32 valid JM1 examples.
4. Review the rows, check the confirmation box and run the predictions.
5. Download the result CSV or open My history to inspect the saved assessments.

Preview does not create predictions. Files accept the 21 JM1 columns plus optional `source_file`, up to 200 rows and 2 MB.

## Explanations and feedback

Open a record in My history and expand Which metrics changed this estimate? The table compares each input with its reference median and displays the change in probability in percentage points. Each effect changes one input at a time; effects cannot be summed.

For JM1 examples, the module name includes the observed clean/defective label. Select Correct when it matches the prediction and Incorrect when it differs, then Save feedback. For other modules, use actual test or review evidence.

Overview lists a result-independent sample under Review requested. Data Scientist can view model-level Feature importance on Model.

## Performance

As Data Scientist, select a model version on Performance and refresh the report. From/To filters use UTC. Group by Week or Month to inspect prediction counts, reviewed counts, coverage and F1.

A period/version needs five reviews to appear on the F1 chart. The table still shows metrics for smaller samples and marks them Small sample. Input distribution changes uses all predictions of the selected version, including unreviewed inputs; PSI needs 30 inputs. With All model versions selected, the distribution panel uses the active model. A single period produces one chart point.

## Validate, activate and restore

Generate a candidate from the project directory:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

1. As Data Scientist, open Model and note active version A.
2. Upload `demo-assets/invalid.pkl`, confirm its source and click Upload and validate. The candidate is rejected and A remains active.
3. Upload `candidate.pkl`. A validated candidate waits for activation; A still serves predictions.
4. Inspect the report and choose Activate candidate. Confirm the change and verify active version B.
5. Under Archived versions, find A and choose Restore this version. Confirm that A is active again.

Use pickle only from a trusted publisher. Validation checks compatibility and resource use; it does not establish better prediction quality or make hostile pickle files safe.

## Export and administration

Dataset & feedback provides feedbacks.csv for reviewed observations and full history CSV for all predictions. Both retain model versions.

Admin manages accounts and roles through Accounts and inspects events through System log. My account allows every role to change its own password.
