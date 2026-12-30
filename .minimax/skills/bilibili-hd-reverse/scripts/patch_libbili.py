import sys, struct, shutil
p = sys.argv[1]
with open(p,'rb') as f:
    data = bytearray(f.read())
orig = bytes(data[0x8da0:0x8da8])
print('orig bytes:', orig.hex())
# 0x8da0: mov w0, wzr  (0x52800000); 0x8da4: ret (0xd65f03c0)
new = struct.pack('<II', 0x52800000, 0xd65f03c0)
assert orig == bytes.fromhex('ff8300d1fd7b01a9'), orig.hex()
data[0x8da0:0x8da8] = new
with open(p,'wb') as f:
    f.write(data)
print('patched to:', new.hex())
