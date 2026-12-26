import Network
def main (args : List String) : IO Unit :=
  match args with
  | "market" :: tail => marketMain tail
  | "network" :: tail => networkMain tail
  | _ => throw (IO.userError "usage: worldforge-check market|network batch.jsonl")
