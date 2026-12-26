"""Public synthetic fixture packing only; private banks are not disclosed."""
def vals(spec):
    h=spec['horizon']
    # Each market: day tape has cap, clue, two orders (urgent/cost/price),
    # both latent laws per day, buyer behavior. C only exposes public fields.
    arr=[h,spec['probe_limit']]
    for s in spec['markets']:
        arr += [s['buyer'],s['probe_limit']]
        for d in range(90):
            if d>=h:arr += [0]*10;continue
            t=s['tape'][d]
            ls=s['regime']^(sum(d>=v for v in s['switches']['settlement'])%2)
            li=s['inspection']^(sum(d>=v for v in s['switches']['inspection'])%2)
            arr += [t['capacity'],t['clue'],ls,li]+[o[f] for o in t['orders'] for f in ('urgent','cost','price')]
    return arr
