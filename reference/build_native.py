"""Build the combined native verifier from supplied Lean source, no network."""
import argparse,os,shutil,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent/'lean'
def main():
 p=argparse.ArgumentParser();p.add_argument('--lean-bin',type=Path);a=p.parse_args()
 ext='.exe' if os.name=='nt' else ''
 lean=(a.lean_bin/('lean'+ext)) if a.lean_bin else Path(shutil.which('lean') or '')
 leanc=(a.lean_bin/('leanc'+ext)) if a.lean_bin else Path(shutil.which('leanc') or '')
 if not lean.is_file() or not leanc.is_file():raise SystemExit('Lean 4.19.0 lean and leanc are required. Supply --lean-bin /path/to/bin')
 lean=lean.resolve();leanc=leanc.resolve()
 version=subprocess.check_output([str(lean),'--version'],text=True);print(version,flush=True)
 if 'version 4.19.0' not in version:raise SystemExit('Exact verified toolchain is Lean 4.19.0')
 env={**os.environ,'LEAN_PATH':str(P)}
 def run(args):subprocess.run(args,cwd=P,env=env,check=True)
 modules=('SHA256','Market','Network','Verifier')
 for name in modules:run([str(lean),'-o',name+'.olean','-c',name+'.c',name+'.lean'])
 run([str(leanc),'-O3','-o','worldforge-check'+ext,*[n+'.c' for n in modules]])
 run([str(lean),'ProofAudit.lean'])
if __name__=='__main__':main()
