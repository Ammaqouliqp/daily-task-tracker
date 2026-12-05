"""Capture the actual desktop UI using only synthetic data."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PyQt5.QtWidgets import QApplication
from main import TaskTracker
from task_store import TaskStore
from examples.create_demo import create_demo


def main():
    app=QApplication([])
    with tempfile.TemporaryDirectory() as directory:
        path=create_demo(Path(directory)/"demo.db")
        window=TaskTracker(TaskStore(path))
        window.resize(1280,850)
        window.show()
        app.processEvents()
        output=Path("screenshots")
        output.mkdir(exist_ok=True)
        if not window.grab().save(str(output/"task-tracker.png")):
            raise RuntimeError("Unable to capture preview")
        window.close()


if __name__=="__main__":
    main()
