from pathlib import Path
import os
ROOT=Path(__file__).resolve().parents[1]
def command(mode,path=None):
 if mode not in ('market','network'):raise ValueError('invalid verifier mode')
 p=Path(path) if path else ROOT/'lean'/('worldforge-check.exe' if os.name=='nt' else 'worldforge-check')
 if not p.is_file():raise FileNotFoundError('Native verifier missing. Run python build_native.py or install matching binary.')
 return [str(p.resolve()),mode]
