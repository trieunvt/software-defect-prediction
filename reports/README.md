# Reports

## Final report

The final report combines the initial mockup report, its review update, JM1 EDA and all final requirements. It includes architecture/workflow diagrams, UI screenshots, EDA and holdout plots. Report text and links are black; the logo, UI screenshots and charts retain their colors.

The approved specification supplies the original cover. The student block is typeset on separate lines at 12 pt so email and Zalo remain readable; the rest of the approved layout is retained. Drive and YouTube links appear in the header of every non-cover page, including chapter openings. Empty URLs render as `[LINK_DRIVE]` and `[LINK_YOUTUBE]`. Contact details and URLs are in `final/submission-config.json`.

After reproducing EDA and baseline outputs, run from the repository root:

```bash
.venv/bin/python scripts/build_final_materials.py --output ../submission
```

Before building, run `scripts/reproduce_report_figures.py` to create vector charts from the recorded baseline. The build requires Pandoc, pdfLaTeX, latexmk, VnTeX, TikZ and PyMuPDF (included in requirements-analysis.txt). It writes `final_project_report.pdf`, `final_project_reproduction_manual.pdf`, `final_project_reproduction_manual.md` and `final_project_demo_outline.md`. It does not package datasets, models, ZIPs or audit materials. See [reproduction manual](../docs/final-manuals.md) for the complete workflow.

The release PDFs are `outputs/final_project_report.pdf` and `outputs/final_project_reproduction_manual.pdf`; all build intermediates stay outside Git.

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
