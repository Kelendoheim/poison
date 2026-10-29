"""Firefox native framing tests use only in-memory binary streams."""

import io
import struct

import pytest

from poison.native.framing import MAX_MESSAGE_BYTES, FrameError, read_message, write_message


def frame(payload: bytes) -> bytes:
    return struct.pack("=I", len(payload)) + payload


def test_empty_eof_is_normal():
    assert read_message(io.BytesIO()) is None


def test_read_back_to_back_frames_without_consuming_the_next():
    stream = io.BytesIO(frame(b'{"first":1}') + frame('{"second":"雪"}'.encode()))
    assert read_message(stream) == {"first": 1}
    assert read_message(stream) == {"second": "雪"}
    assert read_message(stream) is None


class ShortReader(io.BytesIO):
    def read(self, size: int | None = -1):
        assert size is not None and size > 0
        return super().read(min(size, 1))


def test_short_reads_reassemble_header_and_payload():
    assert read_message(ShortReader(frame(b'{"message":"hello"}'))) == {"message": "hello"}


@pytest.mark.parametrize("data", [b"x", b"xx", b"xxx", struct.pack("=I", 2), frame(b"{}")[:-1]])
def test_truncated_frames_raise_frame_error(data):
    with pytest.raises(FrameError, match="truncated"):
        read_message(ShortReader(data))


@pytest.mark.parametrize("size", [0, 65537, 2**32 - 1])
def test_invalid_sizes_are_rejected_before_payload_read(size):
    class HeaderOnly(io.BytesIO):
        def read(self, size: int | None = -1):
            assert self.tell() < 4, "must not attempt a payload read"
            return super().read(size)

    with pytest.raises(FrameError):
        read_message(HeaderOnly(struct.pack("=I", size)))


@pytest.mark.parametrize("payload", [b'{"secret":}', b"{} {}", b'{"secret":"\xff"}'])
def test_invalid_json_or_utf8_is_sanitized(payload):
    with pytest.raises(FrameError) as caught:
        read_message(io.BytesIO(frame(payload)))
    assert "secret" not in str(caught.value)
    assert caught.value.__suppress_context__


@pytest.mark.parametrize("payload", [b"[]", b"null", b"true", b"1", b'"text"'])
def test_message_must_be_a_json_object(payload):
    with pytest.raises(FrameError):
        read_message(io.BytesIO(frame(payload)))


@pytest.mark.parametrize(
    "payload",
    [
        b'{"secret":1,"secret":2}',
        b'{"nested":{"secret":1,"secret":2}}',
        b'{"array":[{"secret":1,"secret":2}]}',
        b'{"a":1,"\\u0061":2}',
    ],
)
def test_duplicate_keys_are_rejected_at_every_depth(payload):
    with pytest.raises(FrameError) as caught:
        read_message(io.BytesIO(frame(payload)))
    assert "secret" not in str(caught.value)


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e9999", "-1e9999"])
def test_nonfinite_numbers_are_rejected_in_nested_values(number):
    payload = ('{"values":[{"number":' + number + "}]}").encode()
    with pytest.raises(FrameError):
        read_message(io.BytesIO(frame(payload)))


def test_decode_recursion_error_is_sanitized(monkeypatch):
    # Python 3.14's C decoder no longer hits the Python recursion limit here.
    # Exercise the decoder failure contract independently of interpreter depth.
    def recursive_decoder(*args, **kwargs):
        raise RecursionError("secret decoder detail")

    monkeypatch.setattr("poison.native.framing.json.loads", recursive_decoder)
    payload = b'{"secret":[]}'
    with pytest.raises(FrameError) as caught:
        read_message(io.BytesIO(frame(payload)))
    assert "secret" not in str(caught.value)
    assert caught.value.__suppress_context__


class CountingWriter(io.BytesIO):
    def __init__(self):
        super().__init__()
        self.flushes = 0

    def flush(self):
        self.flushes += 1
        super().flush()


def test_write_message_emits_native_length_utf8_json_and_flushes_once():
    stream = CountingWriter()
    message = {"message": "雪🌍", "number": 1.25, "boolean": True, "empty": None}
    assert write_message(stream, message) is None
    output = stream.getvalue()
    size = struct.unpack("=I", output[:4])[0]
    assert size == len(output[4:])
    assert output[4:].decode("utf-8")
    assert read_message(io.BytesIO(output)) == message
    assert stream.flushes == 1


def test_short_writes_complete_before_the_single_flush():
    class ShortWriter(CountingWriter):
        def write(self, data):
            return super().write(data[:1])

        def flush(self):
            assert read_message(io.BytesIO(self.getvalue())) == {"hello": "world"}
            super().flush()

    stream = ShortWriter()
    write_message(stream, {"hello": "world"})
    assert stream.flushes == 1


@pytest.mark.parametrize("written", [0, None, -1, 1000000])
def test_nonprogress_or_invalid_write_counts_fail_without_flushing(written):
    class InvalidWriter(CountingWriter):
        def __init__(self):
            super().__init__()
            self.calls = 0

        def write(self, data):
            self.calls += 1
            assert self.calls == 1, "must not loop on an invalid write count"
            return written

    stream = InvalidWriter()
    with pytest.raises(OSError):
        write_message(stream, {})
    assert stream.flushes == 0


