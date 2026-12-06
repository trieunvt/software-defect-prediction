"""Restart the kernel, execute the EDA notebook and save clean outputs."""
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]


def execute(path):
    import nbformat
    from nbclient import NotebookClient
    notebook = nbformat.read(path, as_version=4)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    NotebookClient(notebook, timeout=300, kernel_name="python3",
                   resources={"metadata": {"path": str(ROOT)}}).execute()
    counts = [c.execution_count for c in notebook.cells if c.cell_type == "code"]
    assert counts == list(range(1, len(counts) + 1)), counts
    for cell in notebook.cells:
        cell.get("metadata", {}).pop("execution", None)
        for output in cell.get("outputs", []):
            assert output.output_type != "error"
    nbformat.write(notebook, path)
    print("Executed", path.name, "with counts", counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, default=ROOT / "notebooks" / "jm1_eda.ipynb")
    execute(parser.parse_args().notebook.resolve())
