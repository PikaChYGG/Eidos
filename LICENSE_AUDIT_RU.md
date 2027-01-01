# Проверка лицензий Eidos 1.0.1

Технический обзор состава выпуска. Для распространения учитывайте условия
лицензий каждого компонента. Этот обзор не является юридическим заключением.

## Состав

- Код Eidos распространяется под GPL-3.0-only. Piper TTS и eSpeak NG
  имеют GPL-лицензии. Исходные архивы и уведомления включены.
- Голос Denis использует данные CC0. Для Dmitri базовый Hi-Fi TTS имеет
  CC BY 4.0, атрибуция указана в NOTICE и licenses/voices.
- Qt/PySide6 распространяются отдельными DLL. В комплекте есть исходники
  используемых модулей Qt и тексты LGPLv3/GPLv3. Сохраняйте возможность
  замены совместимых библиотек и уведомления.
- Лицензии Python, PyInstaller с исключением для загрузчика, Silero VAD,
  PortAudio и OpenBLAS добавлены в licenses/native. Лицензии Python-пакетов
  перечислены в licenses/python.
- Вместо стандартного Windows wheel CTranslate2 используется собственная
  CPU-сборка с Ruy, без Intel OpenMP, MKL и CUDA. Исходники и лицензии
  CTranslate2 и его зависимостей включены. Скрипт tools/build-ct2-windows.ps1
  фиксирует ревизию и проверяет зависимости DLL.
- Для распознавания микрофона используются массивы NumPy. При сборке
  tools/prepare-whisper-runtime.py заменяет чтение тестового WAV адаптером
  PCM, а PyAV исключается. В упакованном приложении нет FFmpeg, x264 и x265.
  В среде разработки PyAV может оставаться зависимостью faster-whisper.
- Спецификация исключает ASIO, GPU DLL и неиспользуемые языковые модели.

## Microsoft Visual C++ Runtime

В комплекте присутствуют библиотеки MSVC Runtime, поставляемые Python,
NumPy и PySide6. Microsoft указывает, что распространение отдельных
библиотек Runtime регулируется условиями лицензии Visual Studio и списком
REDIST. Проверьте применимость лицензии Visual Studio к распространителю
перед выпуском. На Windows 10 и 11 система использует системную UCRT.

Ссылки на условия и перечни файлов
- https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files
- https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment
- https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution
