from pathlib import Path
import hashlib,json,py_compile,zipfile
def main():
    tool=Path(__file__).resolve().parent;repo=tool.parents[1]
    files=json.loads((tool/'project.json').read_text(encoding='utf-8'));root=repo/'_combined_source'/'MEHysteresisLab'
    for forbidden in ('add_ao_voltage_chan','add_do_chan','reset_device','ao_idle_output_behavior'):
        assert all(forbidden not in files[name] for name in ('ni_native.py','hyst_ni_native.py')),forbidden
    for name,text in files.items():
        path=(root/name).resolve();assert path.is_relative_to(root.resolve())
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(text.encode('utf-8'))
        if path.suffix=='.py':py_compile.compile(str(path),doraise=True)
    target=repo/'updates'/'MEHysteresisLab_v1_0.zip';target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):z.write(root/name,'MEHysteresisLab/'+name)
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    sha=hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix('.sha256').write_text(sha+'  '+target.name+'\n',encoding='ascii')
    print('Prepared '+str(len(files))+' files; source SHA256='+sha,flush=True)
if __name__=='__main__':main()
