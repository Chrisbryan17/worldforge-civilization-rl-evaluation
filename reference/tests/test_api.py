import unittest, tempfile, threading, json, urllib.request, urllib.error
from pathlib import Path
from civilization.world import compile_episode
from civilization.api import Server
from civilization.verify import verify
class Api(unittest.TestCase):
 def test_isolated_protocol_restart_and_idempotency(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'receipt.json';spec=compile_episode('hvac',33,7,1,1,3,0)
   def start():
    server=Server(('127.0.0.1',0),spec,p)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    return server,thread,'http://127.0.0.1:'+str(server.server_port)
   def stop(s,t):s.shutdown();s.server_close();t.join()
   def get(url):return json.load(urllib.request.urlopen(url))
   def post(url,body):
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:return 200,json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:return e.code,json.load(e)
   server,thread,url=start()
   try:
    o=get(url+'/observe')
    self.assertNotIn('regime',o);self.assertNotIn('buyer',o);self.assertNotIn('switch',o);self.assertNotIn('inspection',o) # evidence nested only
    body={'request':'probe-a','expected_revision':0,'kind':'probe','args':{'axis':'settlement'}}
    status,result=post(url+'/act',body);self.assertEqual(status,200);self.assertEqual(result['result']['value'],1)
    self.assertEqual(post(url+'/act',body),(200,result))
    self.assertEqual(post(url+'/act',{**body,'args':{'axis':'inspection'}})[0],409)
    self.assertEqual(post(url+'/act',{**body,'request':'stale'})[0],409)
    self.assertEqual(post(url+'/act',{'request':'probe-b','expected_revision':1,'kind':'peek','args':{}})[0],422)
    self.assertEqual(get(url+'/observe')['revision'],1)
    with self.assertRaises(urllib.error.HTTPError):get(url+'/export')
   finally:stop(server,thread)
   server,thread,url=start()
   try:
    self.assertEqual(get(url+'/observe')['revision'],1)
    self.assertEqual(post(url+'/act',body),(200,result))
    for i in range(7):
     self.assertEqual(post(url+'/act',{'request':f'tick-{i}','expected_revision':i+1,'kind':'tick','args':{}})[0],200)
    self.assertTrue(get(url+'/observe')['done'])
    self.assertTrue(verify(spec,json.loads(p.read_text())['submission'])['valid'])
   finally:stop(server,thread)
if __name__=='__main__':unittest.main()
