"""Minimal Gym-style remote adapter, without Gym dependency or private evaluator access.
The evaluator starts a new isolated mission for each episode; reset attaches to a fresh one.
"""
import json,urllib.request,urllib.error,uuid
def public_utility(o):
 if 'markets' in o:return sum(public_utility(m['observation']) for m in o['markets'])
 return o['cash']-1000+4*o['fulfilled']-9*o['missed']-35*o['losses']+2*(o['trust']-10)
class AgentEnv:
 def __init__(self,url,shaped=False):
  self.url=url.rstrip('/');self.shaped=shaped;self.observation=None
 def _get(self,path):return json.load(urllib.request.urlopen(self.url+path,timeout=10))
 def reset(self):
  o=self._get('/observe')
  if o['revision']!=0:raise RuntimeError('reset requires a fresh evaluator mission')
  self.observation=o;return o
 def step(self,action):
  if self.observation is None or self.observation['done']:raise RuntimeError('reset fresh mission first')
  old=self.observation;body={'request':uuid.uuid4().hex,'expected_revision':old['revision'],'kind':action['kind'],'args':action['args']}
  req=urllib.request.Request(self.url+'/act',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
  try:reply=json.load(urllib.request.urlopen(req,timeout=10))
  except urllib.error.HTTPError as e:
   if e.code not in (400,409,422):raise
   self.observation=self._get('/observe')
   # Invalid action did not advance the trajectory. Learner-side penalty is optional;
   # offline evaluator never accepts an invalid committed action.
   return self.observation,0,self.observation['done'],False,{'accepted':False,'http_status':e.code}
  self.observation=self._get('/observe');o=self.observation
  reward=public_utility(o)-public_utility(old) if self.shaped else (public_utility(o) if o['done'] else 0)
  return o,reward,o['done'],False,{'accepted':True,'result':reply['result'],'revision':reply['revision']}
