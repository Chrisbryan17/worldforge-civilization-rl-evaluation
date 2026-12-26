"""Run a ready-to-try demonstration of the single market and multi-institution federation."""
import json,tempfile
from pathlib import Path
from civilization.world import compile_episode,World,encode
from civilization.policy import budget_aware
from civilization.federation import compile_federation,Federation,recovery_network
from civilization.dual import score
def main():
 with tempfile.TemporaryDirectory(prefix='worldforge-demo-') as d:
  d=Path(d)
  for label,spec,world,policy in [
   ('limited-information market',compile_episode('florist',17,7,1,1,3,1,probe_limit=4),World,budget_aware),
   ('multi-market supply network',compile_federation(42,7,3),Federation,recovery_network)]:
   w=world(spec);policy(w);c=d/'contract.json';r=d/'receipt.json'
   c.write_text(encode(spec));r.write_text(encode(w.export()))
   receipt=score(c,r)
   assert receipt['accepted'] and receipt['feasible'],receipt
   print(label,json.dumps(receipt,indent=2))
if __name__=='__main__':main()
