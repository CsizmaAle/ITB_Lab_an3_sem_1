import re, sys, hashlib, itertools, math

src = open(sys.argv[1]).read()
toks = re.search(r'"\[(.*)\]"', src).group(1).split()
VARIANT = sys.argv[2] if len(sys.argv) > 2 else 'num'   # 'num' or 'bytes' semantics for EQUAL on non-minimal pushes

def dec(v):
    if not v: return 0
    n = int.from_bytes(v, 'little')
    if v[-1] & 0x80: n = -(n & ~(0x80 << 8 * (len(v) - 1)))
    return n

def enc(n):
    if n == 0: return b''
    a, out = abs(n), bytearray()
    while a: out.append(a & 0xff); a >>= 8
    if out[-1] & 0x80: out.append(0x80 if n < 0 else 0)
    elif n < 0: out[-1] |= 0x80
    return bytes(out)

def push(t):
    return enc(int(t)) if re.fullmatch(r'-?\d+', t) else bytes.fromhex(t)

def h160(b): return hashlib.new('ripemd160', hashlib.sha256(b).digest()).digest()

BIN = {'OP_ADD': lambda a, b: a + b, 'OP_SUB': lambda a, b: a - b, 'OP_MUL': lambda a, b: a * b,
       'OP_DIV': lambda a, b: int(a / b), 'OP_AND': lambda a, b: a & b, 'OP_XOR': lambda a, b: a ^ b,
       'OP_OR': lambda a, b: a | b, 'OP_LSHIFT': lambda a, b: a << b, 'OP_RSHIFT': lambda a, b: a >> b,
       'OP_NUMEQUAL': lambda a, b: int(a == b), 'OP_GREATERTHAN': lambda a, b: int(a > b)}

def run(seg, pk):
    s = [pk]
    for t in seg:
        if t == 'OP_DUP': s.append(s[-1])
        elif t == 'OP_SWAP': s[-1], s[-2] = s[-2], s[-1]
        elif t == 'OP_SIZE': s.append(enc(len(s[-1])))
        elif t == 'OP_LEFT': n = dec(s.pop()); s.append(s.pop()[:n])
        elif t == 'OP_RIGHT': n = dec(s.pop()); s.append(s.pop()[-n:])
        elif t == 'OP_CAT': b = s.pop(); s.append(s.pop() + b)
        elif t in ('OP_EQUAL', 'OP_EQUALVERIFY'):
            b, a = s.pop(), s.pop()
            r = (dec(a) == dec(b)) if VARIANT == 'num' else (a == b)
            if t == 'OP_EQUALVERIFY':
                if not r: return False
            else: s.append(enc(int(r)))
        elif t == 'OP_NOT': s.append(enc(int(dec(s.pop()) == 0)))
        elif t == 'OP_0NOTEQUAL': s.append(enc(int(dec(s.pop()) != 0)))
        elif t == 'OP_HASH160': s.append(h160(s.pop()))
        elif t in BIN: b, a = dec(s.pop()), dec(s.pop()); s.append(enc(BIN[t](a, b)))
        else: s.append(push(t))
    return True

# split into constraints: each ends at OP_EQUALVERIFY; skip the final hash/checksig part
segs, cur = [], []
for t in toks:
    cur.append(t)
    if t == 'OP_EQUALVERIFY': segs.append(cur); cur = []
hash_seg = segs.pop()                      # OP_DUP OP_HASH160 <h> OP_EQUALVERIFY
target = bytes.fromhex(hash_seg[2])
segs = segs[1:]                            # drop OP_SIZE 33 check (length fixed to 33 below)

cons = []
for seg in segs:
    idx = sorted({int(seg[i]) - 1 for i in range(len(seg) - 3) if seg[i + 1:i + 4] == ['OP_LEFT', '1', 'OP_RIGHT']})
    cons.append((idx, seg))

dom = [set(range(256)) for _ in range(33)]
def ok(seg, assign):
    pk = bytearray(33)
    for i, v in assign.items(): pk[i] = v
    return run(seg, bytes(pk))

changed = True
while changed:
    changed = False
    for idx, seg in sorted(cons, key=lambda c: len(c[0])):
        if any(len(dom[i]) == 0 for i in idx): sys.exit(f'contradiction ({VARIANT})')
        if math.prod(len(dom[i]) for i in idx) > 300000: continue
        sup = {i: set() for i in idx}
        for combo in itertools.product(*(sorted(dom[i]) for i in idx)):
            if ok(seg, dict(zip(idx, combo))):
                for i, v in zip(idx, combo): sup[i].add(v)
        for i in idx:
            if sup[i] != dom[i]: dom[i] = sup[i]; changed = True

print('domain sizes:', [len(d) for d in dom])
for combo in itertools.product(*(sorted(d) for d in dom)):
    pk = bytes(combo)
    if all(run(seg, pk) for _, seg in cons) and h160(pk) == target:
        print('FOUND', pk.hex()); break
else:
    print('no candidate matches hash160')
