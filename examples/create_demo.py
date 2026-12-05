"""Generate a fictional task journal in a new SQLite file."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from task_store import Task, TaskStore


def create_demo(path):
    path=Path(path)
    with path.open("xb"):
        pass
    try:
        store=TaskStore(path)
        try:
            groups={name:store.add_group(name) for name in ("Learning","Projects","Wellness")}
            base=datetime.now().replace(hour=9,minute=0,second=0,microsecond=0)
            rows=[
                ("Learning","Read technical documentation",45,8,8,"Clear notes",0),
                ("Projects","Build a sample interface",90,9,8,"Completed prototype",0),
                ("Wellness","Plan weekly routine",25,7,8,"Practical plan",30),
                ("Learning","Review programming exercises",50,8,9,"Solved examples",0),
                ("Projects","Write regression tests",70,9,9,"All sample cases covered",0),
                ("Wellness","Review daily goals",20,7,7,"Useful reflection",25),
                ("Learning","Practice vocabulary",35,8,8,"Reviewed sample words",0),
                ("Projects","Refactor sample module",60,8,9,"Simplified implementation",0),
            ]
            for index,(group,title,duration,focus,grade,reason,workout) in enumerate(rows,1):
                stamp=base-timedelta(days=(len(rows)-index)//2)+timedelta(hours=index%2*3)
                store.save_task(Task(groups[group],index,title,stamp.isoformat(),duration,focus,grade,reason,workout))
        finally:
            store.close()
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",nargs="?",default="demo.db")
    args=parser.parse_args()
    try:
        print("Created:",create_demo(args.output))
    except (OSError,ValueError) as error:
        parser.exit(1,f"Error: {error}\n")
