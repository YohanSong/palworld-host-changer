"""Guild data tests on synthetic GroupSaveDataMap bytes (no real save needed).

    python scripts\\test_guild.py
"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import host_changer as hc  # noqa: E402

HOST, B, C, D = hc.HOST_GUID, b"\xb1" * 16, b"\xc2" * 16, b"\xd3" * 16


def u32(n):
    return struct.pack("<I", n)


def fstr(s):
    if s.isascii():
        return u32(len(s) + 1) + s.encode() + b"\0"
    return struct.pack("<i", -(len(s) + 1)) + s.encode("utf-16-le") + b"\0\0"


def guild(admin, members, roles=True, trailing=b"\0" * 4):
    """members: [(uid, name, role)]. roles=False is the layout older than Palworld 1.0."""
    out = b"\x0f" * 16 + fstr("group") + u32(1) + HOST + b"\x77" * 16        # one pal handle (001 sentinel)
    out += b"\x02" + b"\0" * 4 + u32(2) + b"\x55" * 32 + u32(0) + u32(7)      # org type, two bases, level
    out += u32(1) + b"\x66" * 16 + fstr("길드") + D                            # camp points, name, last renamed by
    out += u32(1) + b"\x88" * 16 + b"\0" * 24 + u32(3) + C                    # one map marker
    if roles:
        out += u32(3) + b"\x01\x02\x03" + u32(0)                              # guild chest roles
    out += admin + u32(len(members))
    for i, (uid, name, role) in enumerate(members):
        out += uid + struct.pack("<q", 639_000_000_000_000_000 + i) + fstr(name)
        if roles:
            out += bytes([role])
    if roles:
        out += u32(3) + b"\x02" + u32(5) + bytes([0, 3, 4, 5, 7]) + b"\x03" + u32(2) + b"\x04\x07" + b"\x04" + u32(0)
    return out + trailing


def world(*guilds, gtype="EPalGroupType::Guild"):
    out = b"GroupSaveDataMap\0" + fstr("MapProperty") + b"\0" * 8 + fstr("StructProperty") * 2 + b"\0"
    out += u32(0) + u32(len(guilds))
    for i, g in enumerate(guilds):
        out += bytes([i + 1]) * 16
        out += fstr("GroupType") + fstr("EnumProperty") + b"\0" * 8 + fstr("EPalGroupType") + b"\0" + fstr(gtype)
        out += fstr("RawData") + fstr("ArrayProperty") + b"\0" * 8 + fstr("ByteProperty") + b"\0" + u32(len(g)) + g
        out += fstr("None")
    return out


class GuildSwap(unittest.TestCase):
    def check(self, *guilds, **kw):
        """HOST and B trade places in the leader and member uids; every other byte stays."""
        s = {HOST: B, B: HOST}
        before = world(*[guild(a, m, **kw) for a, m in guilds])
        after = world(*[guild(s.get(a, a), [(s.get(u, u), n, r) for u, n, r in m], **kw) for a, m in guilds])
        got, _ = hc.fix_group_blobs(before, HOST, B)
        self.assertEqual(got, after)
        self.assertEqual(hc.fix_group_blobs(got, HOST, B)[0], before, "swapping back must restore the original bytes")

    def test_solo_guilds(self):
        self.check((HOST, [(HOST, "Host", 1)]), (B, [(B, "친구", 1)]))

    def test_host_and_friend_share_a_guild(self):
        self.check((HOST, [(HOST, "Host", 1), (B, "친구", 3)]))

    def test_host_guild_has_another_member_and_target_is_solo(self):
        self.check((HOST, [(HOST, "Host", 1), (C, "Carol", 3)]), (B, [(B, "Bob", 1)]))

    def test_four_members_led_by_a_guest(self):
        self.check((C, [(C, "Carol", 1), (HOST, "Host", 2), (D, "디", 3), (B, "Bob", 3)]))

    def test_guild_larger_than_eight(self):
        self.check((HOST, [(HOST, "Host", 1), (B, "Bob", 3)] + [(bytes([0x20 + i]) * 16, f"p{i}", 3) for i in range(10)]))

    def test_layout_before_1_0(self):
        self.check((HOST, [(HOST, "Host", 1), (B, "Bob", 3)]), roles=False)

    def test_unknown_layout_stops_instead_of_half_swapping(self):
        with self.assertRaisesRegex(RuntimeError, "guild data"):
            hc.fix_group_blobs(world(guild(HOST, [(HOST, "Host", 1), (B, "Bob", 3)], trailing=b"\0" * 9)), HOST, B)

    def test_other_group_types_do_not_stop_the_swap(self):
        data = world(b"\x0f" * 16 + fstr("group") + u32(0) + b"\0" * 9, gtype="EPalGroupType::IndependentGuild")
        self.assertEqual(hc.fix_group_blobs(data, HOST, B)[0], data)


if __name__ == "__main__":
    unittest.main()
