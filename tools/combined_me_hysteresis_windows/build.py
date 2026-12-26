"""Build and exercise an input-only NI USB-6363 Windows application."""
from pathlib import Path
import hashlib,json,os,shutil,struct,subprocess,sys,tempfile,zipfile
from importlib.metadata import distribution,version

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(cmd,cwd,timeout):subprocess.run(cmd,cwd=cwd,check=True,timeout=timeout)
def main():
    assert sys.platform=='win32' and struct.calcsize('P')==8
    repo=Path(__file__).resolve().parents[2];archive=repo/'updates/MEHysteresisLab_v1_3.zip'
    source_sha=archive.with_suffix('.sha256').read_text(encoding='ascii').split()[0]
    assert sha(archive)==source_sha
    with tempfile.TemporaryDirectory(prefix='ni_hyst_build_') as tmp:
        work=Path(tmp);source=work/'source'/'MEHysteresisLab'
        with zipfile.ZipFile(archive) as z:
            assert all((work/'source'/i.filename).resolve().is_relative_to((work/'source').resolve()) for i in z.infolist())
            z.extractall(work/'source')
        test_entry='import faulthandler,unittest; faulthandler.dump_traceback_later(60,repeat=True); unittest.main(module=None)'
        run([sys.executable,'-c',test_entry,'discover','-s','tests','-v'],source,150)
        os.environ['OPTICAL_NI_STARTUP_LOGDIR']=str(work/'worker_logs')
        worker_cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed',
            '--collect-all','nidaqmx','--recursive-copy-metadata','nidaqmx','--hidden-import','ni_native','--hidden-import','hyst_ni_native','--hidden-import','models','--hidden-import','sample']
        for name in ('PyQt5','PyQt6','PySide2','PySide6','matplotlib','pyqtgraph','pyvisa'):
            worker_cmd+=['--exclude-module',name]
        worker_cmd+=['--name','LabNIWorker','--distpath',str(work/'worker_dist'),'--workpath',str(work/'worker_build'),
                     '--specpath',str(work/'worker_spec'),str(source/'worker_launcher.py')]
        run(worker_cmd,source,600)
        worker=work/'worker_dist/LabNIWorker'
        assert not any('qt' in p.name.lower() for p in worker.rglob('*') if p.suffix.lower() in ('.dll','.pyd'))
        cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--collect-all','nidaqmx',
             '--recursive-copy-metadata','nidaqmx','--collect-all','pyvisa','--hidden-import','lockin_7230_usb','--hidden-import','selftest','--hidden-import','selftest_optical','--hidden-import','selftest_hyst','--hidden-import','matplotlib.backends.backend_pdf',
             '--name','MEHysteresisLab','--distpath',str(work/'dist'),'--workpath',str(work/'build'),
             '--specpath',str(work/'spec'),str(source/'launcher.py')]
        run(cmd,source,600);bundle=work/'dist/MEHysteresisLab';shutil.copytree(worker,bundle/'NIWorker')
        exe=bundle/'MEHysteresisLab.exe';pe=exe.read_bytes();offset=struct.unpack_from('<I',pe,0x3c)[0]
        assert pe[:2]==b'MZ' and pe[offset:offset+4]==b'PE\0\0' and struct.unpack_from('<H',pe,offset+4)[0]==0x8664
        legacy=[]
        for flag,name in (('--self-test-optical','optical'),('--self-test-hyst','hysteresis')):
            report=work/('legacy_'+name+'.json')
            try:run([str(exe),flag,str(report)],source,150)
            except Exception:
                if report.exists():print(report.read_text(encoding='utf-8'),flush=True)
                raise
            data=json.loads(report.read_text(encoding='utf-8'))
            assert data['ok'] and data['frozen'] and data['qt_platform']=='windows',data
            legacy.append({k:v for k,v in data.items() if k!='journal'})
            print('Legacy frozen '+name+': '+json.dumps(legacy[-1],ensure_ascii=True),flush=True)
        reports=[]
        for label in ('ascii','кириллица'):
            target=bundle
            if label!='ascii':
                target=work/label/'MEHysteresisLab';shutil.copytree(bundle,target)
            report=work/('selftest_'+label+'.json')
            try:run([str(target/exe.name),'--self-test',str(report)],source,120)
            except Exception:
                if report.exists():print(report.read_text(encoding='utf-8'),flush=True)
                for log in (work/'worker_logs').glob('*.log'):print(log.read_text(encoding='utf-8')[-12000:],flush=True)
                raise
            data=json.loads(report.read_text(encoding='utf-8'))
            for flag in ('ok','frozen','interlock_during_ME_verified','interlock_during_hysteresis_verified',
                         'ME_raw_processed_saved_verified','ME_frozen_sample_metadata_verified',
                         'hysteresis_raw_processed_saved_verified','hysteresis_frozen_sample_metadata_verified',
                         'automatic_grid_and_binary_recording_verified','mode_switch_preserves_current_verified',
                         'separate_NI_modes_verified','sample_x_conversion_verified','mode_profiles_verified',
                         'threads_stopped','close_preserved_current','real_connection_buttons_verified','small_current_scan_verified','small_current_MC_recorded_verified','explicit_current_array_verified','short_small_current_settle_verified','updated_theme_verified'):assert data.get(flag),(flag,data)
            assert data['qt_platform']=='windows'
            reports.append(data);print('Frozen '+label+': '+json.dumps(data,ensure_ascii=True),flush=True)
        for name in ('PyQt5','PyQt5-Qt5','PyQt5-sip','numpy','pyqtgraph','nidaqmx','nitypes','PyVISA','pyserial','matplotlib','Pillow','PyInstaller'):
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
        info=dict(application='ME & Hysteresis Lab',version='1.3',source_sha256=source_sha,exe_sha256=sha(exe),
                  worker_sha256=sha(bundle/'NIWorker/LabNIWorker.exe'),smoke=reports,legacy_smoke=legacy,
                  packages={name:version(name) for name in ('PyQt5','numpy','pyqtgraph','nidaqmx','matplotlib','PyInstaller')})
        (bundle/'build_info.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
        output=repo/'updates/MEHysteresisLab_v1_3_Windows_x64.zip'
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
            for path in sorted(bundle.rglob('*')):
                if path.is_file():z.write(path,Path('MEHysteresisLab')/path.relative_to(bundle))
        with zipfile.ZipFile(output) as z:assert z.testzip() is None
        digest=sha(output);output.with_suffix('.sha256').write_text(digest+'  '+output.name+'\n',encoding='ascii')
        print('Built '+str(output)+'; source SHA256='+source_sha+'; binary SHA256='+digest,flush=True)
if __name__=='__main__':main()
