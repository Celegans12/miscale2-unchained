# Score candidate load addresses for the firmware body (file offset 0x10 onward or whole file).
import struct, sys
from capstone import *
d = open('firmware/mi-scale2_V1.0.0.12.fw','rb').read()
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
# literal words in the image that look like code pointers (0x10000..0x30000)
words = [struct.unpack_from('<I', d, o)[0] for o in range(0, len(d)-3, 4)]
ptrs = [w for w in words if 0x10000 <= w < 0x30000]
print('pointer-like literals', len(ptrs), 'min', hex(min(ptrs)), 'max', hex(max(ptrs)))
# For each candidate base (address of file offset 0), count pointers landing in-image
best=[]
for base in range(0x10000, 0x20000, 0x10):
    inimg = sum(1 for p in ptrs if base <= (p & ~1) < base+len(d))
    best.append((inimg, base))
best.sort(reverse=True)
print('top bases by in-image pointers', [(c,hex(b)) for c,b in best[:8]])
# Check function-entry plausibility: pointers that land on a push {.., lr} (ARM stmdb sp!) or thumb push
def score(base):
    s=0
    for p in set(ptrs):
        off=(p&~1)-base
        if 0<=off<len(d)-4:
            if p&1:
                h=struct.unpack_from('<H',d,off)[0]
                if (h&0xff00)==0xb500: s+=1
            else:
                w=struct.unpack_from('<I',d,off)[0]
                if (w&0xffff0000)==0xe92d0000: s+=1
    return s
for c,b in best[:8]: print(hex(b), 'push-at-target', score(b))
