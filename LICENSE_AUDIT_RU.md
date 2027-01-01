# Проверка лицензий Eidos 1.0.0

Статус установщика — требуется завершить проверку FFmpeg и условий
распространения системных библиотек. Это технический обзор, не юридическое
заключение.

## Проверено
- Код Eidos распространяется под GPL-3.0-only. Piper TTS и eSpeak NG
  имеют GPL-лицензии. Исходные архивы и уведомления включены.
- Голоса Dmitri и Denis сверены с карточками Piper. Denis обучен на цепочке
  CC0. Для Dmitri базовый Hi-Fi TTS имеет CC BY 4.0, указана атрибуция в NOTICE.
  См. licenses/voices и https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md .
- Qt/PySide6 распространяются отдельными DLL. В комплекте есть исходники
  используемых модулей Qt, тексты LGPLv3/GPLv3. Сохраняйте возможность замены
  совместимых библиотек и уведомления.
- Лицензии Python, PyInstaller с исключением для загрузчика, Silero VAD,
  PortAudio и OpenBLAS добавлены в licenses/native. Лицензии Python-пакетов
  перечислены в licenses/python.
- Вместо стандартного Windows wheel CTranslate2 используется собственная
  CPU-сборка с Ruy, без Intel OpenMP, MKL и CUDA. Исходники и лицензии
  CTranslate2 и его зависимостей включены. Скрипт tools/build-ct2-windows.ps1
  фиксирует ревизию и проверяет зависимости DLL. Сборка прошла проверку
  int8 и распознавание в упакованном Eidos.
- В спецификации исключены ASIO, GPU DLL и неиспользуемые языковые модели.

## Открытые вопросы
- PyAV содержит FFmpeg, x264 и x265. В рецепте PyAV есть патч ffmpeg.patch,
  который переносит x264/x265 в список version3. FFmpeg указывает, что
  использование GPL-компонентов меняет условия распространения. Проверить
  классификацию фактической комбинации и достаточность соответствующих
  исходников и патчей. Более простой вариант — минимальная сборка
  FFmpeg/PyAV без этих видеокодеков.
- Проверить условия распространения Microsoft Visual C++ runtime и всех
  вложенных библиотек FFmpeg, включая libgcc, libstdc++ и libwinpthread.
- Старые установщики со стандартным CTranslate2 содержат Intel OpenMP.
  Не публиковать их. Для новой сборки передавайте проверенный CPU wheel
  параметром -Ct2Wheel. После решения открытых вопросов проверить установку
  и распознавание на чистой Windows и обновить контрольные суммы.

## Источники
- https://ffmpeg.org/legal.html
- https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.3-1
- https://github.com/OpenNMT/CTranslate2/tree/v4.9.5
- https://doc.qt.io/qtforpython-6/licenses.html
- https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files
