from pathlib import Path
import hashlib,json,os,shutil,struct,subprocess,sys,tempfile,zipfile
from importlib.metadata import distribution,version

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(cmd,cwd,timeout):subprocess.run(cmd,cwd=cwd,check=True,timeout=timeout)
def main():
    assert sys.platform=="win32" and struct.calcsize("P")==8
    repo=Path(__file__).resolve().parents[2];archive=repo/"updates/QuadratureFieldProcessor_v1_1.zip"
    source_sha=archive.with_suffix(".sha256").read_text().split()[0];assert sha(archive)==source_sha
    with tempfile.TemporaryDirectory(prefix="quadrature_build_") as tmp:
        work=Path(tmp);source=work/"source"/"QuadratureFieldProcessor"
        with zipfile.ZipFile(archive) as z:
            assert all((work/"source"/i.filename).resolve().is_relative_to((work/"source").resolve()) for i in z.infolist())
            z.extractall(work/"source")
        test_entry="import faulthandler,unittest; faulthandler.dump_traceback_later(90,repeat=True); unittest.main(module=None)"
        run([sys.executable,"-c",test_entry,"discover","-s","tests","-v"],source,180)
        fixture_parent=work/"нативный_формат"
        run([sys.executable,str(repo/"tools/quadrature_processor_windows/native_fixture.py"),str(repo),str(source),str(fixture_parent)],source,60)
        cmd=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--windowed",
             "--hidden-import","selftest","--hidden-import","fixtures",
             "--hidden-import","matplotlib.backends.backend_pdf","--hidden-import","matplotlib.backends.backend_svg",
             "--name","QuadratureFieldProcessor","--distpath",str(work/"dist"),"--workpath",str(work/"build"),
             "--specpath",str(work/"spec"),str(source/"app.py")]
        run(cmd,source,600);bundle=work/"dist/QuadratureFieldProcessor";exe=bundle/"QuadratureFieldProcessor.exe"
        pe=exe.read_bytes();off=struct.unpack_from("<I",pe,0x3c)[0]
        assert pe[:2]==b"MZ" and pe[off:off+4]==b"PE\0\0" and struct.unpack_from("<H",pe,off+4)[0]==0x8664
        reports=[]
        for label in ("ascii","кириллица"):
            target=bundle
            if label!="ascii":target=work/label/"QuadratureFieldProcessor";shutil.copytree(bundle,target)
            report=work/("selftest_"+label+".json")
            try:run([str(target/exe.name),"--self-test",str(report),"--fixture",str(fixture_parent/"native_fixture")],source,120)
            except Exception:
                if report.exists():print(report.read_text(encoding="utf-8"),flush=True)
                raise
            data=json.loads(report.read_text(encoding="utf-8"))
            for key in ("ok","frozen","metadata_and_equal_point_center_verified","two_direction_live_controls_verified",
                        "first_harmonic_only_verified","two_plots_only_verified","optional_CSV_verified","fixed_orthogonal_PCA_verified","full_GUI_render_verified",
                        "PNG_PDF_SVG_exports_verified","CSV_JSON_reproducibility_verified","originals_unchanged_verified",
                        "unicode_paths_verified","reset_verified"):assert data.get(key),(key,data)
            assert data["qt_platform"]=="windows"
            reports.append(data);print("Frozen "+label+": "+json.dumps(data,ensure_ascii=True),flush=True)
        for name in ("PyQt5","PyQt5-Qt5","PyQt5-sip","numpy","matplotlib","Pillow","PyInstaller"):
            d=distribution(name)
            for entry in d.files or ():
                if any(word in Path(entry).name.lower() for word in ("license","copying","copyright")):
                    path=Path(d.locate_file(entry))
                    if path.is_file() and path.stat().st_size<2000000:
                        target=bundle/"Licenses"/name;target.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target/path.name)
        pylicense=Path(sys.base_prefix)/"LICENSE.txt"
        if pylicense.is_file():shutil.copy2(pylicense,bundle/"Licenses"/"Python-LICENSE.txt")
        shutil.copytree(source,bundle/"Source",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        shutil.copy2(archive,bundle/"Source"/archive.name);shutil.copy2(source/"README_RU.md",bundle/"README_RU.md")
        info=dict(application="Quadrature Field Processor",version="1.1",source_sha256=source_sha,
                  exe_sha256=sha(exe),smoke=reports,packages={name:version(name) for name in ("PyQt5","numpy","matplotlib","PyInstaller")})
        (bundle/"build_info.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
        output=repo/"updates/QuadratureFieldProcessor_v1_1_Windows_x64.zip"
        with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():z.write(path,Path("QuadratureFieldProcessor")/path.relative_to(bundle))
        with zipfile.ZipFile(output) as z:assert z.testzip() is None
        digest=sha(output);output.with_suffix(".sha256").write_text(digest+"  "+output.name+"\n",encoding="ascii")
        print("Built "+str(output)+"; source SHA256="+source_sha+"; binary SHA256="+digest,flush=True)
if __name__=="__main__":main()
