import unittest
from unittest.mock import patch
from threading import Event
import numpy as np
from audio_input import WakeWindow, BufferedMicrophone
from speech_state import generation, playback, speaking

class AudioTests(unittest.TestCase):
    def test_silence_is_not_transcribed(self):
        window=WakeWindow(window_blocks=4,hop_blocks=2,minimum_blocks=2)
        for _ in range(10):
            self.assertIsNone(window.push(np.zeros(4,dtype=np.float32)))
    def test_overlapping_windows(self):
        window=WakeWindow(window_blocks=4,hop_blocks=2,minimum_blocks=2)
        results=[]
        for i in range(1,7):
            result=window.push(np.full(4,i,dtype=np.float32))
            if result is not None: results.append(result)
        self.assertEqual(len(results),3)
        np.testing.assert_array_equal(results[1][-8:],results[2][:8])
        window.clear()
        self.assertIsNone(window.push(np.ones(4,dtype=np.float32)))
    def test_playback_epoch_and_capture_gate(self):
        with patch("audio_input.sd.InputStream"):
            mic=BufferedMicrophone(None,16000,0.25,Event())
            block=np.ones((4000,1),dtype=np.float32)
            before=generation()
            with playback():
                self.assertTrue(speaking.is_set())
                self.assertGreater(generation(),before)
                mic._callback(block,4000,None,None)
                self.assertTrue(mic.queue.empty())
            self.assertFalse(speaking.is_set())
            mic._callback(block,4000,None,None)
            data,_=mic.read(4000)
            np.testing.assert_array_equal(data,block)
    def test_capture_is_bounded(self):
        with patch("audio_input.sd.InputStream"):
            mic=BufferedMicrophone(None,16000,0.25,Event())
            block=np.zeros((4000,1),dtype=np.float32)
            for _ in range(60): mic._callback(block,4000,None,None)
            self.assertEqual(mic.queue.qsize(),48)
            self.assertEqual(mic.dropped,12)

if __name__ == "__main__":
    unittest.main()
