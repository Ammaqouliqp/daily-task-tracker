import tempfile
import unittest
from pathlib import Path
from examples.create_demo import create_demo
from task_store import TaskStore, summarize


class DemoTests(unittest.TestCase):
    def test_generate_and_preserve_existing(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"demo.db"
            create_demo(path)
            store=TaskStore(path)
            try:
                self.assertEqual(len(store.groups()),3)
                self.assertEqual(summarize(store.tasks())["count"],8)
            finally:
                store.close()
            before=path.read_bytes()
            with self.assertRaises(FileExistsError):
                create_demo(path)
            self.assertEqual(path.read_bytes(),before)
