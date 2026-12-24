# SPDX-License-Identifier: MPL-2.0
"""Safe, explicit local installation of Pages Native for Codex on a Mac."""
from pathlib import Path
from argparse import ArgumentParser
from tempfile import TemporaryDirectory
import hashlib, importlib.util, json, os, platform, shutil, subprocess, sys

ROOT=Path(__file__).resolve().parent
SKILL=ROOT/'skill/pages-native'
EXPECTED=('SKILL.md','agents/openai.yaml')

def require(ok, message):
    if not ok:
        raise SystemExit(message)

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true',help='validate setup; do not install the skill')
    a=p.parse_args()
    require(platform.system()=='Darwin','A Mac with Apple Pages is required.')
    require(sys.version_info >= (3,14),'Use Python 3.14 (the tested runtime).')
    require(importlib.util.find_spec('PIL') is not None,'Pillow is missing. Install it in your selected Python environment first.')
    require(Path('/usr/bin/xcrun').exists(),'Swift command-line tools are required.')
    require(all((SKILL/n).is_file() and not (SKILL/n).is_symlink() for n in EXPECTED),'Missing skill files.')
    if not a.check:
        require(ROOT==Path.home().joinpath('Pages Format Lab').resolve(),'For the skill, clone at ~/Pages Format Lab; preserve any existing directory.')
    dest=Path.home()/'.codex/skills/pages-native'
    if dest.exists() or dest.is_symlink():
        require(not dest.is_symlink() and dest.is_dir() and all((dest/n).is_file() and
          not (dest/n).is_symlink() and (dest/n).read_bytes()==(SKILL/n).read_bytes() for n in EXPECTED),
          'A different skill is already installed; preserve it and ask your agent to review.')
    subprocess.run([sys.executable,'-m','research.seeds'],cwd=ROOT,check=True)
    r=subprocess.check_output([sys.executable,'-m','pages_lab','doctor'],cwd=ROOT,text=True)
    report=json.loads(r)
    require(report.get('pages')=='16.0' and report.get('build')=='7052.0.68','Pages build is unverified; inspect compatibility before installing.')
    require(report.get('pillow') and report.get('xcrun'),'Missing runtime dependencies.')
    print('Verified '+str(len(report['pins']))+' native control pins; equation prototypes are intentionally not shipped.')
    if a.check:
        print('Check passed; no skill installation made.');return
    if dest.exists():
        print('Existing identical skill preserved.');return
    parent=dest.parent
    parent.mkdir(parents=True,exist_ok=True)
    require(not parent.is_symlink(),'Skills directory is a symbolic link; inspect first.')
    with TemporaryDirectory(prefix='.pages-native-install-',dir=parent) as temp:
        proposed=Path(temp)/'pages-native'
        shutil.copytree(SKILL,proposed)
        try:
            proposed.rename(dest)
        except FileExistsError:raise SystemExit('Skill appeared during setup; no overwrite attempted.')
    require(all((dest/n).read_bytes()==(SKILL/n).read_bytes() for n in EXPECTED),'Installed skill validation failed.')
    print('Installed skill: '+str(dest)+'; start a fresh Codex session.')
if __name__=='__main__':main()
