"""Python 3.10+. Keep manifest and destination private. Official PhysioNet access only."""
import argparse,csv,re,time,sys,http.client
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

BASE='https://physionet.org/files/mimic-iv-ecg/1.0/'
class Stop(Exception): pass

def header(p,name):
    lines=[s.split() for s in p.read_text('latin1').splitlines() if s.strip() and not s.startswith('#')]
    if len(lines)<13 or lines[0][:2]!=[name,'12'] or len(lines[0])<4:
        raise ValueError('Invalid WFDB header')
    if any(len(s)<2 or s[0]!=name+'.dat' or s[1]!='16' for s in lines[1:13]):
        raise Stop('Unexpected waveform format. Check header manually.')
    n=int(lines[0][3])
    if not 0<n<=100000: raise ValueError('Invalid sample count')
    return n*24

def fetch(root,rel,size=None):
    final=root/rel
    if not final.resolve().is_relative_to(root): raise Stop('Invalid destination')
    final.parent.mkdir(exist_ok=True,parents=True)
    part=final.with_suffix(final.suffix+'.part')
    if part.is_symlink(): raise Stop('Unexpected symlink')
    def verify(p):
        if not size: return header(p,final.stem)
        if p.stat().st_size!=size: raise ValueError('Wrong byte count')
        with p.open('rb') as f:
            if f.read(128).strip().lower().startswith((b'<html',b'<!doctype')): raise ValueError('HTML')
        return size
    if final.exists():
        try: return verify(final)
        except ValueError: raise Stop('Invalid existing file. Preserved for inspection.')
    for attempt in range(4):
        start=part.stat().st_size if size and part.exists() else 0
        if size and start>=size: start=0
        try:
            headers={'Accept-Encoding':'identity'}
            if start: headers['Range']=f'bytes={start}-'
            with urlopen(Request(BASE+rel,headers=headers),timeout=35) as r:
                if 'html' in r.headers.get_content_type(): raise Stop('HTML instead of ECG. Check PhysioNet access.')
                if r.status==206:
                    if not size or r.headers.get('Content-Range')!=f'bytes {start}-{size-1}/{size}':
                        raise Stop('Inconsistent Content-Range')
                elif r.status==200: start=0
                else: raise Stop(f'HTTP {r.status}')
                with part.open('ab' if start else 'wb') as f:
                    while chunk:=r.read(16384):
                        if f.tell()+len(chunk)>(size or 65536): raise Stop('Oversized response')
                        f.write(chunk)
            n=verify(part)
            part.replace(final)
            return n
        except HTTPError as e:
            if e.code in (401,403): raise Stop(f'HTTP {e.code}: access denied. Check authorized access at PhysioNet.')
            if e.code==416 and part.exists(): part.write_bytes(b'')
            elif e.code not in (408,429,500,502,503,504): raise Stop(f'HTTP {e.code}')
        except (OSError,http.client.HTTPException,ValueError) as e:
            print('Retryable error:',type(e).__name__,flush=True)
        if attempt<3: time.sleep(2**(attempt+1))
    raise Stop('Retry limit reached. Run again to resume.')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--csv',type=Path,default=Path(__file__).with_name('ECG_request_private.csv'))
    ap.add_argument('--out',type=Path,default=Path('D:/research/database/mimic-iv-ecg'))
    ap.add_argument('--test',action='store_true',help='Only check the first pair')
    a=ap.parse_args()
    with a.csv.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    paths=[row['path'] for row in rows]
    if len(set(paths))!=1119 or len(rows)!=1119 or len(set(r['study_id'] for r in rows))!=1119:
        raise Stop('Expected 1119 unique studies')
    for row,p in zip(rows,paths):
        if not re.fullmatch(r'files/p[0-9]{4}/p[0-9]{8}/s([0-9]{8})/\1',p) or p.split('/')[-1]!=row['study_id']:
            raise Stop('Invalid manifest path')
    print('Validated 1119 unique studies.',flush=True)
    root=a.out.resolve()
    for i,p in enumerate(paths[:1] if a.test else paths,1):
        print(f'{i}/1119 header',flush=True)
        size=fetch(root,p+'.hea')
        print(f'{i}/1119 waveform',flush=True)
        fetch(root,p+'.dat',size)
    print('Verified pairs:',i)
if __name__=='__main__':
    try: main()
    except Stop as e: sys.exit(str(e))
    except KeyboardInterrupt: sys.exit('Interrupted. Re-run to resume.')
