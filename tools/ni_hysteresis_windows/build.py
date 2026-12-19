"""Build and exercise an input-only NI USB-6363 Windows application."""
from pathlib import Path
import hashlib,json,os,shutil,struct,subprocess,sys,tempfile,zipfile
from importlib.metadata import distribution,version

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(cmd,cwd,timeout):subprocess.run(cmd,cwd=cwd,check=True,timeout=timeout)
def main():
    assert sys.platform=='win32' and struct.calcsize('P')==8
    repo=Path(__file__).resolve().parents[2];archive=repo/'updates/NIHysteresis_v1_1.zip'
    source_sha=archive.with_suffix('.sha256').read_text(encoding='ascii').split()[0]
    assert sha(archive)==source_sha
    with tempfile.TemporaryDirectory(prefix='ni_hyst_build_') as tmp:
        work=Path(tmp);source=work/'source'/'NIHysteresis'
        with zipfile.ZipFile(archive) as z:
            assert all((work/'source'/i.filename).resolve().is_relative_to((work/'source').resolve()) for i in z.infolist())
            z.extractall(work/'source')
        run([sys.executable,'-m','unittest','discover','-s','tests','-v'],source,150)
        os.environ['OPTICAL_NI_STARTUP_LOGDIR']=str(work/'worker_logs')
        worker_cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed',
            '--collect-all','nidaqmx','--recursive-copy-metadata','nidaqmx','--hidden-import','ni_native']
        for name in ('PyQt5','PyQt6','PySide2','PySide6','matplotlib','pyqtgraph','pyvisa'):
            worker_cmd+=['--exclude-module',name]
        worker_cmd+=['--name','NIHystWorker','--distpath',str(work/'worker_dist'),'--workpath',str(work/'worker_build'),
                     '--specpath',str(work/'worker_spec'),str(source/'worker_launcher.py')]
        run(worker_cmd,source,600)
        worker=work/'worker_dist/NIHystWorker'
        assert not any('qt' in p.name.lower() for p in worker.rglob('*') if p.suffix.lower() in ('.dll','.pyd'))
        cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--collect-all','nidaqmx',
             '--recursive-copy-metadata','nidaqmx','--hidden-import','matplotlib.backends.backend_pdf',
             '--name','NIHysteresis','--distpath',str(work/'dist'),'--workpath',str(work/'build'),
             '--specpath',str(work/'spec'),str(source/'launcher.py')]
        run(cmd,source,600);bundle=work/'dist/NIHysteresis';shutil.copytree(worker,bundle/'NIWorker')
        exe=bundle/'NIHysteresis.exe';pe=exe.read_bytes();offset=struct.unpack_from('<I',pe,0x3c)[0]
        assert pe[:2]==b'MZ' and pe[offset:offset+4]==b'PE\0\0' and struct.unpack_from('<H',pe,offset+4)[0]==0x8664
        reports=[]
        for label in ('ascii','кириллица'):
            target=bundle
            if label!='ascii':
                target=work/label/'NIHysteresis';shutil.copytree(bundle,target)
            report=work/('selftest_'+label+'.json')
            try:run([str(target/exe.name),'--self-test',str(report)],source,120)
            except Exception:
                if report.exists():print(report.read_text(encoding='utf-8'),flush=True)
                for log in (work/'worker_logs').glob('*.log'):print(log.read_text(encoding='utf-8')[-12000:],flush=True)
                raise
            data=json.loads(report.read_text(encoding='utf-8'))
            for flag in ('ok','frozen','input_only_verified','qt_free_ni_verified','period_boundaries_verified',
                         'gain_formula_centering_verified','native_raw_tables_and_figures_verified',
                         'phase_averaging_full_resolution_raw_verified','trigger_free_noise_psd_and_snr_verified',
                         'defaults_verified','threads_stopped','automatic_grid_verified','binary_capture_separate_export_verified','average_view_hold_verified','larger_interface_verified'):assert data.get(flag),(flag,data)
            assert data['qt_platform']=='windows'
            reports.append(data);print('Frozen '+label+': '+json.dumps(data,ensure_ascii=True),flush=True)
        for name in ('PyQt5','PyQt5-Qt5','PyQt5-sip','numpy','pyqtgraph','nidaqmx','nitypes','matplotlib','Pillow','PyInstaller'):
            d=distribution(name)
            for entry in d.files or ():
                if any(word in Path(entry).name.lower() for word in ('license','copying','copyright')):
                    path=Path(d.locate_file(entry))
                    if path.is_file() and path.stat().st_size<2000000:
                        target=bundle/'Licenses'/name;target.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target/path.name)
        pylicense=Path(sys.base_prefix)/'LICENSE.txt'
        if pylicense.is_file():shutil.copy2(pylicense,bundle/'Licenses'/'Python-LICENSE.txt')
        shutil.copytree(source,bundle/'Source',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        shutil.copy2(archive,bundle/'Source'/archive.name)
        shutil.copy2(source/'README_RU.md',bundle/'README_RU.md')
        info=dict(application='NI Hysteresis',version='1.1',source_sha256=source_sha,exe_sha256=sha(exe),
                  worker_sha256=sha(bundle/'NIWorker/NIHystWorker.exe'),smoke=reports,
                  packages={name:version(name) for name in ('PyQt5','numpy','pyqtgraph','nidaqmx','matplotlib','PyInstaller')})
        (bundle/'build_info.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
        output=repo/'updates/NIHysteresis_v1_1_Windows_x64.zip'
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
            for path in sorted(bundle.rglob('*')):
                if path.is_file():z.write(path,Path('NIHysteresis')/path.relative_to(bundle))
        with zipfile.ZipFile(output) as z:assert z.testzip() is None
        digest=sha(output);output.with_suffix('.sha256').write_text(digest+'  '+output.name+'\n',encoding='ascii')
        print('Built '+str(output)+'; source SHA256='+source_sha+'; binary SHA256='+digest,flush=True)
if __name__=='__main__':main()
