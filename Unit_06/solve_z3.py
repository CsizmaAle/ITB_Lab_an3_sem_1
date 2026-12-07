# Solves bitcoin_challenge.sh with z3: runs the script symbolically, one 8-bit variable per pubkey byte.
# Usage: python3 solve_z3.py bitcoin_challenge.sh
import re, sys, hashlib
from z3 import BitVec, BitVecVal, ZeroExt, If, Or, Solver, sat

toks = re.search(r'"\[(.*)\]"', open(sys.argv[1]).read()).group(1).split()
W = 32                                       # wide enough that ADD/MUL never overflow
b = [BitVec(f'b{i}', 8) for i in range(33)]
bit = lambda c: If(c, BitVecVal(1, W), BitVecVal(0, W))

def num(x):                                  # ('B', i) = raw single byte -> script number (sign bit 0x80)
    if isinstance(x, tuple):
        v = ZeroExt(W - 8, b[x[1]])
        return If(v >= 128, -(v & 0x7f), v)
    return x

OPS = {'OP_ADD': lambda a, c: a + c, 'OP_SUB': lambda a, c: a - c, 'OP_MUL': lambda a, c: a * c,
       'OP_DIV': lambda a, c: a / c,         # bitvector division truncates toward zero, like C++
       'OP_AND': lambda a, c: a & c, 'OP_XOR': lambda a, c: a ^ c,
       'OP_LSHIFT': lambda a, c: a << c, 'OP_RSHIFT': lambda a, c: a >> c,
       'OP_NUMEQUAL': lambda a, c: bit(a == c), 'OP_GREATERTHAN': lambda a, c: bit(a > c)}

s, solver = ['PK'], Solver()
for i, t in enumerate(toks):
    if t == 'OP_HASH160': target = bytes.fromhex(toks[i + 1]); break   # hash checked outside z3
    elif t == 'OP_DUP': s.append(s[-1])
    elif t == 'OP_SWAP': s[-1], s[-2] = s[-2], s[-1]
    elif t == 'OP_SIZE': s.append(BitVecVal(33, W))
    elif t == 'OP_LEFT':                     # PK k OP_LEFT -> first k bytes; ('BC', i) 2 OP_LEFT -> unsigned byte
        n, x = s.pop().as_long(), s.pop()
        s.append(('L', n) if x == 'PK' else ZeroExt(W - 8, b[x[1]]))
    elif t == 'OP_RIGHT': s.pop(); s.append(('B', s.pop()[1] - 1))  # 1 OP_RIGHT -> last byte of prefix
    elif t == 'OP_CAT': assert s.pop() == b'\x00\x0a'; s.append(('BC', s.pop()[1]))
    elif t == 'OP_EQUAL': c = num(s.pop()); s.append(bit(num(s.pop()) == c))
    elif t == 'OP_EQUALVERIFY': solver.add(num(s.pop()) == num(s.pop()))
    elif t == 'OP_NOT': s.append(bit(num(s.pop()) == 0))
    elif t == 'OP_0NOTEQUAL': s.append(bit(num(s.pop()) != 0))
    elif t in OPS: c = num(s.pop()); s.append(OPS[t](num(s.pop()), c))
    else: s.append(BitVecVal(int(t), W) if re.fullmatch(r'-?\d+', t) else bytes.fromhex(t))

while solver.check() == sat:                 # enumerate every solution, keep the one matching HASH160
    m = solver.model()
    pk = bytes(m.eval(x, model_completion=True).as_long() for x in b)
    ok = hashlib.new('ripemd160', hashlib.sha256(pk).digest()).digest() == target
    print(pk.hex(), 'HASH160 OK' if ok else 'hash mismatch')
    solver.add(Or([x != v for x, v in zip(b, pk)]))
