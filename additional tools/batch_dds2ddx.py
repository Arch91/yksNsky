import os, sys, struct, zlib, array, binascii, subprocess

SRC_DIR     = os.path.join('usleep', 'textures')
VANILLA_DIR = os.path.join('textures_ps3', 'textures')
OUT_DIR     = os.path.join('usleep_ps3', 'textures')

def get_vanilla_info(ddx_path):
    """Возвращает (levels, vanilla_w, vanilla_h) из оригинального .ddx, либо (0, 0, 0)."""
    if not os.path.isfile(ddx_path):
        return 0, 0, 0
    with open(ddx_path, 'rb') as f:
        hdr = f.read(148)
    if len(hdr) < 148 or hdr[:4] != b'\x33\x50\x5A\x4F':
        return 0, 0, 0
    vh, vw = struct.unpack('>II', hdr[20:28])
    s1, s2, s3 = struct.unpack('>III', hdr[136:148])
    lvls = (1 if s1 > 0 else 0) + (1 if s2 > 0 else 0) + (1 if s3 > 0 else 0)
    return lvls, vw, vh

def mip_bytes(w, h, bsize):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bsize

def run_nvdxt_temp(src_dds_path, tmp_dds_path, dxt_flag, need_mips, target_w=0, target_h=0):
    """Прогоняет DDS через nvdxt.exe (сжатие RGBA, достройка мипов или уменьшение до target_w x target_h)."""
    cmd = ['nvdxt', dxt_flag]
    if target_w > 0 and target_h > 0:
        cmd.extend(['-prescale', str(target_w), str(target_h), '-RescaleKaiser'])
    if not need_mips:
        cmd.extend(['-nmips', '1'])
    cmd.extend(['-file', src_dds_path, '-outfile', tmp_dds_path])
    subprocess.call(cmd, stdout=open(os.devnull, 'wb'), stderr=subprocess.STDOUT)
    return os.path.isfile(tmp_dds_path)

