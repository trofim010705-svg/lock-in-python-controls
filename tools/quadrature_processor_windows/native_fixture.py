"""Generate the frozen-GUI input through the actual measurement app's writer."""
from pathlib import Path
import json,sys,tempfile
import numpy as np
def main():
    repo=Path(sys.argv[1]);source=Path(sys.argv[2]);parent=Path(sys.argv[3])
    sys.path.insert(0,str(source))
    from fixtures import make_run
    root=make_run(parent,name="native_fixture",count=13)
    original=json.loads((repo/"tools/combined_me_hysteresis_windows/project.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="native_writer_") as tmp:
        native=Path(tmp)
        for name in ("storage.py","models.py","sample.py"):(native/name).write_text(original[name],encoding="utf-8")
        sys.path.insert(0,str(native))
        from storage import save_point,save_summary
        from models import statistics
        info=json.loads((root/"experiment.txt").read_text(encoding="utf-8"));points=[]
        for path in sorted(root.glob("point_*")):
            p=json.loads((path/"parameters.txt").read_text(encoding="utf-8"))
            rows=np.loadtxt(path/"signal.dat",delimiter="\t",skiprows=1,usecols=range(12),ndmin=2).tolist()
            p["daq"].update(ip_mean_V=5.,im_mean_V=5.,samples=1000)
            p.update(statistics=statistics(rows,p["daq"]),folder=str(path),
                     branch="forward" if p["index"]<=13 else "reverse")
            save_point(path,rows,p);points.append(p)
        save_summary(root,points,info)
    print("Native measurement format fixture: "+str(root),flush=True)
if __name__=="__main__":main()
