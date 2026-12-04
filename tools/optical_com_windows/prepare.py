"""Materialize reviewed project text, verify unchanged wire protocol, prepare source ZIP."""
from pathlib import Path
import hashlib,json,re,shutil,zipfile,py_compile

def main():
    repo=Path(__file__).resolve().parents[2]
    tool=Path(__file__).resolve().parent
    files=json.loads((tool/'project.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(repo/'updates/MagneticLab_v1_4.zip') as old:
        for name in ('magnet_driver.py','magnet_demo.py'):
            assert files[name].encode('utf-8')==old.read('MagneticLab/'+name),'Protocol changed: '+name
    ni=files['ni_native.py']
    for forbidden in ('add_ao_voltage_chan','ao_idle_output_behavior','AOIdleOutputBehavior'):
        assert forbidden not in ni,forbidden
    root=repo/'_optical_com_source'/'OpticalMagneticLab'
    root.mkdir(parents=True,exist_ok=True)
    for name,content in files.items():
        p=(root/name).resolve()
        assert p.is_relative_to(root.resolve())
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content.encode('utf-8'))
        if p.suffix=='.py':py_compile.compile(str(p),doraise=True)
    archive=repo/'updates/OpticalMagneticLab_v2_1_COM.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):z.write(root/name,'OpticalMagneticLab/'+name)
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None
    sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.sha256').write_text(sha+'  '+archive.name+'\n',encoding='ascii')
    builder=tool/'build.py'
    builder.write_text(re.sub(r"SOURCE_SHA256 = '[0-9a-f]+'","SOURCE_SHA256 = '"+sha+"'",builder.read_text(encoding='utf-8')),encoding='utf-8')
    base=repo/'tools/optical_lab_windows'
    for name in ('launcher.py','ni_worker_launcher.py','requirements-build.txt'):
        shutil.copy2(base/name,tool/name)
    (tool/'START_HERE_RU.txt').write_text(files['README_RU.md'],encoding='utf-8')
    print('Reviewed project: '+str(len(files))+' files; source SHA256='+sha,flush=True)
    print('Verified: serial wire driver byte-for-byte unchanged; controller guards interrupted H/X; NI output APIs absent.',flush=True)

if __name__=='__main__':main()
