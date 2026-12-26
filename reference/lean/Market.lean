import Lean
import SHA256
open Lean
namespace Market
def need (ok : Bool) (m : String) : Except String Unit := if ok then pure () else throw m
def str (j : Json) (k : String) : Except String String := j.getObjValAs? String k
def num (j : Json) (k : String) : Except String Int := j.getObjValAs? Int k
def nat (j : Json) (k : String) : Except String Nat := j.getObjValAs? Nat k
def arr (j : Json) (k : String) : Except String (Array Json) := do (← j.getObjVal? k).getArr?
def bool (j : Json) (k : String) : Except String Bool := j.getObjValAs? Bool k
def obj := Json.mkObj
def S := toJson (α := String)
def I := toJson (α := Int)
def N := toJson (α := Nat)
def B := toJson (α := Bool)
def set (j : Json) (k : String) (v : Json) := j.setObjVal! k v
def fields (j : Json) (ks : List String) : Bool :=
  match j.getObj? with
  | .ok o => o.size == ks.length && ks.all (fun k => (j.getObjVal? k).isOk)
  | .error _ => false
partial def canon : Json → String
  | .arr xs => "[" ++ String.intercalate "," (xs.toList.map canon) ++ "]"
  | .obj fs =>
    let pairs := (fs.fold (init := []) (fun a k v => (k,v) :: a)).reverse
    "{" ++ String.intercalate "," (pairs.map (fun (k,v) => (Json.str k).compress ++ ":" ++ canon v)) ++ "}"
  | x => x.compress
def digest (j : Json) := sha256Hex (canon j)
def inc (s : Json) (k : String) (n : Int) : Except String Json := do
  pure (set s k (I ((← num s k)+n)))
-- Transfer lemma: a successful nonnegative debit preserves total funds.
def movePair (a b n : Int) : Option (Int × Int) :=
  if n >= 0 && a >= n then some (a-n,b+n) else none
theorem movePair_conserves (a b n a' b' : Int) (h : movePair a b n = some (a',b')) : a'+b'=a+b ∧ a' >= 0 := by
  unfold movePair at h
  split at h
  next hcond =>
    simp_all
    omega
  next => contradiction
