from pathlib import Path
from array import array
from nvda._reloq_eci_direct import DirectEciEngine,GENDER,HEAD_SIZE,NATIVE_SPEED,NATIVE_INFLECTION,NATIVE_VOLUME,PROCESS_TAGS,SAMPLE_RATE
names=['baseline','last','candidate']
engines=[]
for name in names:
 e=DirectEciEngine((Path(name)/'unpacked/synthDrivers/reloqC/eci.dll').resolve(),dialect=0x40000,encoding='utf8',native_voice=True)
 for k,v in ((NATIVE_SPEED,55),(NATIVE_VOLUME,30),(NATIVE_INFLECTION,0),(PROCESS_TAGS,1),(SAMPLE_RATE,0),(GENDER,0)):e.set_parameter(k,v)
 engines.append(e)
def render(e,text):
 chunks=[];assert e.speak([text],chunks.append,lambda _:None)
 return array('h',b''.join(chunks))
for head in (25,26,27,28,29,30,31):
 for e in engines:e.set_parameter(HEAD_SIZE,head)
 for phone in ('s','t'):
  data=[render(e,'`vf0 `[.1'+phone+'A]') for e in engines]
  for index in (1,2):
   a,b=data[0],data[index]; bad=[i for i in range(min(200,len(a),len(b))) if a[i]!=b[i]]
   first=bad[0] if bad else None
   largest=max([abs(a[i]-b[i]) for i in bad],default=0)
   nonzero=sum(1 for x in a[:144] if x)
   print('head',head,'phone',phone,'against',names[index], 'first differing sample',first,'changes',len(bad),'max diff',largest,'baseline nonzero first 18ms',nonzero,flush=True)
for e in engines:e.close()
