# SPDX-License-Identifier: MPL-2.0
"""Binary-level round trips and malformed-input checks with no app access."""
from unittest import TestCase
from random import Random
from pages_lab.wire import (FormatError, Message, field, frame, inflate, inflate_raw,
                            literal_block, encode_records, records, readvar, uvar, scalar)
from pages_lab.text import entries, units, offsets, starts, utf16slice, reference_table
from pages_lab.edit import change_text
from .support import replace


class WireTests(TestCase):
    def test_varint_edges(self):
        values={0,1,(1<<64)-1}
        for i in range(1,64):values.update(((1<<i)-1,1<<i,(1<<i)+1))
        for n in values:
            buf=uvar(n)
            self.assertEqual(readvar(b'X'+buf+b'Y',1),(n,len(buf)+1))
        for v in [-1,1<<64]:
            with self.assertRaises(FormatError):uvar(v)
        for buf in [b'',b'\x80',b'\x80'*10,b'\xff'*9+b'\x02']:
            with self.assertRaises(FormatError):readvar(buf)

    def test_unknown_noncanonical_field(self):
        raw=field(104,field(7,2))+b'\x08\x81\x00'+field(3,'μ')+field(512,1.5,1)
        m=Message(raw)
        self.assertEqual(bytes(m),raw)
        self.assertEqual(m.get(1),1)
        self.assertEqual(m.string(3),'μ')
        self.assertEqual(scalar(m.get(512)),1.5)
        changed=m.within((104,),lambda x:x.put(7,999))
        self.assertTrue(bytes(changed).endswith(b'\x08\x81\x00'+field(3,'μ')+field(512,1.5,1)))

    def test_repeated_order(self):
        m=Message(field(1,2)+field(7,4)+field(1,5)+field(2,11))
        with self.assertRaises(FormatError):m.put(1,17)
        self.assertEqual(bytes(m.replace(1,[9,10,11])),field(1,9)+field(7,4)+field(1,10)+field(1,11)+field(2,11))
        self.assertEqual(m.replace(1,[]).all(1),[])

    def test_field_boundaries(self):
        for raw in [b'\0',b'\x0b',b'\x09\x01',b'\x0a\x03ab',b'\x08',b'\x0d\x00']:
            with self.subTest(raw=raw),self.assertRaises(FormatError):Message(raw)
        for n in (0,-1,1<<29):
            with self.assertRaises(FormatError):field(n,3)

    def test_snappy_literal_and_multiblock(self):
        rng=Random(854110)
        for size in (0,1,2,59,60,61,255,256,257,32767,32768,32769,65537,98767):
            raw=rng.randbytes(size)
            self.assertEqual(inflate_raw(literal_block(raw)),raw)
            self.assertEqual(inflate(frame(raw)),raw)
            if size:
                with self.assertRaises(FormatError):inflate(frame(raw),size-1)

    def test_snappy_three_copy_modes(self):
        # Two initial literals, then an overlapping copy with a distance of two.
        for tag,distance in [(1,b'\x02'),(14,b'\x02\0'),(15,b'\x02\0\0\0')]:
            raw=b'\x06\x04ab'+bytes([tag])+distance
            self.assertEqual(inflate_raw(raw),b'ababab')

    def test_snappy_corruption(self):
        for block in (b'\x00\x00x',b'\x04\x01\x00',b'\x04\x01\x01',b'\x03\x08ab',uvar(8*1024**2+1)):
            with self.assertRaises(FormatError):inflate_raw(block)
        for raw in (b'\x04',b'\x01\x01\x00\x00\x00',b'\0\x02\0\0\0'):
            with self.assertRaises(FormatError):inflate(raw)

    def test_secondary_payload_readonly(self):
        info=lambda k:field(1,k)+field(3,2)
        head=field(1,71)+field(2,info(77777))+field(2,info(0))
        raw=uvar(len(head))+head+field(4,1)+field(9,7)
        r,=records(raw)
        self.assertEqual(inflate(encode_records([r])),raw)
        with self.assertRaises(FormatError):r.changed(r.body)
        with self.assertRaises(FormatError):list(records(raw[:-1]))

    def test_offsets(self):
        s='🐛a\n🌱b\x04🍂\x05c\x0cd'
        self.assertEqual(units(s),14)
        self.assertEqual(starts(s),[0,4,8,11,13])
        self.assertEqual(utf16slice(s,4,6),'🌱')
        self.assertEqual([i for i,c in offsets(s) if c=='b'],[6])
        with self.assertRaises(FormatError):utf16slice(s,1,3)

    def test_edits_shift_unknown_row_attributes(self):
        m=Message().put(3,'Fly now').put(8,reference_table([(0,99),(4,100)]))
        rows=entries(m,8)
        rows[1]=rows[1].put(888,b'keep')
        m=m.within((8,),lambda x:x.replace(1,rows))
        after=change_text(m,replace('Fly','🪶'))
        self.assertEqual(entries(after,8)[1].get(1),3)
        self.assertEqual(entries(after,8)[1].get(888),b'keep')

    def test_forbid_split_clusters_and_runs(self):
        for phrase,word in [('e\u0301','e'),('👩‍🔬','👩'),('🇺🇸','🇺'),('🖐🏽','🖐')]:
            with self.assertRaises(FormatError):change_text(Message().put(3,phrase),replace(word,'Y'))
        m=Message().put(3,'Fly now').put(8,reference_table([(0,99),(4,100)]))
        with self.assertRaises(FormatError):change_text(m,replace('y n','q'))

