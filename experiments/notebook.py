"""Run the notebook from top to bottom and save it with its output.

    python experiments/notebook.py [where to save it]

Needs the notebook tools: pip install -e ".[notebook]"
"""

import sys

import nbformat
from nbclient import NotebookClient

PATH = "notebooks/story.ipynb"

story = nbformat.read(PATH, as_version=4)
NotebookClient(
    story, timeout=600, kernel_name="python3", resources={"metadata": {"path": "notebooks"}}
).execute()
for cell in story.cells:
    cell.metadata.pop("execution", None)  # times of day, which would change on every run
nbformat.write(story, sys.argv[1] if len(sys.argv) > 1 else PATH)
print("The notebook ran from top to bottom.")
