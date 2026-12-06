# Reports

## Final report

The final report covers stakeholders, algorithm theory, system design, JM1 EDA and preprocessing, training/deployment, evaluation and limitations. Contact details and the two submission links are in `final/submission-config.json`. Empty URLs render as `[LINK_DRIVE]` and `[LINK_YOUTUBE]`.

After reproducing EDA and baseline outputs, run from the repository root:

```bash
python3 scripts/build_final_materials.py --output ../final-project-submission
```

This requires Pandoc, pdfLaTeX, latexmk, VnTeX and TikZ. It builds the final report and manuals, then copies the dataset, EDA results, evaluation and baseline model into the submission folder. The user supplies the source ZIP and both URLs. See [final manuals](../docs/final-manuals.md) for the complete workflow.

The release PDFs are `outputs/final-report.pdf` and `outputs/final-manuals.pdf`; all build intermediates stay outside Git.

## UI progress report

LaTeX source for the mockup and UI progress report, with 10 content pages. The cover is taken from the approved specification PDF; the report images are in `images/ui/current/`.

## Build

Install TeX Live or MacTeX with pdfLaTeX, latexmk, VnTeX, TikZ and pdfpages. From this directory:

```bash
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
mkdir -p outputs
cp main.pdf outputs/mockup-report.pdf
```

Keep `../docs/project_specs_group8.pdf` available: it supplies the approved cover. Generated PDFs and LaTeX intermediates are ignored during development.

The compiled PDF is included at release tags under `outputs/mockup-report.pdf`. Source and images are versioned with development changes. See [CONTRIBUTING](../CONTRIBUTING.md) for the release workflow.

Local historical report outputs, review feedback and presentation notes are kept in `archive/`. Videos remain in `outputs/`. Both are excluded from normal Git commits; the current report PDF is included only at releases.
