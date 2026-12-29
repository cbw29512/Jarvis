"""Optional synthetic PCM/VAD gate, using verified receiver source only."""
import argparse
import logging
import struct
import sys
import tempfile
from pathlib import Path

from jarvis.voice import VoiceController, VoiceOutbox
from jarvis.voice_endpoint import EndpointGate
from receiver_shadow_gate import verify_sources

LOG = logging.getLogger(__name__)
TONE = struct.pack("<640h", *([3000, -3000] * 320))
QUIET = bytes(1280)


def run(archive):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        transport = root / "verified"
        verify_sources(archive, transport)
        sys.path.insert(0, str(transport))
        from speech_segmenter import SpeechSegmenter
        outbox = VoiceOutbox(root / "voice.db")
        mic = []
        controller = VoiceController(outbox, lambda epoch: mic.append(("on", epoch)),
                                     lambda: mic.append(("off", None)))
        gate = EndpointGate(controller, SpeechSegmenter())
        epoch = gate.open()
        now = 0.0

        def frames(count, pcm):
            nonlocal now
            segments = []
            keys = []
            for _ in range(count):
                now += .04
                result = gate.feed(epoch, pcm, now)
                if result:
                    segments.append(result)
                key = gate.tick(epoch, now)
                if key:
                    keys.append(key)
            return segments, keys

        # First segment wakes JARVIS. Next segment starts before endpointing.
        frames(20, TONE)
        wake, = frames(20, QUIET)[0]
        gate.complete(epoch, wake.sequence, "Jarvis", now)
        assert not frames(10, QUIET)[1]
        frames(20, TONE)
        request, = frames(20, QUIET)[0]
        # Delayed final ASR: idle audio must NOT submit yet.
        assert not frames(60, QUIET)[1]
        gate.complete(epoch, request.sequence, "tell me the time", now)
        assert not frames(25, QUIET)[1]
        _, keys = frames(30, QUIET)
        key, = keys
        assert outbox.lookup(key)["request"] == "tell me the time"
        assert not frames(60, QUIET)[1]
        print("PASS: actual archived VAD, wake + command, late ASR, silence, one durable request")

        old = epoch
        gate.close()
        epoch = gate.open()
        gate.complete(old, request.sequence, "Jarvis stale request", now)
        assert not frames(60, QUIET)[1]
        frames(20, TONE)
        segment, = frames(20, QUIET)[0]
        gate.close()
        gate.complete(epoch, segment.sequence, "Jarvis discard this", now)
        assert gate.tick(epoch, now) is None
        assert outbox.lookup(key)["request"] == "tell me the time"
        print("PASS: Silent discards unaccepted capture; old callbacks cannot enter next epoch")

        epoch = gate.open()
        frames(20, TONE)
        segment, = frames(20, QUIET)[0]
        try:
            gate.complete(epoch, segment.sequence + 1, "Jarvis wrong order", now)
        except ValueError:
            pass
        else:
            raise AssertionError("Out-of-order ASR accepted")
        assert gate.epoch is None and mic[-1][0] == "off"
        print("PASS: unexpected ASR sequence fails closed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args.archive.resolve())
    except Exception:
        LOG.exception("Archived endpoint gate failed")
        raise SystemExit(1)
