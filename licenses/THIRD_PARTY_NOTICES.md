# Third-party notices

Eidos uses dynamically loaded Qt libraries from PySide6 6.12.1. The Qt and
PySide sources are in third_party_sources. Qt library DLLs remain separate in
the installed _internal folder and can be replaced with compatible builds.
See licenses/native and the Qt source archives for license texts.

Piper TTS 1.9.2 and eSpeak NG are GPL components. Their source archives are
included in third_party_sources. See NOTICE for voice attribution and
licenses/voices for the original model cards.

PyAV 18.1.1 uses FFmpeg 8.1.3. The Windows wheel contains shared libraries.
The matching upstream FFmpeg source, PyAV source, and PyAV's vendor build
recipes and patches (tag 8.1.3-1) are in third_party_sources. The vendor recipe
identifies x264 and x265 source versions. Those sources are included too.
See https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.3-1 and
https://github.com/PyAV-Org/PyAV/tree/v18.1.1 . Other codec libraries and their
licenses are identified by the vendor recipe and their respective projects.

Python package license files are in licenses/python. The installed package
versions and upstream URLs are recorded in licenses/runtime-manifest.json.
The license texts in those packages govern their respective components.

## Additional binary notices

Eidos release builds use CTranslate2 4.9.5 with Ruy, without Intel OpenMP,
MKL or CUDA. The build script and source archives are included. CTranslate2,
Ruy, cpuinfo, cpu_features and spdlog retain their respective licenses.
Intel notices in licenses/native document the earlier stock wheel audit;
the Intel runtime is not included in the CPU build. See LICENSE_AUDIT_RU.md.

The standard PortAudio build is used. ASIO and unused Piper language models
are excluded from the build specification. Silero VAD is distributed under
the MIT license. The respective license texts are in licenses/native.

Python and PyInstaller license texts, including the PyInstaller bootloader
exception, are in licenses/native. Microsoft runtime redistribution is subject
to Microsoft's applicable redistribution terms.
