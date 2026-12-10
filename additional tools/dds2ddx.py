############################################################################################
###^-^-^-^-^-^-^-^-^-^-^-Based on Death_Dealer's Skyrim-DDX-Tool^-^-^-^-^-^-^-^-^-^-^-^-^###
###-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-Edited by Google AI^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-###
###^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-DDS-DDX Conversion-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^###
############################################################################################
import struct, zlib, binascii, sys, Tkinter, array, os
import tkFileDialog as filedialog
from tkFileDialog import askopenfilename
############################################################################################
root = Tkinter.Tk()
root.withdraw()
infile = filedialog.askopenfilename(title = "Select a .dds to extract..",
    filetypes = (("Direct Draw Surface Files","*.dds"),
    ("all files","*.*")))
if not infile:
    sys.exit(0)
############################################################################################ 
with open(infile, 'rb') as infile_:
    full_dds = infile_.read()

infile_read = full_dds[:128]
raw_dds = full_dds[128:]
############################################################################################
head = (b'\x4F\x5A\x50\x33')
height, width = struct.unpack('<II', infile_read[12:20])
src_mips = struct.unpack('<I', infile_read[28:32])[0]

fourcc_raw = infile_read[84:88]
if fourcc_raw == b'DXT1':
    block_size = 8
elif fourcc_raw in (b'DXT3', b'DXT5'):
    block_size = 16
else:
    print('ERROR: Unsupported or uncompressed DDS format (FourCC=%r)' % fourcc_raw)
    sys.exit(1)

max_dim = max(height, width)
min_dim = min(height, width)

# Байт 0x04 считается строго по большей стороне max(W, H)
if max_dim < 128:
    keyint = 0
else:
    a = 128
    keyint = 1
    while a < max_dim:
        keyint += 1
        a *= 2

print('keyint1 = ' + str(keyint))

hex_keyint = struct.pack('>B', keyint)
hex_keyint = (b'\x05\x00\x00' + hex_keyint)

head_part_1 = infile_read[:28]
head_part_2 = infile_read[32:]

# Полное число мипмапов от max_dim до 1x1 (или 0, если в исходном .dds мипов нет)
if src_mips <= 1:
    keyint2 = 0
else:
    keyint2 = 1
    a = 1
    while a < max_dim:
        keyint2 += 1
        a *= 2

print('keyint2 = ' + str(keyint2))
hex_keyint2 = struct.pack('<I', keyint2)

# Автовыбор 1 уровня при min(W, H) < 128 или отсутствии мипмапов
if min_dim < 128 or src_mips <= 1:
    Imagelevel = '1'
    print('Auto ImageLevel = 1 (min_dim=%d, src_mips=%d)' % (min_dim, src_mips))
else:
    Imagelevel = raw_input('Enter a ImageLevel (2-3) = ').strip()

header = (head + hex_keyint + head_part_1 + hex_keyint2 + head_part_2)

nvtt_tag = (b'\x4E\x56\x54\x54\x04\x00\x02\x00')
header_1 = header[:76]
header_2 = header[84:]
header = header_1 + nvtt_tag + header_2

print('Format = %s (%dx%d, src_mips=%d)' % (fourcc_raw.decode('ascii'), width, height, src_mips))

y = array.array('L', header)
y.byteswap()
header_prep_ = (binascii.hexlify(y))
ddx_header = (binascii.unhexlify(header_prep_))

############################################################################################
def mip_bytes(w, h, bsize):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bsize

lvl = int(Imagelevel)
null = (b'\x00\x00\x00\x00')

mip0_size = mip_bytes(width, height, block_size)

if lvl == 1:
    # Весь поток целиком уходит в средний слот (0x8C)
    med_c = zlib.compress(raw_dds, 9)
    med_size = struct.pack('>I', len(med_c))
    ddx = ddx_header + null + med_size + null + med_c

elif lvl == 2:
    # Старший слой (W x H) -> medium, остаток (W/2 .. 1x1) -> small
    med_raw = raw_dds[:mip0_size]
    sm_raw  = raw_dds[mip0_size:]
    if not sm_raw:
        print('ERROR: DDS has no mipmaps for level 2 split!')
        sys.exit(1)

    med_c = zlib.compress(med_raw, 9)
    sm_c  = zlib.compress(sm_raw, 9)
    med_size = struct.pack('>I', len(med_c))
    sm_size  = struct.pack('>I', len(sm_c))
    ddx = ddx_header + sm_size + med_size + null + sm_c + med_c

elif lvl == 3:
    # Старший слой (W x H) -> large, второй (W/2 x H/2) -> medium, остаток -> small
    w2 = max(1, width // 2)
    h2 = max(1, height // 2)
    mip1_size = mip_bytes(w2, h2, block_size)

    lg_raw  = raw_dds[:mip0_size]
    med_raw = raw_dds[mip0_size : mip0_size + mip1_size]
    sm_raw  = raw_dds[mip0_size + mip1_size :]
    if not med_raw or not sm_raw:
        print('ERROR: DDS has not enough mipmaps for level 3 split!')
        sys.exit(1)

    lg_c  = zlib.compress(lg_raw, 9)
    med_c = zlib.compress(med_raw, 9)
    sm_c  = zlib.compress(sm_raw, 9)
    lg_size  = struct.pack('>I', len(lg_c))
    med_size = struct.pack('>I', len(med_c))
    sm_size  = struct.pack('>I', len(sm_c))
    ddx = ddx_header + sm_size + med_size + lg_size + sm_c + med_c + lg_c

else:
    print('ERROR: Invalid ImageLevel = %s' % Imagelevel)
    sys.exit(1)

with open(infile[:-4] + '.ddx', 'wb') as out:
    out.write(ddx)

print('Done -> %s.ddx' % infile[:-4])
############################################################################################
