"""Tests for the PCM adapter used in the Windows release."""
import io
import unittest
import wave
import numpy as np
from tools.whisper_pcm_audio import decode_audio, pad_or_trim


class PcmAdapterTests(unittest.TestCase):
    def test_pcm16_resampling(self):
        data = io.BytesIO()
        with wave.open(data, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(8000)
            wav.writeframes(np.full(800, 1000, dtype="<i2").tobytes())
        data.seek(0)
        audio = decode_audio(data, sampling_rate=16000)
        self.assertEqual(audio.shape, (1600,))
        self.assertEqual(audio.dtype, np.float32)

    def test_padding_and_trimming(self):
        a = np.array([[1, 2]], dtype=np.float32)
        np.testing.assert_array_equal(pad_or_trim(a, 4), [[1, 2, 0, 0]])
        np.testing.assert_array_equal(pad_or_trim(a, 1), [[1]])


if __name__ == "__main__":
    unittest.main()
