#!/usr/bin/env python3
"""Make Heroes III HD-2D (github.com/flamacore/heroes3-hd2d) run under Wine/Proton.

Run it on the game folder, with the game closed, after installing the mod:

    python3 patch_ddraw.py "/path/to/prefix/drive_c/Games/HoMM3"

What it does:
  1. Town fix (always). ddraw.dll unpacks its town data with the Windows Compression
     API (LZMS), which Wine lacks, so opening any town crashes the game with
     "unimplemented function Cabinet.dll.40". The script takes the packed town data out
     of your own ddraw.dll, unpacks it with wimlib, builds h3lzmsx.dll around it and
     points ddraw.dll's Cabinet.dll import at that DLL instead.
  2. Ray tracing helper fix (--rt, experimental). The game passes its process handle to
     h3rt.exe by inheritance, which arrives invalid under Wine ("DuplicateHandle failed
     (6)" in h3rt.log). Dropping that argument makes h3rt.exe fall back to
     OpenProcess(pid). This alone may not be enough for ray tracing to work.

The original is kept as ddraw.dll.orig (restore it with --restore).
Needs: python3, wimlib (libwim), clang and lld (lld-link).
"""
import argparse, ctypes, ctypes.util, os, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LZMS_MAGIC = bytes.fromhex('0a51e5c0')  # Windows Compression API buffer header
WIMLIB_LZMS = 3


def find_towns(dll):
    """Locate the TOWNS resource: a table of N+1 u32 offsets followed by N LZMS blocks."""
    p = dll.find(LZMS_MAGIC)
    while p >= 0:
        for first in range(8, 257, 4):  # size of the offset table = offset of the first block
            t = p - first
            if t < 0 or struct.unpack_from('<I', dll, t)[0] != first:
                continue
            at = struct.unpack_from(f'<{first // 4}I', dll, t)
            # the table holds one more offset than there are blocks (the end of the last one)
            if all(dll[t + at[i]:t + at[i] + 4] == LZMS_MAGIC for i in range(len(at) - 1)) and at[-1] > at[-2]:
                return t, at
        p = dll.find(LZMS_MAGIC, p + 1)
    sys.exit('town data not found in ddraw.dll (unknown mod version?)')


def unpack_block(wim, block):
    """Decode one Windows Compression API LZMS buffer: 24-byte header, then sized chunks."""
    total, chunk = struct.unpack_from('<QQ', block, 8)
    dec = ctypes.c_void_p()
    if wim.wimlib_create_decompressor(WIMLIB_LZMS, ctypes.c_size_t(chunk), ctypes.byref(dec)):
        sys.exit('wimlib could not create an LZMS decompressor')
    out, p = bytearray(), 24
    while len(out) < total:
        (size,) = struct.unpack_from('<I', block, p)
        p += 4
        want = min(chunk, total - len(out))
        data = block[p:p + size]
        p += size
        if size == want:  # chunk stored uncompressed
            out += data
            continue
        buf = ctypes.create_string_buffer(want)
        if wim.wimlib_decompress(data, ctypes.c_size_t(size), buf, ctypes.c_size_t(want), dec):
            sys.exit('wimlib failed to unpack a town block')
        out += buf.raw
    wim.wimlib_free_decompressor(dec)
    return bytes(out)


def fnv1a(b):
    h = 0x811c9dc5
    for x in b:
        h = ((h ^ x) * 0x01000193) & 0xffffffff
    return h


def build_shim(dll, game):
    lib = os.environ.get('WIMLIB') or ctypes.util.find_library('wim')
    if not lib:
        sys.exit('wimlib not found: install it (Arch: wimlib, Debian/Ubuntu: libwim15, Fedora: wimlib)')
    wim = ctypes.CDLL(lib)
    t, at = find_towns(dll)
    blocks = [bytes(dll[t + at[i]:t + at[i + 1]]) for i in range(len(at) - 1)]
    raws = [unpack_block(wim, b) for b in blocks]
    pak = bytearray(struct.pack('<I', len(blocks)))
    off = 4 + 16 * len(blocks)
    for b, r in zip(blocks, raws):
        pak += struct.pack('<IIII', fnv1a(b), len(b), off, len(r))
        off += len(r)
    for r in raws:
        pak += r
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, 'towns.pak'), 'wb').write(pak)
        shutil.copy(os.path.join(HERE, 'shim', 'h3lzmsx.c'), tmp)
        run(['clang', '--target=i686-pc-windows-msvc', '-O2', '-ffreestanding', '-fno-builtin',
             '-fno-stack-protector', '-c', 'h3lzmsx.c', '-o', 'h3lzmsx.obj'], tmp)
        run(['lld-link', '/dll', '/noentry', '/nodefaultlib', '/machine:x86', '/safeseh:no',
             '/def:' + os.path.join(HERE, 'shim', 'h3lzmsx.def'), '/out:h3lzmsx.dll', 'h3lzmsx.obj'], tmp)
        shutil.copy(os.path.join(tmp, 'h3lzmsx.dll'), game)
    print(f'h3lzmsx.dll built with {len(blocks)} towns')


def run(cmd, cwd):
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except FileNotFoundError:
        sys.exit(f'{cmd[0]} not found: install clang and lld')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('game', help='game folder (with "h3hota HD.exe" or "h3era HD.exe" and the mod\'s ddraw.dll)')
    ap.add_argument('--rt', action='store_true', help='also apply the experimental ray tracing helper fix')
    ap.add_argument('--restore', action='store_true', help='put the original ddraw.dll back')
    a = ap.parse_args()
    path = os.path.join(a.game, 'ddraw.dll')
    orig = path + '.orig'
    if a.restore:
        if not os.path.exists(orig):
            sys.exit('no ddraw.dll.orig to restore')
        os.replace(orig, path)
        print('original ddraw.dll restored')
        return
    if not os.path.exists(path):
        sys.exit(f'{path} not found: install the mod first')
    dll = bytearray(open(path, 'rb').read())
    if b'h3lzmsx.dll' in dll and not os.path.exists(orig):
        sys.exit('ddraw.dll is already patched but ddraw.dll.orig is missing')
    if os.path.exists(orig):  # always patch from the original, so running it again is safe
        dll = bytearray(open(orig, 'rb').read())
    else:
        shutil.copy2(path, orig)
    i = dll.find(b'Cabinet.dll\0')
    if i < 0:
        sys.exit('ddraw.dll does not import Cabinet.dll: unknown mod version?')
    build_shim(dll, a.game)
    dll[i:i + 11] = b'h3lzmsx.dll'  # same length, so nothing else in the file moves
    done = ['town fix']
    if a.rt:
        s = b'h3rt.exe %lu %llu\0'
        j = dll.find(s)
        if j < 0:
            print('warning: ray tracing helper command line not found, --rt skipped')
        else:
            r = b'h3rt.exe %lu'
            dll[j:j + len(s)] = r + b'\0' * (len(s) - len(r))
            done.append('ray tracing helper fix')
    open(path + '.tmp', 'wb').write(dll)
    os.replace(path + '.tmp', path)
    print('patched ddraw.dll:', ', '.join(done))


if __name__ == '__main__':
    main()
