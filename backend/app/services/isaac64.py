"""ISAAC-64 流密码实现 - 用于微信朋友圈媒体解密
基于 https://bbs.kanxue.com/thread-290047-1.htm 的逆向分析
"""

MASK = (1 << 64) - 1


class Isaac64:
    def __init__(self, seed: int):
        self.mm = [0] * 256
        self.randrsl = [0] * 256
        self.aa = 0
        self.bb = 0
        self.cc = 0

        # Initialize with golden ratio constant
        a = b = c = d = e = f = g = h = 0x9e3779b97f4a7c15

        def mix():
            nonlocal a, b, c, d, e, f, g, h
            a = (a - e) & MASK; f ^= (h >> 9); h = (h + a) & MASK
            b = (b - f) & MASK; g ^= (a << 9) & MASK; a = (a + b) & MASK
            c = (c - g) & MASK; h ^= (b >> 23); b = (b + c) & MASK
            d = (d - h) & MASK; a ^= (c << 15) & MASK; c = (c + d) & MASK
            e = (e - a) & MASK; b ^= (d >> 14); d = (d + e) & MASK
            f = (f - b) & MASK; c ^= (e << 20) & MASK; e = (e + f) & MASK
            g = (g - c) & MASK; d ^= (f >> 17); f = (f + g) & MASK
            h = (h - d) & MASK; e ^= (g << 14) & MASK; g = (g + h) & MASK

        # Pre-mix 4 rounds
        for _ in range(4):
            mix()

        # Seed the state
        self.randrsl[0] = seed & MASK
        for i in range(0, 256, 8):
            a = (a + self.randrsl[i]) & MASK
            b = (b + self.randrsl[i+1]) & MASK
            c = (c + self.randrsl[i+2]) & MASK
            d = (d + self.randrsl[i+3]) & MASK
            e = (e + self.randrsl[i+4]) & MASK
            f = (f + self.randrsl[i+5]) & MASK
            g = (g + self.randrsl[i+6]) & MASK
            h = (h + self.randrsl[i+7]) & MASK
            mix()
            self.mm[i] = a; self.mm[i+1] = b; self.mm[i+2] = c; self.mm[i+3] = d
            self.mm[i+4] = e; self.mm[i+5] = f; self.mm[i+6] = g; self.mm[i+7] = h

        # Second pass
        for i in range(0, 256, 8):
            a = (a + self.mm[i]) & MASK
            b = (b + self.mm[i+1]) & MASK
            c = (c + self.mm[i+2]) & MASK
            d = (d + self.mm[i+3]) & MASK
            e = (e + self.mm[i+4]) & MASK
            f = (f + self.mm[i+5]) & MASK
            g = (g + self.mm[i+6]) & MASK
            h = (h + self.mm[i+7]) & MASK
            mix()
            self.mm[i] = a; self.mm[i+1] = b; self.mm[i+2] = c; self.mm[i+3] = d
            self.mm[i+4] = e; self.mm[i+5] = f; self.mm[i+6] = g; self.mm[i+7] = h

        self._isaac64()
        self._count = 256

    def _isaac64(self):
        self.cc = (self.cc + 1) & MASK
        self.bb = (self.bb + self.cc) & MASK
        for i in range(256):
            x = self.mm[i]
            idx = i & 3
            if idx == 0:
                self.aa = (self.aa ^ (~((self.aa << 21) & MASK))) & MASK
            elif idx == 1:
                self.aa = (self.aa ^ (self.aa >> 5)) & MASK
            elif idx == 2:
                self.aa = (self.aa ^ ((self.aa << 12) & MASK)) & MASK
            else:
                self.aa = (self.aa ^ (self.aa >> 33)) & MASK

            self.aa = (self.mm[(i + 128) & 255] + self.aa) & MASK
            y = (self.mm[(x >> 3) & 255] + self.aa + self.bb) & MASK
            self.mm[i] = y
            self.bb = (self.mm[(y >> 11) & 255] + x) & MASK
            self.randrsl[i] = self.bb
        self._count = 0

    def next(self) -> int:
        if self._count >= 256:
            self._isaac64()
        val = self.randrsl[self._count]
        self._count += 1
        return val

    def generate_keystream_be(self, size: int) -> bytes:
        """Generate big-endian keystream bytes"""
        result = bytearray(size)
        for i in range(0, size, 8):
            val = self.next()
            # Write as big-endian (critical! wrong endianness = garbled output)
            for j in range(8):
                if i + j < size:
                    result[i + j] = (val >> (56 - j * 8)) & 0xFF
        return bytes(result)


def decrypt_sns_media(encrypted_data: bytes, key: int, is_video: bool = False) -> bytes:
    """Decrypt SNS media using ISAAC-64 XOR
    
    Args:
        encrypted_data: Raw encrypted bytes from CDN
        key: ISAAC-64 seed from XML <key> attribute
        is_video: If True, only decrypt first 128KB
    
    Returns:
        Decrypted bytes (JPEG/PNG/MP4)
    """
    isaac = Isaac64(key)
    
    if is_video:
        # Video: only first 128KB is encrypted
        decrypt_len = min(131072, len(encrypted_data))
        keystream = isaac.generate_keystream_be(decrypt_len)
        result = bytearray(encrypted_data)
        for i in range(decrypt_len):
            result[i] ^= keystream[i]
        return bytes(result)
    else:
        # Image: entire file is encrypted
        keystream = isaac.generate_keystream_be(len(encrypted_data))
        return bytes(a ^ b for a, b in zip(encrypted_data, keystream))
