import struct
import unittest

from packages.contracts import AudioFrame, ContractError, ErrorCode
from services.backend.audio.adaptation import AudioFormatAdapter, adapt_audio_frame


def build_mono_pcm(sample_count: int) -> bytes:
    values = [(index % 30000) - 15000 for index in range(sample_count)]
    return b"".join(struct.pack("<h", value) for value in values)


def build_stereo_pcm(sample_count_per_channel: int) -> bytes:
    data = bytearray()
    for index in range(sample_count_per_channel):
        left = (index % 20000) - 10000
        right = 10000 - (index % 20000)
        data.extend(struct.pack("<h", left))
        data.extend(struct.pack("<h", right))
    return bytes(data)


class AudioFormatAdapterTests(unittest.TestCase):
    def test_resample_48k_to_16k_mono(self) -> None:
        source_samples = 4800  # 0.1 sec @ 48k
        source = build_mono_pcm(source_samples)
        adapter = AudioFormatAdapter(
            source_sample_rate=48000,
            source_channels=1,
            target_sample_rate=16000,
            target_channels=1,
        )

        output = adapter.adapt_pcm(source)

        expected_samples = 1600  # 0.1 sec @ 16k
        self.assertGreaterEqual(len(output), expected_samples * 2 - 4)
        self.assertLessEqual(len(output), expected_samples * 2 + 4)

    def test_convert_stereo_to_mono(self) -> None:
        source = build_stereo_pcm(200)
        adapter = AudioFormatAdapter(
            source_sample_rate=16000,
            source_channels=2,
            target_sample_rate=16000,
            target_channels=1,
        )

        output = adapter.adapt_pcm(source)

        self.assertEqual(len(output), len(source) // 2)

    def test_convert_mono_to_stereo(self) -> None:
        source = build_mono_pcm(200)
        adapter = AudioFormatAdapter(
            source_sample_rate=16000,
            source_channels=1,
            target_sample_rate=16000,
            target_channels=2,
        )

        output = adapter.adapt_pcm(source)

        self.assertEqual(len(output), len(source) * 2)

    def test_adapt_audio_frame_preserves_identity_fields(self) -> None:
        frame = AudioFrame(
            session_id="s-1",
            sequence_id=9,
            timestamp_ms=123456,
            sample_rate=44100,
            channels=1,
            pcm_bytes=build_mono_pcm(4410),
        )

        converted = adapt_audio_frame(frame, target_sample_rate=16000, target_channels=1)

        self.assertEqual(converted.session_id, frame.session_id)
        self.assertEqual(converted.sequence_id, frame.sequence_id)
        self.assertEqual(converted.timestamp_ms, frame.timestamp_ms)
        self.assertEqual(converted.sample_rate, 16000)
        self.assertEqual(converted.channels, 1)

    def test_invalid_target_format_raises_typed_error(self) -> None:
        with self.assertRaises(ContractError) as context:
            AudioFormatAdapter(
                source_sample_rate=16000,
                source_channels=1,
                target_sample_rate=32000,
                target_channels=1,
            )
        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

        with self.assertRaises(ContractError) as context_2:
            AudioFormatAdapter(
                source_sample_rate=16000,
                source_channels=1,
                target_sample_rate=16000,
                target_channels=3,
            )
        self.assertEqual(context_2.exception.code, ErrorCode.VALIDATION_FAILED)


if __name__ == "__main__":
    unittest.main()

