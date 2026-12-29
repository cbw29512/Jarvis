"""Optional real-receiver compatibility gate; use only a trusted local source archive."""
import asyncio
import hashlib
import json
import logging
import struct
import zipfile
from http.server import BaseHTTPRequestHandler

from jarvis.transport.tls import context

LOG = logging.getLogger(__name__)
# Operator-reported deployed source fingerprints matched these exact members.
# No private configuration, credential, firmware binary or other archive member
# is extracted. Never execute an arbitrary unverified archive.
HASHES = {
    "laptop.py": "d59b1d2cb40c478284c508a3e8e2f0a8a625f9e57ff65bcc97d96719c1ff21ec",
    "session.py": "be0e6e54f7ff345e51b308468068ca26a66260878045a213bb1621be53075e70",
    "workers.py": "9067fbdac8173169657508e7fd4f5699a48f365e5f10c4883762934b9526dd38",
    "protocol.py": "5da41305305cda03504b955026b5989567214b0267c87fb36b16e4905b2d261a",
    "speech_segmenter.py": "f638c76cd5301020a6ecc2fa1c8241ef7390c1bb36ebdd9c47218ee966effdfc",
    "whisper_client.py": "c0e791b66f09eb0c9607cffcd7de4b20d2202e4acc6f6c32e09f27dd47b5b696",
    "tts.py": "30b0a4ee028e1213d148b437fa4125599364b5e557788a86b7dbd759096f17aa",
}
OP = "synthetic-operator-" + "x" * 40
WORK = "synthetic-conversation-" + "y" * 40
HEARD, ANSWER = "Jarvis check the time.", "Synthetic JARVIS response."


def verify_sources(archive, destination):
    destination.mkdir()
    with zipfile.ZipFile(archive) as reader:
        for name, expected in HASHES.items():
            member = reader.getinfo("transport/" + name)
            if member.file_size > 16384:
                raise ValueError("Unexpected source size")
            raw = reader.read(member)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Source fingerprint mismatch: " + name)
            (destination / name).write_bytes(raw)


class WhisperFixture(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/inference":
            self.send_error(404)
            return
        size = int(self.headers["Content-Length"])
        if not 0 < size < 1048576:
            self.send_error(400)
            return
        self.rfile.read(size)
        payload = json.dumps({"text": HEARD}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        pass


class VoiceFixture:
    def __init__(self):
        self.seen = []

    def synthesize(self, message):
        self.seen.append(message)
        return b"\x01\x00" * 1300


async def exchange(bridge, whisper_port, certs):
    # These imports resolve only to hash-verified source staged by main().
    import protocol as wire
    from session import PcmReceiver
    voice = VoiceFixture()
    receiver = PcmReceiver(f"http://127.0.0.1:{whisper_port}/inference", bridge, voice)
    server = await asyncio.start_server(receiver.handle, "127.0.0.1", 0,
                                        ssl=context(certs["server"], True))
    try:
        reader, writer = await asyncio.open_connection(
            "127.0.0.1", server.sockets[0].getsockname()[1],
            ssl=context(certs["device"]), server_hostname="jarvis.test")
        try:
            writer.write(wire.encode(wire.make_frame(wire.VOICE_ENABLE, 17, 0)))
            tone = struct.pack("<640h", *([3000, -3000] * 320))
            for seq in range(40):
                pcm = tone if seq < 20 else bytes(1280)
                writer.write(wire.encode(wire.audio_frame(17, seq, pcm)))
            await writer.drain()
            while True:
                frame = await asyncio.wait_for(wire.read_frame(reader), 4)
                if frame.kind == wire.TEXT:
                    assert frame.payload.decode() == HEARD
                    break
            # Emulate the existing device's explicit finalized SUBMIT. This is
            # a compatibility test, not a claim about wake-word firmware.
            writer.write(wire.encode(wire.text_frame(wire.SUBMIT, 17, 1, HEARD)))
            writer.write(wire.encode(wire.end_frame(17, 40)))
            await writer.drain()
            frames = []
            while not any(f.payload == b"SESSION_ENDED" for f in frames):
                frames.append(await asyncio.wait_for(wire.read_frame(reader), 5))
            assert any(f.payload == b"SUBMISSION_ACCEPTED" for f in frames)
            reply = next(f for f in frames if f.kind == wire.RESPONSE)
            assert reply.payload.decode() == ANSWER and reply.sequence == 1
            assert voice.seen == [ANSWER]
            assert b"".join(f.payload for f in frames if f.kind == wire.VOICE_DATA) == b"\x01\x00"*1300
            assert any(f.kind == wire.VOICE_END for f in frames)
            assert not receiver.failures
            assert receiver.completed[0].frames == 40
        finally:
            writer.close()
            await writer.wait_closed()
    finally:
        server.close()
        await server.wait_closed()
