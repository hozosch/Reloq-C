from pathlib import Path
import sys
sys.path.insert(0,'nvda')
from test_eci_headsize_noise33 import engine,render,volume,upper_band,delta
from _reloq_eci_direct import SAMPLE_RATE,SAMPLE_RATES,GENDER,HEAD_SIZE
es={name:engine((Path(name)/'unpacked/synthDrivers/reloqC/eci.dll').resolve()) for name in ['baseline','previous','oldnoise','last']}
for e in es.values():e.set_parameter(SAMPLE_RATE,0);e.set_parameter(GENDER,0)
a={}
for h in (30,31):
 for e in es.values():e.set_parameter(HEAD_SIZE,h)
 for name,e in es.items():a[name,h]=render(e,'`vf0 `[.1a]')
for name in ('previous','last'):
 print('8k',name,'rms',delta(volume(a[name,30],400,1440),volume(a[name,31],400,1440)),'upper',delta(upper_band(a[name,30],400,1440),upper_band(a[name,31],400,1440)),flush=True)
for rate in (1,3,6):
 hz=SAMPLE_RATES[rate]
 for gender,edge in ((0,30),(1,40)):
  for e in es.values():e.set_parameter(SAMPLE_RATE,rate);e.set_parameter(GENDER,gender)
  for phone in ('s','t'):
   vals={}
   for h in (edge,edge+1):
    for e in es.values():e.set_parameter(HEAD_SIZE,h)
    for name,e in es.items():vals[name,h]=render(e,'`vf0 `[.1'+phone+'A]')
   n=int(hz*(.075 if phone=='s' else .018))
   result={name:round(delta(volume(vals[name,edge],0,n),volume(vals[name,edge+1],0,n)),3) for name in es}
   print(hz,gender,phone,result,flush=True)
for e in es.values():e.close()
