"""Loopback HTTP service with CAS, bounded payloads, atomic evaluator receipt.
Run in evaluator process isolated from untrusted agents; do not mount trusted paths.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,re,threading,os,tempfile,copy
from pathlib import Path
from .world import World,Reject,encode,digest
from .verify import verify
from .federation import Federation
def strict_load(s):
 def pairs(items):
  d={}
  for k,v in items:
   if k in d:raise ValueError('duplicate JSON key')
   d[k]=v
  return d
 return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
class Server(ThreadingHTTPServer):
 daemon_threads=True
 def __init__(self,address,spec,receipt):
  if address[0]!='127.0.0.1':raise ValueError('loopback required')
  self.federated="markets" in spec and "upstream" in spec;self.world=Federation(spec) if self.federated else World(spec);self.receipt=Path(receipt);self.guard=threading.RLock();self.reqs={}
  if self.receipt.exists():
   journal=strict_load(self.receipt.read_text())
   old=journal['submission']
   if not self.federated and not verify(spec,old,complete=False)['valid']:raise ValueError('corrupt receipt')
   for e in old['events']:self.world.act(e['kind'],e['args'])
   if self.world.export()!=old:raise ValueError('replay mismatch')
   self.reqs=journal['requests']
   if len(self.reqs)!=len(old['events']):raise ValueError('request journal mismatch')
   for request,stored in self.reqs.items():
    b=stored['body'];i=stored['reply']['revision'];e=old['events'][i-1]
    if b['request']!=request or b['expected_revision']!=i-1 or b['kind']!=e['kind'] or b['args']!=e['args'] or stored['reply']['result']!=e['result']:raise ValueError('request journal binding')
  super().__init__(address,Handler)
 def persist(self):
  self.receipt.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
  fd,tmp=tempfile.mkstemp(dir=self.receipt.parent,prefix='.receipt-')
  try:
   os.fchmod(fd,0o600)
   with os.fdopen(fd,'w') as f:f.write(encode({'submission':self.world.export(),'requests':self.reqs}));f.flush();os.fsync(f.fileno())
   os.replace(tmp,self.receipt)
  finally:
   if os.path.exists(tmp):os.unlink(tmp)
class Handler(BaseHTTPRequestHandler):
 def reply(self,status,value):
  raw=encode(value).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
 def log_message(self,*args):pass
 def do_GET(self):
  if self.path=='/observe':
   with self.server.guard:self.reply(200,{**self.server.world.view(),'revision':len(self.server.world.events)})
  elif self.path=='/actions':self.reply(200,{'local':{'market':'public market index','kind':['probe','deploy'],'args':'typed local args'},'advance':{}} if self.server.federated else {'probe':{'axis':['settlement','inspection']},'deploy':{'program':'See protocol.md; typed bounded condition rules'},'tick':{}})
  else:self.reply(404,{'error':'unknown route'})
 def do_POST(self):
  if self.path!='/act':self.reply(404,{'error':'unknown route'});return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=65536:raise ValueError('size')
   body=strict_load(self.rfile.read(n))
   if type(body) is not dict or set(body)!={'request','expected_revision','kind','args'} or type(body['expected_revision']) is not int or type(body['kind']) is not str or type(body['request']) is not str or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',body['request']):raise ValueError('request schema')
  except (ValueError,TypeError,UnicodeError,RecursionError):self.reply(400,{'error':'invalid JSON or request'});return
  with self.server.guard:
   w=self.server.world;req=body['request'];old=self.server.reqs.get(req)
   if old is not None:
    self.reply(200,old['reply']) if old['body']==body else self.reply(409,{'error':'request conflict'})
    return
   if body['expected_revision']!=len(w.events):self.reply(409,{'error':'stale revision','revision':len(w.events)});return
   previous=copy.deepcopy(w) if self.server.federated else copy.deepcopy(w.s)
   try:result=w.act(body['kind'],body['args'])
   except (Reject,TypeError,KeyError,ValueError,RecursionError):self.reply(422,{'error':'rejected action'});return
   response={'result':result,'revision':len(w.events)}
   self.server.reqs[req]={'body':body,'reply':response}
   try:self.server.persist()
   except OSError:
    if self.server.federated:self.server.world=previous
    else:w.s=previous;w.events.pop()
    del self.server.reqs[req];self.reply(500,{'error':'receipt write failed'});return
   self.reply(200,response)
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--contract',required=True);p.add_argument('--receipt',required=True);p.add_argument('--port',type=int,default=8768);a=p.parse_args()
 spec=strict_load(Path(a.contract).read_text());Server(('127.0.0.1',a.port),spec,a.receipt).serve_forever()
