import io
import unittest
from jarvis.transport.tls import read_frame, encode, LIMIT


class FrameTests(unittest.TestCase):
    def test_oversize_and_malformed_frames(self):
        for raw in (b"{}", b"[]\n", b"not-json\n", b"x"*(LIMIT+1)):
            with self.assertRaises(ValueError):
                read_frame(io.BytesIO(raw))
        with self.assertRaises(ValueError):
            encode({"text":"z"*LIMIT})

    def test_round_trip_unicode(self):
        obj = {"text":"JARVIS — résumé"}
        self.assertEqual(read_frame(io.BytesIO(encode(obj))), obj)
