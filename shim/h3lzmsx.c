/*
 * h3lzmsx.dll - stand-in for the Windows Compression API under Wine/Proton.
 *
 * Heroes III HD-2D's ddraw.dll unpacks its town data with CreateDecompressor /
 * Decompress / CloseDecompressor (cabinet.dll ordinals 40, 43, 45, LZMS). Wine does
 * not implement them, so the game aborts the first time a town screen opens.
 *
 * patch_ddraw.py unpacks every town block ahead of time into towns.pak and links it
 * into this DLL. Decompress() finds the block it is asked for by size and FNV-1a
 * hash and copies the unpacked bytes out. Any other input fails, as the real API would
 * on data it cannot read.
 *
 * Built freestanding (no CRT, no imports) with clang + lld-link, so no Windows SDK
 * is needed.
 */
typedef unsigned int u32;
typedef unsigned char u8;

/* towns.pak layout: u32 count, then count x {fnv, packed size, offset, unpacked size}, then data */
__asm__(".section .rdata,\"dr\"\n.balign 16\n_pak:\n.incbin \"towns.pak\"\n.text\n");
extern const u8 pak[] __asm__("_pak");

static u32 fnv1a(const u8* p, u32 n)
{
	u32 h = 0x811c9dc5u;
	while (n--) h = (h ^ *p++) * 0x01000193u;
	return h;
}

__declspec(dllexport) int __stdcall CreateDecompressor(u32 algorithm, void* allocation_routines, void** handle)
{
	if (!handle) return 0;
	*handle = (void*)1; /* stateless: any non-null handle will do */
	return 1;
}

__declspec(dllexport) int __stdcall CloseDecompressor(void* handle)
{
	return 1;
}

__declspec(dllexport) int __stdcall Decompress(void* handle, const u8* in, u32 in_size, u8* out, u32 out_size, u32* written)
{
	const u32* table = (const u32*)pak;
	const u32 hash = fnv1a(in, in_size);
	for (u32 i = 0; i < table[0]; i++) {
		const u32* e = table + 1 + 4 * i;
		if (e[0] != hash || e[1] != in_size) continue;
		if (written) *written = e[3];
		if (!out || out_size < e[3]) return 0;
		const u8* src = pak + e[2];
		for (u32 k = 0; k < e[3]; k++) out[k] = src[k];
		return 1;
	}
	if (written) *written = 0;
	return 0;
}
