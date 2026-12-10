############################################################################################
###^-^-^-^-^-^-^-^-^-^-^-Based on Death_Dealer's Skyrim-DDX-Tool^-^-^-^-^-^-^-^-^-^-^-^-^###
###-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-Edited by Google AI^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-###
###^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-DDX-DDS Conversion-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^-^###
############################################################################################
import struct, zlib, binascii, sys, Tkinter, array, os
from Tkinter import *
import tkFileDialog as filedialog
from tkFileDialog import askopenfilename
############################################################################################
root = Tk()
root.withdraw()
infile = filedialog.askopenfilename(title = "Select a .ddx to extract..",
    filetypes = (("Direct Draw X Files","*.ddx"),
    ("all files","*.*")))
if not infile:
    sys.exit(0)
############################################################################################ 
with open(infile, 'rb') as infile_:
    full_data = infile_.read()

infile_read = full_data[:148]
y = array.array('I', infile_read)
y.byteswap()

############################################################################################
data_len_1 = struct.unpack('>I', infile_read[136:140])[0]  # small
data_len_2 = struct.unpack('>I', infile_read[140:144])[0]  # medium
data_len_3 = struct.unpack('>I', infile_read[144:148])[0]  # large
############################################################################################

height = y[5]
width  = y[6]
orig_mips = y[9]

fourcc = struct.pack('<I', y[23])
block_size = 8 if fourcc == b'DXT1' else 16

def calc_linear_size(w, h, bsize):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bsize

def calc_mip_count(w, h):
    mips = 1
    m = max(w, h)
    while m > 1:
        m //= 2
        mips += 1
    return mips

# Если в .ddx стояло 0 (текстуры без мипов из interface), в стандартном .dds пишем 1
total_mips = orig_mips if orig_mips > 0 else 1

hdr = array.array('I', y[2:34])
hdr[3] = height
hdr[4] = width
hdr[5] = calc_linear_size(width, height, block_size)
hdr[7] = total_mips
dds_header = hdr.tostring()

############################################################################################
offset = 148
small_decom  = b''
medium_decom = b''
large_decom  = b''

if data_len_1 != 0:
    small_decom = zlib.decompress(full_data[offset:offset + data_len_1])
    offset += data_len_1

if data_len_2 != 0:
    medium_decom = zlib.decompress(full_data[offset:offset + data_len_2])
    offset += data_len_2

if data_len_3 != 0:
    large_decom = zlib.decompress(full_data[offset:offset + data_len_3])
    offset += data_len_3

levels = (1 if data_len_1 else 0) + (1 if data_len_2 else 0) + (1 if data_len_3 else 0)

# В .dds мипмапы идут от самого крупного к самому мелкому: large -> medium -> small
out_dds = os.path.splitext(os.path.basename(infile))[0] + '.dds'
with open(out_dds, 'wb') as out_:
    out_.write(dds_header)
    out_.write(large_decom)
    out_.write(medium_decom)
    out_.write(small_decom)

print('%s - %dx%d (mips=%d, levels=%d)' % (out_dds, width, height, total_mips, levels))
############################################################################################
