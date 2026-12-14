# RMCARD205 1.6.0 web UI fix (Web login repair)

**EN** | [Русский](#русский)

## Problem

CyberPower RMCARD205 / RMCARD305 firmware **1.6.0** (`cpsrm2scfw_1.6.0.zip`) ships a broken web login page on the RMCARD205(RU) build.

The login page `/login.html` references three scripts:

- `js/sjcl.js`
- `js/shs256.js`
- `js/crypto.js`

The card does **not** serve them: each request is answered with an empty reply
(`net::ERR_EMPTY_RESPONSE` in Chrome, `curl` gets "Empty reply from server"),
while `js/nacl.js` and `js/nacl-util.js` load fine. Without `crypto.js` the login
form cannot call `encryptPayload(payload, pubKey)` (the X25519 + AES-GCM
encryption of the credentials), so logging in to the web UI is impossible.

## Root cause

The three scripts are present in the data image `cpsrm2scdata_160.bin` and are
correctly indexed. Only for these three URLs out of 108 embedded HTTP responses
the stored header lines end with a bare `LF` instead of `CRLF`, and the header
block ends with `\n\n` instead of `\r\n\r\n`:

```
HTTP/1.1 200 OK\nContent-Type: text/javascript\nCache-Control: Public,max-age=3600\n\n
```

Strict HTTP parsers reject this (`HPE_CR_EXPECTED: Missing expected CR after
response line`), and the card closes the connection before sending a response.
The fix rewrites exactly these three 82-byte header blocks to valid `CRLF`
headers, keeping sizes, offsets, bodies and the rest of the image untouched:

```
HTTP/1.1 200 OK\r\nContent-Type: text/javascript\r\nCache-Control: public,no-cache\r\n\r\n
```

Then the header checksum (payload sum and header MD5, see `build.py`) is
recomputed.

> Note: the patch fixes the web login only. It does **not** repair HTTPS/TLS
> (on the tested unit the port 443 handshake failed independently).

## Usage

You need your own copy of the official package
`cpsrm2scfw_1.6.0.zip` from CyberPower (Software → Firmware → RMCARD205/305).
The script verifies the SHA-256 of both official images first, so a wrong or
different build is rejected.

```sh
python3 build.py /path/to/cpsrm2scfw_1.6.0.zip --build
```

This creates `cpsrm2scdata_160.bin` (patched) next to the script. `build.py`
without `--build` re-verifies an existing file against a deterministic rebuild.

Optional offline test (Node.js ≥ 18): feed the embedded responses through a
memory stream and compare:

```sh
unzip -p cpsrm2scfw_1.6.0.zip cpsrm2scfw_160/cpsrm2scdata_160.bin > orig_data.bin
node test_http.cjs orig_data.bin cpsrm2scdata_160.bin
# nacl CRLF => 200 identical body
# nacl-util CRLF => 200 identical body
# sjcl LF => 200 identical body: 25378
# shs256 LF => 200 identical body: 9042
# crypto LF => 200 identical body: 1949
```

### Install on the card

Use the **identical** 1.6.0 firmware and patched data file together:

- Web UI: System → About → Firmware update: select
  `cpsrm2scfw_160.bin` (official) and `cpsrm2scdata_160.bin` (patched).
- REST API (1.6.0): `POST /api/system/firmware/upload`, `multipart/form-data`,
  field `file` **twice** — firmware and data in one request:

```sh
curl -k -H "Authorization: Bearer <token>" \
  -F "file=@cpsrm2scfw_160.bin" \
  -F "file=@cpsrm2scdata_160.bin" \
  https://<card-ip>/api/system/firmware/upload
```

The card reboots (~60 s). Check that `https://<card-ip>/js/crypto.js` returns
200 with `text/javascript`, then log in. Rollback: flash the original
`cpsrm2scdata_160.bin` the same way.

## Disclaimer

Unofficial, experimental patch. It is not supported or approved by CyberPower.
Only for the exact 1.6.0 package (SHA-256 checked by the script). Flash at your
own risk and keep a copy of the original archive. No firmware binaries are
distributed here — the repository contains only scripts and documentation; the
firmware remains the property of CyberPower Systems.

License: MIT (see `LICENSE`) for the scripts and this document.

---

## Русский

### Проблема

В прошивке CyberPower RMCARD205 / RMCARD305 **1.6.0**
(`cpsrm2scfw_1.6.0.zip`, сборка RMCARD205(RU)) сломана страница входа в
веб-интерфейс. `/login.html` ссылается на три скрипта:

- `js/sjcl.js`
- `js/shs256.js`
- `js/crypto.js`

Карта их не отдаёт: на каждый запрос приходит пустой ответ
(`net::ERR_EMPTY_RESPONSE` в Chrome, «Empty reply from server» в curl), тогда
как `js/nacl.js` и `js/nacl-util.js` загружаются нормально. Без `crypto.js`
форма не может вызвать `encryptPayload(payload, pubKey)` (X25519 + AES-GCM для
шифрования учётных данных) — вход невозможен.

### Причина

Все три скрипта есть в образе данных `cpsrm2scdata_160.bin` и верно
проиндексированы. Но ровно у этих трёх URL из 108 встроенных HTTP-ответов
строки заголовков оканчиваются одиночным `LF` вместо `CRLF`, и блок заголовков
заканчивается `\n\n` вместо `\r\n\r\n`:

```
HTTP/1.1 200 OK\nContent-Type: text/javascript\nCache-Control: Public,max-age=3600\n\n
```

Строгий HTTP-парсер на этом падает (`HPE_CR_EXPECTED`), а карта обрывает
соединение, не отправив ответ. Патч переписывает ровно эти три блока
заголовков по 82 байта в корректный `CRLF`, сохраняя размеры, смещения, тела
и остальной образ:

```
HTTP/1.1 200 OK\r\nContent-Type: text/javascript\r\nCache-Control: public,no-cache\r\n\r\n
```

Затем пересчитываются контрольные суммы заголовка (сумма нагрузки и MD5
заголовка — см. `build.py`).

> Патч лечит только вход. HTTPS/TLS он **не** чинит: на проверенном
> экземпляре рукопожатие на порту 443 не работало и до патча.

### Применение

Нужен собственный официальный архив `cpsrm2scfw_1.6.0.zip` с сайта CyberPower
(Software → Firmware → RMCARD205/305). Скрипт сверяет SHA-256 обоих образов,
поэтому чужую версию не пропустит.

```sh
python3 build.py /путь/к/cpsrm2scfw_1.6.0.zip --build
```

Результат — пропатченный `cpsrm2scdata_160.bin` рядом со скриптом. Без `--build`
скрипт просто перепроверяет готовый файл на детерминированную сборку.

Офлайн-проверка (нужен Node.js ≥ 18):

```sh
unzip -p cpsrm2scfw_1.6.0.zip cpsrm2scfw_160/cpsrm2scdata_160.bin > orig_data.bin
node test_http.cjs orig_data.bin cpsrm2scdata_160.bin
```

### Установка на карту

Заливать вместе с **тем же** официальным 1.6.0:

- Веб-интерфейс: Система → О программе → Обновление прошивки: выбрать
  `cpsrm2scfw_160.bin` (официальный) и `cpsrm2scdata_160.bin` (патченый).
- REST API (1.6.0): `POST /api/system/firmware/upload`, `multipart/form-data`,
  поле `file` **дважды** — прошивка и данные одним запросом:

```sh
curl -k -H "Authorization: Bearer <токен>" \
  -F "file=@cpsrm2scfw_160.bin" \
  -F "file=@cpsrm2scdata_160.bin" \
  https://<ip-карты>/api/system/firmware/upload
```

Карта перезагрузится (~60 с). Убедитесь, что `https://<ip-карты>/js/crypto.js`
отдаёт 200 и `text/javascript`, затем входите. Откат — залить оригинальный
`cpsrm2scdata_160.bin`.

### Дисклеймер

Неофициальный экспериментальный патч. CyberPower его не поддерживает и не
одобряет. Только для точного пакета 1.6.0 (SHA-256 проверяется скриптом).
Заливайте на свой риск, храните копию оригинального архива. Бинарники прошивки
здесь не распространяются — только скрипты и документация; сама прошивка
остаётся собственностью CyberPower Systems.

Лицензия: MIT (см. `LICENSE`) для скриптов и текста.
