import Lean

/-- FIPS 180-4 SHA-256, executable in Lean; no external command or crypto FFI. -/
def k256 : Array UInt32 := #[
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]

def rotr (x n : UInt32) : UInt32 := (x >>> n) ||| (x <<< (32 - n))
def big0 (x : UInt32) : UInt32 := rotr x 2 ^^^ rotr x 13 ^^^ rotr x 22
def big1 (x : UInt32) : UInt32 := rotr x 6 ^^^ rotr x 11 ^^^ rotr x 25
def small0 (x : UInt32) : UInt32 := rotr x 7 ^^^ rotr x 18 ^^^ (x >>> 3)
def small1 (x : UInt32) : UInt32 := rotr x 17 ^^^ rotr x 19 ^^^ (x >>> 10)
def choose (x y z : UInt32) : UInt32 := (x &&& y) ^^^ ((~~~x) &&& z)
def majority (x y z : UInt32) : UInt32 := (x &&& y) ^^^ (x &&& z) ^^^ (y &&& z)

def sha256 (input : ByteArray) : Array UInt32 := Id.run do
  let bitLen := input.size * 8
  let mut buf := input.push 0x80
  let pad := (56 + 64 - buf.size % 64) % 64
  for _ in [:pad] do buf := buf.push 0
  for i in [:8] do buf := buf.push (UInt8.ofNat (bitLen >>> (8 * (7-i))))
  let mut h : Array UInt32 := #[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]
  for block in [:buf.size / 64] do
    let mut w : Array UInt32 := #[]
    for i in [:16] do
      let off := block*64+i*4
      let x := (UInt32.ofNat (buf[off]!).toNat <<< 24) ||| (UInt32.ofNat (buf[off+1]!).toNat <<< 16) ||| (UInt32.ofNat (buf[off+2]!).toNat <<< 8) ||| UInt32.ofNat (buf[off+3]!).toNat
      w := w.push x
    for i in [16:64] do
      w := w.push (small1 w[i-2]! + w[i-7]! + small0 w[i-15]! + w[i-16]!)
    let mut a := h[0]!; let mut b := h[1]!; let mut c := h[2]!; let mut d := h[3]!
    let mut e := h[4]!; let mut f := h[5]!; let mut g := h[6]!; let mut hh := h[7]!
    for i in [:64] do
      let t1 := hh + big1 e + choose e f g + k256[i]! + w[i]!
      let t2 := big0 a + majority a b c
      hh := g; g := f; f := e; e := d + t1; d := c; c := b; b := a; a := t1 + t2
    h := #[h[0]!+a,h[1]!+b,h[2]!+c,h[3]!+d,h[4]!+e,h[5]!+f,h[6]!+g,h[7]!+hh]
  return h

def sha256Hex (s : String) : String := Id.run do
  let hex := "0123456789abcdef".toList.toArray
  let mut result := ""
  for word in sha256 s.toUTF8 do
    for i in [:8] do
      result := result.push hex[((word >>> UInt32.ofNat (4*(7-i))).toNat) % 16]!
  return result
