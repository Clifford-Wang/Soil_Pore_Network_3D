#!/usr/bin/env python3
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError,URLError
import json, hashlib, zipfile, time
FILES=['00_Readme.pdf','29_Pore_PNM.zip','30_Throat_PNM.zip','04_Dry_Segmented.zip','07_Exp1_Drainage1_Segmented.zip','10_Exp1_Imbibition1_Segmented.zip']
out=Path('public_bench_data');out.mkdir(exist_ok=True)
log=[]
for name in FILES:
  entry={'source':'Jangda et al. 2024 Zenodo 10500728','file':name}
  url=f'https://zenodo.org/records/10500728/files/{name}?download=1'
  p=out/name
  try:
    req=Request(url,headers={'User-Agent':'PNM-validation-research/1.0','Accept':'application/octet-stream'})
    with urlopen(req,timeout=150) as f, p.open('wb') as o:
      while chunk:=f.read(1024*1024):o.write(chunk)
    entry['bytes']=p.stat().st_size
    entry['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    if name.endswith('.zip'):
      with zipfile.ZipFile(p) as z:
        items=z.infolist()
        entry['members']=len(items)
        entry['uncompressed_bytes']=sum(i.file_size for i in items)
        entry['filenames_sample']=[{'name':i.filename,'bytes':i.file_size} for i in items[:15]]
        entry['filenames_last']=[{'name':i.filename,'bytes':i.file_size} for i in items[-5:]]
    entry['ok']=True
  except Exception as e:
    entry['ok']=False
    entry['error']=str(e)[:200]
    if p.exists(): p.unlink()
  print('[DATASET PROBE]',json.dumps(entry,ensure_ascii=False),flush=True)
  log.append(entry)
Path('dataset_probe_results.json').write_text(json.dumps(log,indent=2,ensure_ascii=False))
