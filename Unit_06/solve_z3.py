#!/usr/bin/env python3
import re
import hashlib
from z3 import BitVec, BitVecVal, BoolVal, Solver, If, And, Or, ZeroExt, sat

W = 64
SH = "bitcoin_challenge.sh"


line = next(l for l in open(SH) if l.startswith("btcdeb"))
TOKENS = line[line.index('"[') + 2: line.rindex(']"')].split()


def push(tok):
    if re.fullmatch(r'-?\d+', tok):
        return ('d', list(num_to_bytes(int(tok))))
    if re.fullmatch(r'[0-9a-fA-F]+', tok) and len(tok) % 2 == 0:
        return ('d', list(bytes.fromhex(tok)))
    raise ValueError("unknown token " + tok)


def num_to_bytes(n):
    if n == 0:
        return b''
    neg, a = n < 0, abs(n)
    out = bytearray(a.to_bytes((a.bit_length() + 7) // 8, 'little'))
    if out[-1] & 0x80:
        out.append(0x80 if neg else 0x00)
    elif neg:
        out[-1] |= 0x80
    return bytes(out)


def cell(c):
    return BitVecVal(c, W) if isinstance(c, int) else ZeroExt(W - 8, c)


def cells_to_num(cells):
    if not cells:
        return BitVecVal(0, W)
    mag = BitVecVal(0, W)
    for i, c in enumerate(cells):
        v = cell(c)
        if i == len(cells) - 1:
            v = v & 0x7f
        mag = mag | (v << (8 * i))
    top = cell(cells[-1])
    return If((top & 0x80) != 0, -mag, mag)


def to_num(item):
    kind, val = item
    if kind == 'n':
        return val
    if kind == 'd':
        return cells_to_num(val)
    raise ValueError("opaque value used as a number")


def concrete(item):
    kind, val = item
    assert kind == 'd' and all(isinstance(c, int) for c in val), item
    if not val:
        return 0
    mag = int.from_bytes(bytes(val), 'little') & ~(0x80 << (8 * (len(val) - 1)))
    return -mag if val[-1] & 0x80 else mag


def eq(a, b):
    if 'h' in (a[0], b[0]):
        return None
    if a[0] == 'd' and b[0] == 'd':
        if len(a[1]) != len(b[1]):
            return BoolVal(False)
        return And([cell(x) == cell(y) for x, y in zip(a[1], b[1])] + [BoolVal(True)])
    return to_num(a) == to_num(b)


BIN = {
    'OP_ADD':    lambda a, b: a + b,
    'OP_SUB':    lambda a, b: a - b,
    'OP_MUL':    lambda a, b: a * b,
    'OP_DIV':    lambda a, b: a / b,
    'OP_MOD':    lambda a, b: a % b,
    'OP_AND':    lambda a, b: a & b,
    'OP_OR':     lambda a, b: a | b,
    'OP_XOR':    lambda a, b: a ^ b,
    'OP_LSHIFT': lambda a, b: a << b,
    'OP_RSHIFT': lambda a, b: a >> b,
    'OP_NUMEQUAL':    lambda a, b: If(a == b, BitVecVal(1, W), BitVecVal(0, W)),
    'OP_GREATERTHAN': lambda a, b: If(a > b, BitVecVal(1, W), BitVecVal(0, W)),
    'OP_LESSTHAN':    lambda a, b: If(a < b, BitVecVal(1, W), BitVecVal(0, W)),
}


def symbolic_run(key_cells):
    st = [('d', list(key_cells))]
    out = []
    for t in TOKENS:
        if t == 'OP_DUP':
            st.append(st[-1])
        elif t == 'OP_SWAP':
            st[-1], st[-2] = st[-2], st[-1]
        elif t == 'OP_DROP':
            st.pop()
        elif t == 'OP_SIZE':
            st.append(('n', BitVecVal(len(st[-1][1]), W)))
        elif t == 'OP_CAT':
            b = st.pop(); a = st.pop()
            st.append(('d', a[1] + b[1]))
        elif t == 'OP_LEFT':
            n = concrete(st.pop()); a = st.pop()
            st.append(('d', a[1][:n]))
        elif t == 'OP_RIGHT':
            n = concrete(st.pop()); a = st.pop()
            st.append(('d', a[1][-n:] if n else []))
        elif t == 'OP_NOT':
            v = to_num(st.pop())
            st.append(('n', If(v == 0, BitVecVal(1, W), BitVecVal(0, W))))
        elif t == 'OP_0NOTEQUAL':
            v = to_num(st.pop())
            st.append(('n', If(v != 0, BitVecVal(1, W), BitVecVal(0, W))))
        elif t == 'OP_NEGATE':
            st.append(('n', -to_num(st.pop())))
        elif t == 'OP_ABS':
            v = to_num(st.pop())
            st.append(('n', If(v < 0, -v, v)))
        elif t == 'OP_HASH160':
            st.pop(); st.append(('h', None))
        elif t == 'OP_EQUAL':
            b, a = st.pop(), st.pop()
            c = eq(a, b)
            st.append(('n', If(c, BitVecVal(1, W), BitVecVal(0, W))))
        elif t == 'OP_EQUALVERIFY':
            b, a = st.pop(), st.pop()
            c = eq(a, b)
            if c is not None:
                out.append(c)
        elif t == 'OP_VERIFY':
            out.append(to_num(st.pop()) != 0)
        elif t in BIN:
            b, a = to_num(st.pop()), to_num(st.pop())
            st.append(('n', BIN[t](a, b)))
        elif t == 'OP_CHECKSIG':
            pass
        else:
            st.append(push(t))
    return out


def hash160(b):
    return hashlib.new('ripemd160', hashlib.sha256(b).digest()).hexdigest()


def main():
    key = [BitVec("b%02d" % i, 8) for i in range(1, 34)]
    cons = symbolic_run(key)
    target = re.search(r'OP_HASH160 ([0-9a-f]{40})', line).group(1)
    print("clauses asserted : %d" % len(cons))
    print("hash160 target   : %s" % target)

    s = Solver()
    s.add(cons)
    found = []
    while s.check() == sat and len(found) < 20:
        m = s.model()
        val = bytes(m[k].as_long() for k in key)
        found.append(val)
        print("  model %-2d %s  hash160 %s" %
              (len(found), val.hex(), "OK" if hash160(val) == target else "mismatch"))
        if hash160(val) == target:
            print("\nPUBLIC KEY: %s" % val.hex())
            return val.hex()
        s.add(Or([k != m[k] for k in key]))
    print("\nno model matched the hash160 commitment")


if __name__ == "__main__":
    main()
