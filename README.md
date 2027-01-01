# Eidos 1.0.0

Локальный голосовой помощник для Windows x64. Окно и значок в трее, голосовое
пробуждение «Эйдос» / «Эйд», синтез речи Piper, ответы через Ollama.

## Установка

Запустите Eidos-Setup-1.0.0-x64.exe. Мастер первого запуска поможет проверить
Ollama и скачать выбранную модель. Ollama устанавливается отдельно:
https://ollama.com/download/windows . Для голоса требуется микрофон и загрузка
Whisper Small с согласия пользователя. Подробнее в INSTALL_RU.txt.

Данные приложения находятся в %LOCALAPPDATA%\Eidos. Онлайн-поиск и управление
компьютером могут обращаться к внешним сервисам или выполнять действия по запросу.
Проверяйте предлагаемые действия и не давайте помощнику доступ к секретным файлам.

## Сборка

Нужны Windows x64, Python 3.11 x64 и Inno Setup 6.
Создайте окружение .venv и установите зависимости:

    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-windows.txt -c constraints-windows.txt
    powershell -ExecutionPolicy Bypass -File .\build_release.ps1

Если Inno Setup установлен в другом месте, передайте путь к ISCC.exe параметром
-InnoCompiler. Результаты находятся в release_artifacts. Для запуска из исходников
используйте python launcher.py --show. Для автономной проверки сборки используйте
Eidos.exe --self-test. Отчёт сохраняется в %LOCALAPPDATA%\Eidos\logs.

## Лицензии

Код Eidos распространяется под GNU GPL версии 3. См. LICENSE и NOTICE.
Лицензии зависимостей находятся в licenses, исходники ряда компонентов с copyleft
в third_party_sources. Перед публикацией проверьте лицензии всех бинарных
компонентов, включая библиотеки внутри Python wheels. Сборка не подписана
сертификатом Windows. Для широкого распространения рекомендуется подпись.

## Статус выпуска

Перед распространением установщика изучите [проверку лицензий](LICENSE_AUDIT_RU.md). Текущий бинарный комплект требует дополнительной проверки зависимостей.

## CPU-распознавание

Для выпуска нужен CPU-only CTranslate2 с Ruy, без Intel OpenMP. Официальный
wheel из PyPI содержит Intel OpenMP. Соберите нужный wheel командой
`tools/build-ct2-windows.ps1 -OutputDir vendor_wheels` в среде Windows x64
с CMake, Visual Studio C++ и Python 3.11 либо скачайте артефакт workflow
Build CTranslate2 CPU wheel. Затем передайте путь параметром
`build_release.ps1 -Ct2Wheel <путь-к-wheel>`. Скрипт проверяет зависимости DLL
и использует этот wheel только для сборки приложения.
