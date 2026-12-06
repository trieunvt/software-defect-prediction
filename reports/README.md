# UI report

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