@pytest.mark.parametrize("message", [[], None, 1, "text"])
def test_outgoing_message_must_be_an_object_without_writing(message):
    stream = CountingWriter()
    with pytest.raises(FrameError):
        write_message(stream, message)
    assert stream.getvalue() == b""
    assert stream.flushes == 0


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_outgoing_nonfinite_numbers_fail_before_writing(value):
    stream = CountingWriter()
    with pytest.raises(FrameError):
        write_message(stream, {"secret": [value]})
    assert stream.getvalue() == b""
    assert stream.flushes == 0


@pytest.mark.parametrize("value", [object(), {1, 2}, b"secret"])
def test_outgoing_unserializable_values_fail_without_partial_frame(value):
    stream = CountingWriter()
    with pytest.raises(FrameError) as caught:
        write_message(stream, {"valid": 1, "secret": value})
    assert "secret" not in str(caught.value)
    assert caught.value.__suppress_context__
    assert stream.getvalue() == b""
    assert stream.flushes == 0


def test_outgoing_recursion_failure_is_sanitized_before_writing(monkeypatch):
    def recursive_encoder(*args, **kwargs):
        raise RecursionError("secret encoder detail")

    monkeypatch.setattr("poison.native.framing.json.dumps", recursive_encoder)
    stream = CountingWriter()
    with pytest.raises(FrameError) as caught:
        write_message(stream, {})
    assert "secret" not in str(caught.value)
    assert stream.getvalue() == b""
    assert stream.flushes == 0


@pytest.mark.parametrize("text", ["x" * 65536, "雪" * 22000])
def test_outgoing_oversize_uses_encoded_byte_length_without_writing(text):
    stream = CountingWriter()
    with pytest.raises(FrameError):
        write_message(stream, {"text": text})
    assert stream.getvalue() == b""
    assert stream.flushes == 0


def test_limit_is_exactly_64_kib_and_is_inclusive():
    assert MAX_MESSAGE_BYTES == 65536
    payload = b'{"text":"' + b"x" * (MAX_MESSAGE_BYTES - len(b'{"text":""}')) + b'"}'
    message = read_message(io.BytesIO(frame(payload)))
    assert message == {"text": "x" * (MAX_MESSAGE_BYTES - len(b'{"text":""}'))}
    # Compute padding against the encoder's actual JSON representation.
    stream = CountingWriter()
    write_message(stream, {"text": ""})
    overhead = len(stream.getvalue()) - 4
    stream = CountingWriter()
    write_message(stream, {"text": "x" * (MAX_MESSAGE_BYTES - overhead)})
    assert struct.unpack("=I", stream.getvalue()[:4])[0] == MAX_MESSAGE_BYTES
    assert len(stream.getvalue()) == MAX_MESSAGE_BYTES + 4


def test_write_header_counts_utf8_bytes_not_characters():
    stream = CountingWriter()
    write_message(stream, {"text": "雪🌍"})
    output = stream.getvalue()
    assert "雪🌍" in output[4:].decode("utf-8")
    assert struct.unpack("=I", output[:4])[0] == len(output[4:])
    assert len(output[4:]) > len(output[4:].decode("utf-8"))


def test_writing_back_to_back_frames_round_trips():
    stream = CountingWriter()
    write_message(stream, {"first": 1})
    write_message(stream, {"second": 2})
    stream.seek(0)
    assert read_message(stream) == {"first": 1}
    assert read_message(stream) == {"second": 2}
    assert read_message(stream) is None
    assert stream.flushes == 2


@pytest.mark.parametrize("phase", ["header", "payload", "write", "flush"])
def test_io_errors_propagate_unchanged(phase):
    error = BrokenPipeError("broken test stream")

    class BrokenStream(CountingWriter):
        def read(self, size: int | None = -1):
            if phase == "header" or self.tell() >= 4:
                raise error
            return super().read(size)

        def write(self, data):
            if phase == "write":
                raise error
            return super().write(data)

        def flush(self):
            if phase == "flush":
                raise error
            super().flush()

    stream = BrokenStream()
    if phase in ("header", "payload"):
        io.BytesIO.write(stream, frame(b"{}"))
        stream.seek(0)
    with pytest.raises(OSError) as caught:
        if phase in ("header", "payload"):
            read_message(stream)
        else:
            write_message(stream, {})
    assert caught.value is error


def test_broken_pipe_after_a_short_write_does_not_flush():
    error = BrokenPipeError("broken test stream")

    class BreakAfterFirstByte(CountingWriter):
        def write(self, data):
            if self.tell():
                raise error
            return super().write(data[:1])

    stream = BreakAfterFirstByte()
    with pytest.raises(BrokenPipeError) as caught:
        write_message(stream, {})
    assert caught.value is error
    assert len(stream.getvalue()) == 1
    assert stream.flushes == 0


def test_valid_nested_objects_arrays_and_finite_numbers_are_preserved():
    payload = b'{"a":[{"same":1},{"same":2}],"b":1.25,"c":-2e4,"d":true,"e":null}'
    assert read_message(ShortReader(frame(payload))) == {
        "a": [{"same": 1}, {"same": 2}],
        "b": 1.25,
        "c": -20000.0,
        "d": True,
        "e": None,
    }


@pytest.mark.parametrize("kind", ["cycle", "surrogate"])
def test_outgoing_cyclic_or_invalid_unicode_data_leaves_stream_untouched(kind):
    message: dict[str, object] = {"secret": "\ud800"}
    if kind == "cycle":
        message["secret"] = message
    stream = CountingWriter()
    with pytest.raises(FrameError) as caught:
        write_message(stream, message)
    assert "secret" not in str(caught.value)
    assert stream.getvalue() == b""
    assert stream.flushes == 0
