"""PCM WAV adapter for Eidos's faster-whisper build.

Eidos passes microphone arrays directly. This adapter also supports the PCM16
WAV files produced by Piper for the bundled recognition self-test.
"""
from fractions import Fraction
import wave
import numpy as np


def decode_audio(input_file, sampling_rate=16000, split_stereo=False):
    with wave.open(input_file, "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("Eidos supports uncompressed 16-bit PCM WAV files.")
        channels, rate = wav.getnchannels(), wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    audio = samples.astype(np.float32).reshape(-1, channels) / 32768.0
    if rate != sampling_rate:
        from scipy.signal import resample_poly
        ratio = Fraction(sampling_rate, rate)
        audio = resample_poly(audio, ratio.numerator, ratio.denominator, axis=0).astype(np.float32)
    if split_stereo:
        if channels != 2:
            raise ValueError("Stereo WAV required.")
        return audio[:, 0], audio[:, 1]
    return audio.mean(axis=1, dtype=np.float32)


def pad_or_trim(array, length=3000, *, axis=-1):
    if array.shape[axis] > length:
        array = np.take(array, np.arange(length), axis=axis)
    missing = length - array.shape[axis]
    if missing > 0:
        widths = [(0, 0)] * array.ndim
        widths[axis] = (0, missing)
        array = np.pad(array, widths)
    return array
