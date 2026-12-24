# SPDX-License-Identifier: MPL-2.0
"""Collect immutable checkpoints of one local synthetic test file while editing it in Pages."""
from pathlib import Path
import time,sys,hashlib,io,zipfile
from pages_lab.archive import write_new
def main(name='Sprout',seconds=600):
    assert name.isalnum() and 1<=seconds<=3600
    f=Path('scratch')/(name+'.pages')
    dest=Path('scratch')/(name+'-captures')
    dest.mkdir(exist_ok=True,mode=0o700)
    end=time.monotonic()+seconds
    sig=None
    old=None
    n=max((int(x.stem) for x in dest.glob('*.pages')),default=0)
    while time.monotonic()<end and not (dest/'finish').exists():
        try:
            if f.is_symlink() or not f.is_file(): break
            stat=f.stat()
            if stat.st_size>16*1024**2:break
            stamp=stat.st_ino,stat.st_mtime_ns,stat.st_size
            if stamp!=sig and time.time()-stat.st_mtime>0.4:
                data=f.read_bytes()
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    if z.testzip() is not None:raise ValueError()
                    digest=hashlib.sha256(z.read('Index/Document.iwa')+z.read('Index/DocumentStylesheet.iwa')+
                        b''.join(z.read(x) for x in z.namelist() if x=='Index/ObjectContainer.iwa' or 'Tables/' in x or 'CalculationEngine-' in x)).hexdigest()
                if digest!=old:
                    n+=1
                    out=dest/('%03d.pages'%n)
                    write_new(out,data)
                    print(out,len(data),flush=True)
                    old=digest
                sig=stamp
        except (FileNotFoundError,zipfile.BadZipFile,ValueError,KeyError):pass
        time.sleep(.25)
if __name__=='__main__':main(sys.argv[1],int(sys.argv[2]))