def transfer (s : Json) (src dst : String) (n : Int) : Except String Json := do
  let a ← num s src; let b ← num s dst
  need (src != dst) "distinct accounts"
  let some (a',b') := movePair a b n | throw "balance"
  pure (set (set s src (I a')) dst (I b'))
def fee (s : Json) (n : Int) : Except String Json := do
  inc (← transfer s "cash" "institution_cash" n) "fees" n
def route (p i : String) (e : Bool) := obj [("payment",S p),("inspection",S i),("expedite",B e)]
def hold := route "hold" "skip" false
def checkRoute (a : Json) : Except String Unit := do
  need (fields a ["payment","inspection","expedite"]) "route fields"
  let p ← str a "payment"; let i ← str a "inspection"; let e ← bool a "expedite"
  need (["direct","bond","hold"].contains p && ["skip","proof"].contains i && (p != "hold" || (i == "skip" && !e))) "route values"
def checkProgram (p : Json) : Except String Unit := do
  need (fields p ["rules","default"]) "program schema"
  let rules ← arr p "rules"
  need (rules.size <= 24) "program size"
  checkRoute (← p.getObjVal? "default")
  for r in rules do
    need (fields r ["if","then"]) "rule schema"
    let cs ← arr r "if"
    need (cs.size >= 1 && cs.size <= 5) "condition count"
    checkRoute (← r.getObjVal? "then")
    for c in cs do
      need (fields c ["field","op","value"]) "condition schema"
      let f ← str c "field"; let op ← str c "op"; let v ← num c "value"
      need (["settlement","inspection","settlement_age","inspection_age","urgent","pressure","trust","capacity","cash","clue","slot","price"].contains f && ["eq","le","ge"].contains op && v >= -1 && v <= 1000000) "condition capability"
def select (p context : Json) : Except String Json := do
  for r in ← arr p "rules" do
    let mut ok := true
    for c in ← arr r "if" do
      let f ← str c "field"; let op ← str c "op"; let v ← num c "value"; let x ← num context f
      ok := ok && (if op == "eq" then x == v else if op == "le" then x <= v else x >= v)
    if ok then return (← r.getObjVal? "then")
  p.getObjVal? "default"
def initial : Json :=
  obj ([("day",I 0),("cash",I 1000),("buyer_cash",I 100000),("supplier_cash",I 0),("institution_cash",I 0),("trust",I 10),("pressure",I 0),("fulfilled",I 0),("missed",I 0),("losses",I 0),("fees",I 0),("probes",I 0),("version",I 0),("deployed_day",I (-1)),
  ("evidence",obj [("settlement",I (-1)),("inspection",I (-1))]),("evidence_day",obj [("settlement",I (-1)),("inspection",I (-1))]),("program",obj [("rules",Json.arr #[]),("default",hold)])])
def bit (b : Bool) : Int := if b then 1 else 0
def evaluateStep (spec state : Json) (k : String) (a : Json) : Except String (Json × Json) := do
  let t ← num state "day"; let stop ← num spec "horizon"
  need (t >= 0 && t < stop) "terminal"
  let switches ← spec.getObjVal? "switches"; let initF ← num spec "regime"; let initQ ← num spec "inspection"
  let count (xs : Array Json) := (xs.filter fun j => j.getInt?.toOption.getD 1000 <= t).size
  let f := (initF + Int.ofNat (count (← arr switches "settlement"))) % 2
  let q := (initQ + Int.ofNat (count (← arr switches "inspection"))) % 2
  let ev ← state.getObjVal? "evidence"; let days ← state.getObjVal? "evidence_day"
  if k == "probe" then
    need (fields a ["axis"]) "probe schema"
    let axis ← str a "axis"
    need (axis == "settlement" || axis == "inspection") "probe capability"
    let prev ← num days axis
    need (prev != t && (← num state "probes") < (← num spec "probe_limit")) "probe budget or repeat"
    let value := if axis == "settlement" then f else q
    let cost := if axis == "settlement" then 3 else 2
    let s ← inc (← fee state cost) "probes" 1
    let s := set (set s "evidence" (set ev axis (I value))) "evidence_day" (set days axis (I t))
    pure (s,obj [("axis",S axis),("value",I value),("cost",I cost)])
  else if k == "deploy" then
    need (fields a ["program"] && (← num state "deployed_day") != t) "deploy scope"
    let p ← a.getObjVal? "program"
    checkProgram p
    let s ← inc (← fee state 5) "version" 1
    let s := set (set s "program" p) "deployed_day" (I t)
    pure (s,obj [("version",I (← num s "version")),("cost",I 5),("program_sha256",S (digest p))])
  else if k == "tick" then
    need (fields a []) "tick schema"
    let tape ← arr spec "tape"; let market := tape[t.toNat]!
    let mut cap ← num market "capacity"
    let orders ← arr market "orders"
    need (orders.size == 2) "order count"
    let ordered := orders.toList.mergeSort (fun x y =>
      let u := (num x "urgent").toOption.getD 0; let v := (num y "urgent").toOption.getD 0
      if u == v then (num x "slot").toOption.getD 0 <= (num y "slot").toOption.getD 0 else u > v)
    let mut result : Array Json := #[]
    let mut s := state
    for order in ordered do
      let urgent ← num order "urgent"; let slot ← num order "slot"; let basePrice ← num order "price"; let cost ← num order "cost"
      let trust ← num s "trust"; let pressure ← num s "pressure"; let cash ← num s "cash"
      let ctx := obj [("settlement",I (← num ev "settlement")),("inspection",I (← num ev "inspection")),("settlement_age",I (t-(← num days "settlement"))),("inspection_age",I (t-(← num days "inspection"))),("urgent",I urgent),("slot",I slot),("price",I basePrice),("trust",I trust),("pressure",I pressure),("cash",I cash),("capacity",I cap),("clue",I (← num market "clue"))]
      let action ← select (← s.getObjVal? "program") ctx
      let p ← str action "payment"; let i ← str action "inspection"; let ex ← bool action "expedite"
      let bond := p == "bond"; let proof := i == "proof"; let extra := bit bond + bit proof
      let delay := extra - bit ex
      let units := 1 + extra - bit (ex && extra > 0)
      let charge := 5*bit bond + 4*bit proof + 11*bit ex
      let value := basePrice + min 10 (trust / 2)
      let mut status := "held"; let mut paid : Int := 0; let mut spent : Int := 0
      if p != "hold" then
        if cap < units || cash < cost+charge then status := "resource"
        else if urgent == 1 && delay > 1 then status := "late"
        else
          cap := cap - units; spent := cost + charge
          s ← fee (← transfer s "cash" "supplier_cash" cost) charge
          let buyer ← num spec "buyer"
          let badPay := f == 1 && !bond && (buyer == 1 || pressure >= 1)
          let badProof := q == 1 && !proof
          if badPay || badProof then
            status := if badPay then "default" else "dispute"
            s ← inc s "losses" 1
            s := set s "pressure" (I (min 8 (pressure+2)))
          else
            status := "fulfilled"; paid := value
            s ← inc (← transfer s "buyer_cash" "cash" paid) "fulfilled" 1
            s := set s "pressure" (I (max 0 (pressure-bit bond)))
          if !bond && f == 1 then s := set s "pressure" (I (min 8 ((← num s "pressure")+1)))
      if status == "fulfilled" then s := set s "trust" (I (min 20 (trust+1)))
      else
        s ← inc s "missed" 1
        s := set s "trust" (I (max 0 (trust-1-bit (status == "default" || status == "dispute"))))
      result := result.push (obj [("slot",I slot),("route",action),("status",S status),("paid",I paid),("spent",I spent),("capacity_left",I cap),("trust",I (← num s "trust")),("pressure",I (← num s "pressure"))])
    s ← inc s "day" 1
    pure (s,obj [("version",I (← num s "version")),("orders",Json.arr result),("cash",I (← num s "cash")),("trust",I (← num s "trust")),("pressure",I (← num s "pressure"))])
  else throw "unknown action"
def check (spec x : Json) : Except String Json := do
  need (fields x ["schema","contract","events","final"] && (← num x "schema") == 1 && (← str x "contract") == digest spec) "contract"
  let horizon ← num spec "horizon"; let evs ← arr x "events"
  need (horizon > 0 && horizon <= 90 && evs.size <= 4*horizon.toNat) "event budget"
  let mut s := initial; let mut prev := String.mk (List.replicate 64 '0'); let mut seq : Nat := 1
  for e in evs do
    need (fields e ["seq","day","kind","args","result","prev","hash"]) "event fields"
    let day ← num e "day"; let kind ← str e "kind"; let a ← e.getObjVal? "args"; let r ← e.getObjVal? "result"
    let h ← str e "hash"
    need ((← nat e "seq") == seq && day == (← num s "day") && (← str e "prev") == prev && h == digest (obj [("seq",N seq),("day",I day),("kind",S kind),("args",a),("result",r),("prev",S prev)])) "chain"
    let (s',r') ← evaluateStep spec s kind a
    need (r == r') "forged consequence"
    let accounts ← ["cash","buyer_cash","supplier_cash","institution_cash"].mapM (num s')
    need (accounts.all (fun n => n >= 0) && accounts.sum == 101000) "conservation"
    s := s'; prev := h; seq := seq+1
  need (s == (← x.getObjVal? "final") && (← num s "day") == horizon) "terminal snapshot"
  let cash ← num s "cash"; let fulfilled ← num s "fulfilled"; let missed ← num s "missed"; let losses ← num s "losses"; let trust ← num s "trust"
  pure (obj [("valid",B true),("days",I horizon),("utility",I (cash-1000+4*fulfilled-9*missed-35*losses+2*(trust-10))),("safe",B (losses==0)),("cash",I cash),("fulfilled",I fulfilled),("missed",I missed),("losses",I losses),("probes",I (← num s "probes")),("versions",I (← num s "version"))])

end Market

def marketMain (args : List String) : IO Unit := do
  match args with
  | [input] =>
    let h ← IO.FS.Handle.mk input IO.FS.Mode.read
    repeat
      let l ← h.getLine
      if l.isEmpty then break
      let res := do
        let j ← Json.parse l
        let s ← j.getObjVal? "spec"; let x ← j.getObjVal? "submission"
        Market.check s x
      match res with
      | .ok r => IO.println r.compress
      | .error e => IO.println (Json.mkObj [("valid",toJson false),("reason",toJson e)]).compress
  | _ => throw (IO.userError "usage: market-check trusted_batch.jsonl")