def build_ddx_from_dds(dds_path, out_ddx_path, target_lvl, van_w, van_h):
    with open(dds_path, 'rb') as f:
        full_dds = f.read()

    if len(full_dds) < 128 or full_dds[:4] != b'DDS ':
        return False, 'Not a valid DDS', False

    hdr_le = full_dds[:128]
    raw_dds = full_dds[128:]

    height, width = struct.unpack('<II', hdr_le[12:20])
    orig_w, orig_h = width, height
    src_mips = struct.unpack('<I', hdr_le[28:32])[0]
    pf_flags = struct.unpack('<I', hdr_le[80:84])[0]
    fourcc_raw = hdr_le[84:88]
    a_mask = struct.unpack('<I', hdr_le[104:108])[0]

    temp_used = None
    is_compressed = fourcc_raw in (b'DXT1', b'DXT3', b'DXT5')
    missing_mips = (target_lvl > 1 and src_mips < target_lvl)
    need_downscale = (van_w > 0 and van_h > 0 and (width > van_w or height > van_h))

    if not is_compressed or missing_mips or need_downscale:
        if fourcc_raw == b'DXT1':
            dxt_flag = '-dxt1a'
        elif fourcc_raw == b'DXT3':
            dxt_flag = '-dxt3'
        elif fourcc_raw == b'DXT5':
            dxt_flag = '-dxt5'
        else:
            has_alpha = bool((pf_flags & 0x1) or (a_mask != 0))
            dxt_flag = '-dxt5' if has_alpha else '-dxt1a'

        scale_w = van_w if need_downscale else 0
        scale_h = van_h if need_downscale else 0

        temp_used = out_ddx_path + '.tmp.dds'
        if not run_nvdxt_temp(dds_path, temp_used, dxt_flag, target_lvl > 1, scale_w, scale_h):
            return False, 'nvdxt failed (%s)' % dxt_flag, need_downscale

        with open(temp_used, 'rb') as f:
            full_dds = f.read()
        hdr_le = full_dds[:128]
        raw_dds = full_dds[128:]
        height, width = struct.unpack('<II', hdr_le[12:20])
        src_mips = struct.unpack('<I', hdr_le[28:32])[0]
        fourcc_raw = hdr_le[84:88]

    if temp_used and os.path.isfile(temp_used):
        os.remove(temp_used)

    if fourcc_raw == b'DXT1':
        block_size = 8
    elif fourcc_raw in (b'DXT3', b'DXT5'):
        block_size = 16
    else:
        return False, 'Unsupported FourCC: %r' % fourcc_raw, need_downscale

    max_dim = max(height, width)

    if max_dim < 128:
        keyint1 = 0
    else:
        a = 128
        keyint1 = 1
        while a < max_dim:
            keyint1 += 1
            a *= 2

    hex_keyint = b'\x05\x00\x00' + struct.pack('>B', keyint1)

    if src_mips <= 1:
        keyint2 = 0
    else:
        keyint2 = 1
        a = 1
        while a < max_dim:
            keyint2 += 1
            a *= 2

    hex_keyint2 = struct.pack('<I', keyint2)

    header = b'\x4F\x5A\x50\x33' + hex_keyint + hdr_le[:28] + hex_keyint2 + hdr_le[32:]
    nvtt_tag = b'\x4E\x56\x54\x54\x04\x00\x02\x00'
    header = header[:76] + nvtt_tag + header[84:]

    y = array.array('L', header)
    y.byteswap()
    ddx_header = binascii.unhexlify(binascii.hexlify(y))

    null = b'\x00\x00\x00\x00'
    mip0_size = mip_bytes(width, height, block_size)

    if target_lvl == 1:
        med_c = zlib.compress(raw_dds, 9)
        ddx = ddx_header + null + struct.pack('>I', len(med_c)) + null + med_c

    elif target_lvl == 2:
        med_raw = raw_dds[:mip0_size]
        sm_raw  = raw_dds[mip0_size:]
        if not sm_raw:
            return False, 'Not enough mipmaps for lvl=2', need_downscale
        med_c = zlib.compress(med_raw, 9)
        sm_c  = zlib.compress(sm_raw, 9)
        ddx = ddx_header + struct.pack('>I', len(sm_c)) + struct.pack('>I', len(med_c)) + null + sm_c + med_c

    elif target_lvl == 3:
        w2 = max(1, width // 2)
        h2 = max(1, height // 2)
        mip1_size = mip_bytes(w2, h2, block_size)
        lg_raw  = raw_dds[:mip0_size]
        med_raw = raw_dds[mip0_size : mip0_size + mip1_size]
        sm_raw  = raw_dds[mip0_size + mip1_size :]
        if not med_raw or not sm_raw:
            return False, 'Not enough mipmaps for lvl=3', need_downscale
        lg_c  = zlib.compress(lg_raw, 9)
        med_c = zlib.compress(med_raw, 9)
        sm_c  = zlib.compress(sm_raw, 9)
        ddx = (ddx_header +
               struct.pack('>I', len(sm_c)) +
               struct.pack('>I', len(med_c)) +
               struct.pack('>I', len(lg_c)) +
               sm_c + med_c + lg_c)
    else:
        return False, 'Invalid target_lvl=%d' % target_lvl, need_downscale

    with open(out_ddx_path, 'wb') as out:
        out.write(ddx)

    tags = []
    if need_downscale:
        tags.append('downscaled %dx%d -> %dx%d' % (orig_w, orig_h, van_w, van_h))
    if missing_mips:
        tags.append('rebuilt mips')
    suffix = (' (' + ', '.join(tags) + ')') if tags else ''
    return True, '%s %dx%d lvl=%d%s' % (fourcc_raw.decode('ascii'), width, height, target_lvl, suffix), need_downscale

def main():
    if not os.path.isdir(SRC_DIR):
        print('ERROR: Source folder not found: %s' % SRC_DIR)
        sys.exit(1)

    converted = 0
    downscaled_count = 0
    skipped = []
    errors = []

    for root, dirs, files in os.walk(SRC_DIR):
        for fname in files:
            if not fname.lower().endswith('.dds'):
                continue

            src_dds = os.path.join(root, fname)
            rel_path = os.path.relpath(src_dds, SRC_DIR)
            rel_ddx = os.path.splitext(rel_path)[0] + '.ddx'

            vanilla_ddx = os.path.join(VANILLA_DIR, rel_ddx)
            target_lvl, van_w, van_h = get_vanilla_info(vanilla_ddx)

            if target_lvl == 0:
                skipped.append(rel_ddx)
                print('[SKIP - NO VANILLA] %s' % rel_ddx)
                continue

            out_ddx = os.path.join(OUT_DIR, rel_ddx)
            out_folder = os.path.dirname(out_ddx)
            if not os.path.isdir(out_folder):
                os.makedirs(out_folder)

            ok, info, was_downscaled = build_ddx_from_dds(src_dds, out_ddx, target_lvl, van_w, van_h)
            if ok:
                converted += 1
                if was_downscaled:
                    downscaled_count += 1
                print('[OK] %s (%s)' % (rel_ddx, info))
            else:
                errors.append((rel_ddx, info))
                print('[ERR] %s -> %s' % (rel_ddx, info))

    print('-' * 70)
    print('Converted:                   %d' % converted)
    print('Downscaled to vanilla size:  %d' % downscaled_count)
    print('Skipped (no vanilla .ddx):   %d' % len(skipped))
    print('Errors:                      %d' % len(errors))

if __name__ == '__main__':
    main()
