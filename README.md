<a id="rmcard205-160-web-ui-fix-web-login-repair"></a>

# CyberPower RMCARD205 · Web login fix for 1.6.0

[English](#english) · [Русский](#русский)

## English

This offline patch fixes the HTTP headers of three scripts the login page needs.

**Tested on one RMCARD205(RU).** The package covers RMCARD205/305, but the
RMCARD305 has not been tested here. The patch changes only HTTP response
headers and does not touch HTTPS/TLS; on the tested card HTTPS worked after it
was enabled in **System → Web service**.

[Build](#usage) · [Verify](#verification) · [Install](#install-on-the-card) · [Roll back](#rollback)

### Problem

On the affected card, `/login.html` loads, but three JavaScript requests fail.
Chrome reports `net::ERR_EMPTY_RESPONSE`; curl reports `Empty reply from server`.
The other two scripts, `nacl.js` and `nacl-util.js`, load normally. Without
`crypto.js`, the form cannot call `encryptPayload(payload, pubKey)` to sign in.

### Root cause

All three scripts are present and indexed. Of the 108 HTTP responses stored in
`cpsrm2scdata_160.bin`, 105 use CRLF line endings. Only the three below use
bare LF for the status line, headers and final blank line.

Node.js 24.22.2 rejects those bytes with `HPE_CR_EXPECTED` in an offline test.
That is the Node parser's error, not a diagnostic from the card.

### Solution

[build.py](build.py) replaces each 82-byte header block in place. To fit the
four extra CR bytes, it shortens `Cache-Control` from `Public,max-age=3600` to
`public,no-cache`. Caches must now revalidate before reuse. The JavaScript
bodies, their offsets and the firmware image stay unchanged.

| Request | Header offset in data image | Body (bytes) |
| --- | ---: | ---: |
| `/js/sjcl.js` | `0x1A182` | 25,378 |
| `/js/shs256.js` | `0x204F7` | 9,042 |
| `/js/crypto.js` | `0x2289C` | 1,949 |

The script also updates the decoded payload sum `[0x000, 0x008)` and header
MD5 `[0x596, 0x5A6)`. Offsets start at zero; end offsets are exclusive.
**218 bytes differ**: 66 in each header, 4 in the sum and 16 in the MD5.

### Usage

Use **Python 3.6+** (standard library with zlib and MD5) and your own copy of
CyberPower's 1.6.0 ZIP. The archive name can vary, e.g. `cpsrm2scfw_1.6.0.zip`.
The script checks the size and SHA-256 of both images under `cpsrm2scfw_160/`,
not the ZIP's name or hash. The expected hashes are in [build.py](build.py).

Run from the repository directory. Adjust the path once and use the same shell
for the verification steps:

```sh
archive="$HOME/Downloads/CyberPower_RMCARD205-305_v1.6.0.zip"
python3 build.py "$archive" --build
```

The script creates **`cpsrm2scdata_160.bin` next to `build.py`**. If it already
exists, the script only verifies it, even with `--build`. Keep the originals
in a separate directory: the patched file has the same name.

### Verification

Without `--build`, the script rebuilds in memory and compares every byte with
the existing file. The last three lines should match:

```sh
python3 build.py "$archive"
```

```text
OK 1714071 bytes; changed=218
sum=0xa07bd59 header=0607070607090604 md5=d9945945e48a1660f85d4bc5a288f395
sha256=b37f5c0377e713154b46a1e9178d04133d1ebb3cdbe7b8207fd4d3a9ef288d9f
```

`sum` adds up all bytes in the file. `header` shows the last eight decimal
digits of the decoded payload sum, stored as one byte per digit.

**Optional HTTP test:** use `unzip` and Node.js 18.16.0+ (no npm packages).
[test_http.cjs](test_http.cjs) parses five responses in memory, without
contacting the card.

```sh
unzip -p "$archive" cpsrm2scfw_160/cpsrm2scdata_160.bin > orig_data.bin
node test_http.cjs orig_data.bin cpsrm2scdata_160.bin
```

Node.js 24.22.2 output (18.16.0 reports `HPE_INVALID_HEADER_TOKEN` instead):

```text
nacl 200 => 200, identical body: 18458
nacl-util 200 => 200, identical body: 1341
sjcl HPE_CR_EXPECTED => 200, identical body: 25378
shs256 HPE_CR_EXPECTED => 200, identical body: 9042
crypto HPE_CR_EXPECTED => 200, identical body: 1949
```

### Install on the card

**Do not flash if verification fails.** Keep the original ZIP and confirm you
have a working way to restore both files before starting.

1. Extract the official ZIP separately. Pair the **original**
   `cpsrm2scfw_160.bin` with the **patched** `cpsrm2scdata_160.bin`.
2. If the update screen is accessible, select both files together. If login
   is blocked and SSH is already enabled, follow `cpsrm2scfw_160/FW_upgrade_note.txt`
   in the ZIP for SCP. It recommends **data first, then firmware**, one file
   per transfer. Let the card finish each reboot.
3. After restart, reload the login page without cache. In the browser's
   Network tab, check that all three scripts return **200** with
   `Content-Type: text/javascript`. Then test sign-in over a trusted connection.

### Rollback

Repeat the update with **both original files** from the same ZIP. Do not use
the identically named data image beside `build.py`.

### Limitations

The patch targets only the two exact input images. On the tested card, all
three scripts returned 200 after installation. The patch does not touch
HTTPS/TLS settings or certificates: if HTTPS does not connect after the update,
check **System → Web service** (Enable HTTPS; the default certificate can be
renewed there, with the SAN IP field set to the card's address). The offline
checks do not test the card or login.

### Disclaimer

This is an independent, experimental patch, not a CyberPower release. No
vendor endorsement or support is implied. Flashing can leave the card
unusable. Use only on equipment you are authorized to maintain, at your own risk.

### License

The [MIT License](LICENSE) covers the scripts and documentation only.
No firmware is distributed here. Rights to the firmware and bundled components
remain with their respective owners.

---

## Русский

Офлайн-патч исправляет HTTP-заголовки трёх скриптов, без которых не работает вход.

**Проверено на одной RMCARD205(RU).** Архив предназначен для RMCARD205/305,
но на RMCARD305 патч не проверяли. Патч меняет только HTTP-заголовки ответов
и не трогает HTTPS/TLS; на проверенной карте HTTPS заработал после включения
в **Система → Веб-сервис**.

[Сборка](#применение) · [Проверка](#проверка) · [Установка](#установка-на-карту) · [Откат](#откат)

### Проблема

На проверенной карте открывается `/login.html`, но три скрипта не загружаются.
Chrome показывает `net::ERR_EMPTY_RESPONSE`, curl сообщает `Empty reply from server`.
Два других скрипта, `nacl.js` и `nacl-util.js`, загружаются нормально.
Без `crypto.js` форма не может вызвать `encryptPayload(payload, pubKey)` для входа.

### Причина

Все три скрипта есть в образе, и в индексе они указаны верно. Из 108 HTTP-ответов
в `cpsrm2scdata_160.bin` у 105 строки заканчиваются на CRLF. Только у трёх
ответов из таблицы ниже в конце строки статуса, заголовков и завершающей
пустой строки стоит одиночный LF.

В офлайн-тесте Node.js 24.22.2 отклоняет эти ответы с ошибкой `HPE_CR_EXPECTED`.
Этот код выдаёт парсер Node.js, а не сама карта.

### Решение

[build.py](build.py) заменяет каждый блок заголовков на месте. Чтобы добавить
четыре байта CR и сохранить длину блока в 82 байта, скрипт меняет значение
`Cache-Control` с `Public,max-age=3600` на `public,no-cache`. Теперь браузер
должен проверить актуальность ответа, прежде чем взять его из кеша.
Код скриптов, их смещения и образ прошивки не меняются.

| Запрос | Смещение заголовка в образе данных | Тело ответа, байт |
| --- | ---: | ---: |
| `/js/sjcl.js` | `0x1A182` | 25 378 |
| `/js/shs256.js` | `0x204F7` | 9 042 |
| `/js/crypto.js` | `0x2289C` | 1 949 |

Скрипт также пересчитывает сумму байтов декодированных данных `[0x000, 0x008)`
и MD5 заголовка образа `[0x596, 0x5A6)`. Смещения отсчитываются от нуля,
правая граница не входит в диапазон. **Меняются 218 байт**: по 66 в каждом
блоке заголовков, 4 в поле суммы и 16 в MD5.

### Применение

Понадобятся **Python 3.6+** (стандартная библиотека с zlib и MD5) и официальный
ZIP-архив CyberPower 1.6.0. Имя архива может отличаться, например
`cpsrm2scfw_1.6.0.zip`. Скрипт проверяет размер и SHA-256 обоих образов внутри
`cpsrm2scfw_160/`, а не имя или хеш архива. Эталонные хеши указаны в [build.py](build.py).

В каталоге репозитория укажите путь к архиву. Команды проверки запускайте
в том же сеансе терминала:

```sh
archive="$HOME/Downloads/CyberPower_RMCARD205-305_v1.6.0.zip"
python3 build.py "$archive" --build
```

Скрипт создаёт **`cpsrm2scdata_160.bin` рядом с `build.py`**. Если файл уже
есть, скрипт только проверит его, даже с `--build`. Храните оригиналы
в отдельном каталоге: имя исправленного файла совпадает с исходным.

### Проверка

Без `--build` скрипт собирает образ в памяти и побайтно сравнивает его
с готовым файлом. Последние три строки должны совпасть с образцом:

```sh
python3 build.py "$archive"
```

```text
OK 1714071 bytes; changed=218
sum=0xa07bd59 header=0607070607090604 md5=d9945945e48a1660f85d4bc5a288f395
sha256=b37f5c0377e713154b46a1e9178d04133d1ebb3cdbe7b8207fd4d3a9ef288d9f
```

`sum` показывает сумму всех байтов файла. В поле `header` записаны последние
восемь десятичных цифр суммы декодированных данных, по одному байту на цифру.

**Дополнительная проверка HTTP:** нужны `unzip` и Node.js 18.16.0+ без пакетов npm.
[test_http.cjs](test_http.cjs) разбирает пять ответов в памяти, не обращаясь к карте.

```sh
unzip -p "$archive" cpsrm2scfw_160/cpsrm2scdata_160.bin > orig_data.bin
node test_http.cjs orig_data.bin cpsrm2scdata_160.bin
```

Вывод Node.js 24.22.2 (в 18.16.0 вместо `HPE_CR_EXPECTED` будет `HPE_INVALID_HEADER_TOKEN`):

```text
nacl 200 => 200, identical body: 18458
nacl-util 200 => 200, identical body: 1341
sjcl HPE_CR_EXPECTED => 200, identical body: 25378
shs256 HPE_CR_EXPECTED => 200, identical body: 9042
crypto HPE_CR_EXPECTED => 200, identical body: 1949
```

### Установка на карту

**Если проверка не прошла, не загружайте файлы на карту.** Сохраните исходный
архив и заранее убедитесь, что сможете восстановить оба файла.

1. Распакуйте официальный архив отдельно. Возьмите **оригинальный**
   `cpsrm2scfw_160.bin` и **исправленный** `cpsrm2scdata_160.bin`.
2. Если доступна страница обновления, выберите оба файла сразу. Если войти
   не удаётся, а SSH уже включён, следуйте инструкции по SCP из файла
   `cpsrm2scfw_160/FW_upgrade_note.txt` в архиве. В ней рекомендуют передавать
   файлы по одному: **сначала data, затем fw**. Каждый раз дожидайтесь
   окончания перезагрузки карты.
3. После перезагрузки откройте страницу входа без кеша. На вкладке «Сеть»
   в браузере убедитесь, что все три скрипта возвращают **200** и
   `Content-Type: text/javascript`. Затем проверьте вход по доверенному соединению.

### Откат

Повторите обновление с **обоими исходными файлами** из того же архива.
Не берите одноимённый образ данных из каталога с `build.py`.

### Ограничения

Патч рассчитан только на два образа с указанными в скрипте хешами. После
установки проверенная карта отдавала все три скрипта с кодом 200. Патч не
меняет настройки и сертификаты HTTPS/TLS: если после обновления HTTPS не
подключается, проверьте **Система → Веб-сервис** (включить HTTPS; там же можно
перевыпустить сертификат по умолчанию, указав SAN IP с адресом карты).
Офлайн-тесты не проверяют работу карты или вход в веб-интерфейс.

### Дисклеймер

Это независимый экспериментальный патч, а не релиз CyberPower. Проект не
заявляет об одобрении или поддержке со стороны производителя. После прошивки
карта может перестать работать. Применяйте патч на свой риск и только на
оборудовании, которое вы вправе обслуживать.

### Лицензия

[Лицензия MIT](LICENSE) распространяется только на скрипты и документацию.
В репозитории нет прошивки. Права на неё и входящие в неё компоненты остаются
у соответствующих правообладателей.
