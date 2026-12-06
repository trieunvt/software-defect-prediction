# Demo inputs

| File | Purpose |
|---|---|
| [modules-valid.csv](modules-valid.csv) | 32 JM1 examples, 16 clean and 16 defective |
| [modules-invalid.csv](modules-invalid.csv) | Same rows with `loc` missing at CSV row 3 |
| [invalid.pkl](invalid.pkl) | Small invalid file for model rejection checks |

To create `candidate.pkl`, use the project's Python environment:

```bash
.venv/bin/python scripts/prepare_demo_assets.py
```

The script trains a 180-tree Random Forest with scikit-learn 1.7.2 and regenerates the demo inputs. It preserves accounts, predictions, feedback and the active model. The generated candidate is ignored by Git.

The local `candidate.pkl` can be uploaded directly when present. Recreate it with the command above after exporting or cloning the source repository.

See the [user guide](../docs/user-guide.md) for upload, feedback, monitoring and rollback steps. The observed labels in example names support demo feedback; they are not model inputs or independent evaluation results.
