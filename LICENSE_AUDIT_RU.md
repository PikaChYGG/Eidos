# Проверка лицензий Eidos 1.0.0

Статус установщика — публикацию приостановить до решения вопросов ниже.
Это технический обзор компонентов, не юридическое заключение.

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

## Открытые вопросы
- Windows wheel CTranslate2 4.9.5 содержит libiomp5md.dll. SHA-256 совпадает
  с Intel OpenMP 2025.3.0.640. Intel Simplified Software License допускает
  распространение неизменённого бинарного файла с условиями, включая запрет
  обратного проектирования. Тексты и вложенные уведомления сохранены в
  licenses/native. Совместимость такого компонента с GPLv3 при данной связке
  требует отдельной оценки. Предпочтительный путь — собрать CPU-версию
  CTranslate2 без Intel OpenMP и MKL (OPENMP_RUNTIME=NONE, WITH_MKL=OFF),
  проверить зависимости и распознавание.
- PyAV содержит FFmpeg, x264 и x265. В рецепте PyAV есть патч ffmpeg.patch,
  который переносит x264/x265 в список version3. Проверить правомерность
  фактической комбинации и достаточность соответствующих исходников и патчей.
  Более простой вариант — минимальная сборка FFmpeg/PyAV без этих видеокодеков.
- Проверить условия распространения Microsoft Visual C++ runtime и всех
  вложенных библиотек FFmpeg, включая libgcc, libstdc++ и libwinpthread.
  Для Windows проверить полный список лицензий и уведомлений поставщиков.
- Ранее собранный установщик содержит лишние NVIDIA cuDNN, ASIO и модели
  других языков. Спецификация исключает их из последующих сборок. Старый
  установщик не предназначен для публикации. После решения открытых вопросов
  пересобрать, проверить на чистой Windows и обновить контрольные суммы.

## Источники
- https://docs.nvidia.com/deeplearning/cudnn/latest/reference/eula.html
- https://www.nuget.org/packages/intelopenmp.redist.win/2025.3.0.640
- https://github.com/OpenNMT/CTranslate2/blob/v4.9.5/docs/installation.md
- https://github.com/PyAV-Org/pyav-ffmpeg/tree/8.1.3-1
- https://doc.qt.io/qtforpython-6/licenses.html
- https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files
