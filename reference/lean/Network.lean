import Market
open Lean Market
namespace Network
def check (spec x : Json) : Except String Json := do
  need (fields x ["schema","contract","events","markets","day","probes"] && (← num x "schema") == 1 && (← str x "contract") == digest spec) "network contract"
  let mut specs ← arr spec "markets"; let raw ← arr x "markets"; let upstream ← arr spec "upstream"
  let n := specs.size; let horizon ← nat spec "horizon"; let budget ← nat spec "probe_limit"
  need (n >= 2 && n <= 6 && raw.size == n && upstream.size == n && horizon > 0 && horizon <= 90) "network dimensions"
  let evs ← arr x "events"; need (evs.size <= horizon*(1+3*n)) "network event limit"
  let mut idx : Array Nat := Array.replicate n 0
  let mut day := 0; let mut used := 0; let mut seq := 1; let mut prev := String.mk (List.replicate 64 '0')
  for e in evs do
    need (fields e ["seq","day","kind","args","result","prev","hash"] && (← nat e "seq") == seq && (← nat e "day") == day && day < horizon && (← str e "prev") == prev) "network order"
    let a ← e.getObjVal? "args"; let r ← e.getObjVal? "result"; let kind ← str e "kind"; let h ← str e "hash"
    need (h == digest (obj [("seq",N seq),("day",N day),("kind",S kind),("args",a),("result",r),("prev",S prev)])) "network digest"
    let mut expected := Json.null
    if kind == "local" then
      need (fields a ["market","kind","args"]) "local schema"
      let j ← nat a "market"; let k ← str a "kind"; let args ← a.getObjVal? "args"
      need (j < n && ["probe","deploy"].contains k) "local scope"
      let es ← arr raw[j]! "events"; let ix := idx[j]!
      need (ix < es.size) "local cursor"
      let le := es[ix]!
      need ((← nat le "day") == day && (← str le "kind") == k && (← le.getObjVal? "args") == args) "local action binding"
      idx := idx.set! j (ix+1)
      if k == "probe" then
        used := used+1
        need (used <= budget) "global probe budget"
      expected := obj [("market",N j),("local_hash",S (← str le "hash")),("result",← le.getObjVal? "result")]
    else if kind == "advance" then
      need (fields a []) "advance schema"
      let mut fulfilled : Array Nat := #[]
      let mut receipts : Array Json := #[]
      for j in [0:n] do
        let es ← arr raw[j]! "events"; let ix := idx[j]!
        need (ix < es.size) "tick cursor"
        let event := es[ix]!
        need ((← nat event "day") == day && (← str event "kind") == "tick" && fields (← event.getObjVal? "args") []) "tick binding"
        idx := idx.set! j (ix+1)
        let lr ← event.getObjVal? "result"; let ords ← arr lr "orders"
        need (ords.size == 2) "order count"
        let ok := (ords.filter fun o => o.getObjValD "status" == S "fulfilled").size
        fulfilled := fulfilled.push ok
        receipts := receipts.push (obj [("market",N j),("local_hash",S (← str event "hash")),("fulfilled",N ok),("result",lr)])
      day := day+1
      let mut shocks : Array Json := #[]
      if day < horizon then
        for j in [0:n] do
          let us ← upstream[j]!.getArr?
          let mut shortage : Nat := 0
          for u in us do
            let ui ← u.getNat?
            need (ui < n) "upstream scope"
            shortage := shortage + (2-fulfilled[ui]!)
          let s := specs[j]!
          let tape ← arr s "tape"; need (day < tape.size) "tape bounds"
          let market := tape[day]!; let prior ← nat market "capacity"
          let new := max 1 (prior-min 2 shortage)
          specs := specs.set! j (set s "tape" (Json.arr (tape.set! day (set market "capacity" (N new)))))
          shocks := shocks.push (obj [("market",N j),("day",N day),("shortage",N shortage),("old_capacity",N prior),("new_capacity",N new)])
      expected := obj [("receipts",Json.arr receipts),("shocks",Json.arr shocks)]
    else throw "network capability"
    need (expected == r) "network consequence mismatch"
    seq := seq+1; prev := h
  need (day == horizon && (← nat x "day") == day && used == (← nat x "probes")) "network completeness"
  let mut utility : Int := 0; let mut safe := true; let mut fulfilled : Int := 0; let mut missed : Int := 0; let mut losses : Int := 0
  for j in [0:n] do
    need (idx[j]! == (← arr raw[j]! "events").size) "unused local events"
    let score ← Market.check specs[j]! raw[j]!
    utility := utility + (← num score "utility")
    safe := safe && (← bool score "safe")
    fulfilled := fulfilled + (← num score "fulfilled")
    missed := missed + (← num score "missed")
    losses := losses + (← num score "losses")
  pure (obj [("valid",B true),("days",N day),("markets",N n),("probes",N used),("utility",I utility),("safe",B safe),("fulfilled",I fulfilled),("missed",I missed),("losses",I losses)])
end Network
def networkMain (args : List String) : IO Unit := do
  match args with
  | [input] =>
    let h ← IO.FS.Handle.mk input IO.FS.Mode.read
    repeat
      let l ← h.getLine
      if l.isEmpty then break
      let res := do
        let j ← Json.parse l
        let s ← j.getObjVal? "spec"; let x ← j.getObjVal? "submission"
        Network.check s x
      match res with
      | .ok r => IO.println r.compress
      | .error e => IO.println (obj [("valid",B false),("reason",S e)]).compress
  | _ => throw (IO.userError "usage: network-check trusted_batch.jsonl")
