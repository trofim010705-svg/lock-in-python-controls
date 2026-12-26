from pathlib import Path
import hashlib,json,py_compile,zipfile
def main():
    tool=Path(__file__).resolve().parent;repo=tool.parents[1]
    files=json.loads((tool/"project.json").read_text(encoding="utf-8"))
    root=repo/"_quadrature_source"/"QuadratureFieldProcessor"
    for name,text in files.items():
        path=(root/name).resolve();assert path.is_relative_to(root.resolve())
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(text.encode("utf-8"))
        if path.suffix==".py":py_compile.compile(str(path),doraise=True)
    target=repo/"updates"/"QuadratureFieldProcessor_v1_0.zip";target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):z.write(root/name,"QuadratureFieldProcessor/"+name)
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".sha256").write_text(digest+"  "+target.name+"\n",encoding="ascii")
    print(f"Prepared {len(files)} source files; SHA256={digest}",flush=True)
if __name__=="__main__":main()
