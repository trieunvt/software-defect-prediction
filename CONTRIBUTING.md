# Development workflow

Use Git Flow: `main` contains releases, `develop` integrates changes, and `feature/*` branches start from develop.

## Feature changes

```bash
git switch develop
git switch -c feature/short-description
# Make and verify the change.
git add <files>
git commit -m "feat(scope): describe the change"
git switch develop
git merge --no-ff feature/short-description
git branch -d feature/short-description
```

Use `feat`, `fix`, `docs`, `test`, `build` or `chore` in commit subjects. Keep commits focused and include the relevant tests.

## Release

1. Create `release/X.Y.Z` from develop.
2. Run the automated checks and build the report.
3. Merge the release into main with `--no-ff`.
4. Add the generated report PDF to the release commit on main with `git add -f`, then create an annotated `vX.Y.Z` tag.
5. Merge source changes from the release branch back into develop and remove the release branch.

Generated report PDFs belong to release commits on main. The source specification PDF is a build input and remains versioned. Do not commit videos, trained models, local accounts, feedback logs, Python environments or build intermediates.

Hotfix branches start from main and merge back into main and develop.

## Checks

```bash
.venv/bin/python -m pytest -q
node --check static/app.js
bash -n start.sh
```

Browser checks require a disposable workspace because they create accounts, predictions, feedback and model versions. See the README for setup.
