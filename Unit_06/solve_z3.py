#!/usr/bin/env python3
import re
import hashlib
from z3 import BitVec, BitVecVal, Solver, If, And, Or, sat

W = 64
SH = "bitcoin_challenge.sh"

line = next(l for l in open(SH) if l.startswith("btcdeb"))
body = line[line.index('"[') + 2: line.rindex(']"')]
target = re.search(r'OP_HASH160\s+([0-9a-f]{40})', body).group(1)

body = re.sub(r'OP_SIZE\s+33\s+OP_EQUALVERIFY', '', body)
body = re.sub(r'OP_HASH160\s+[0-9a-f]{40}\s+OP_EQUALVERIFY', '', body)
body = re.sub(r'(\d+)\s+OP_LEFT\s+1\s+OP_RIGHT(\s+000a\s+OP_CAT\s+2\s+OP_LEFT)?', r'@\1', body)
toks = [t for t in body.split() if t not in ('OP_DUP', 'OP_SWAP', 'OP_CHECKSIG')]

B = {i: BitVec('b%02d' % i, W) for i in range(1, 34)}
TRUE, FALSE = BitVecVal(1, W), BitVecVal(0, W)

BIN = {'OP_ADD': lambda a, b: a + b, 'OP_SUB': lambda a, b: a - b,
       'OP_MUL': lambda a, b: a * b, 'OP_DIV': lambda a, b: a / b,
       'OP_AND': lambda a, b: a & b, 'OP_OR': lambda a, b: a | b,
       'OP_XOR': lambda a, b: a ^ b,
       'OP_LSHIFT': lambda a, b: a << b, 'OP_RSHIFT': lambda a, b: a >> b,
       'OP_EQUAL': lambda a, b: If(a == b, TRUE, FALSE),
       'OP_NUMEQUAL': lambda a, b: If(a == b, TRUE, FALSE),
       'OP_GREATERTHAN': lambda a, b: If(a > b, TRUE, FALSE),
       'OP_LESSTHAN': lambda a, b: If(a < b, TRUE, FALSE)}

st, cons = [], [And(v >= 0, v <= 255) for v in B.values()]
for t in toks:
    if t[0] == '@':
        st.append(B[int(t[1:])])
    elif t in BIN:
        b, a = st.pop(), st.pop()
        st.append(BIN[t](a, b))
    elif t == 'OP_NOT':
        st.append(If(st.pop() == 0, TRUE, FALSE))
    elif t == 'OP_0NOTEQUAL':
        st.append(If(st.pop() != 0, TRUE, FALSE))
    elif t == 'OP_EQUALVERIFY':
        b, a = st.pop(), st.pop()
        cons.append(a == b)
    elif re.fullmatch(r'-?\d+', t):
        st.append(BitVecVal(int(t), W))
    else:
        raise ValueError(t)

s = Solver()
s.add(cons)
while s.check() == sat:
    m = s.model()
    key = bytes(m[B[i]].as_long() for i in range(1, 34))
    good = hashlib.new('ripemd160', hashlib.sha256(key).digest()).hexdigest() == target
    print("%s %s" % (key.hex(), "OK" if good else "hash mismatch"))
    # key found=026ff1e0f79b224f8ef5497c6a14fce596c1ae8bd49fd241613ce4d32af18289f6
    if good:
        break
    s.add(Or([B[i] != m[B[i]] for i in range(1, 34)]))
