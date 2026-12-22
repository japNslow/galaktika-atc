# Галактика‑АТС — умирающая АТС на Asterisk + Fish Audio TTS

Интерактивные телефонные приколы на собственном Asterisk (PJSIP):
«уставшие» автоответчики, заброшенный мясокомбинат с панасоником, Вацок
«Почувствуй банк» с факсом в такт музыке, Московская Служба Отказа и
«Залуп‑Таймс» с точностью до иоктосекунд.

Всё локально: SIP‑сервер поднимается на своём компьютере (в т.ч. в WSL2),
звонки идут с телефона/софтфона в той же сети. Звуки уже лежат в репозитории,
генерация новых голосов — через бесплатную модель Fish Audio `s3-pro-free`.

---

## Демо‑номера

Номера набираются из зарегистрированного софтфона (внутренний `1001` и т.п.).
В Asterisk «номера» — это extensions в контексте `galaktika-in`.

| Номер | Контекст | Что происходит |
|---|---|---|
| `79273840910` | `fax40910` | Линия почти накрылась: ~92 с реалистичного факса, который пытается передать данные, ошибается, трещит и сдаётся |
| `79273840911` | `silence40911` | Полная тишина 30 с и сброс (старый автоменю остался в контексте `galaktika-in`) |
| `74954916712` | `otkaz` | Московская Служба Отказа: длинные сбоящие гудки → прокуренный голос «номер не хочет с вами говорить» → сброс |
| `79231509081` | `myasokombinat_vatsok` | SMS → интро Вацока («Почувствуй банк!») → 30 с slowed+bass boost трека → режим ожидания алкаша → bass boost «От чекушки станет всем теплей» ×2 → сброс |
| `+74953003030` | `oldsongs` | Московская служба олдскульных песен: DTMF-меню 1–9 (Руки Вверх, Русский размер, Ленинград «WWW», Кино, Шатунов, Сектор Газа «Лирика», Иванушки, Мираж, Технология) + `*` вторая страница: 1 Сектор Газа «Частушки», 2 Сектор Газа «Нажми на газ», 3 Сектор Газа «Радиоактивная улыбка», 4 Ленинград «Экспонат» (по 85–90 с); `0` — назад/повтор меню |
| `+78123311300` | `spbbar` | Бар «Экспонат» (СПб): автоответчик → Ленинград «Экспонат» (125 с) → сброс |
| `+74959700007` | `memeservice` | Служба поиска мемов: DTMF-меню — `1` «Ты кто такой? Давай, до свидания!» (31 с), `2` оператор + удержание (25 с), `3` шаурма (14 с); без ввода — шаурма |
| `+74959512026` | `pioner` | «Пионерская зорька»: старое радио + гимн пионеров «Взвейтесь кострами» (38 с) + глитч → сброс |
| `909` | `litvin909` | Михаил Литвин: АТС называет имя (Connected Line «Литвин») → мемы Литвина: звук, ЧА ЩА, «Кто первый полетел в космос», «О братик ты что тоже здесь» → один раз в конце «а ну-ка иди сюда, я тебе сейчас разъебу калитку, нахуй» → сброс |
| `+74951831890` | `fax1831890` | «Прибор»: обычно 6 с циклично звучит странный сигнал (цикл 0.75 с × 8) и молча сбрасывает; иногда — «Прибор занят.» + короткие гудки и молча сбрасывает (не два раза подряд) |
| `+74951202020` | `sstv2020` | Странный номер: иногда «The line is busy» на английском, иначе робот на английском говорит дату, время, номер звонящего, подготовку аудиофайла → реальный SSTV (Martin M1, 320×256, ~115 с) с загадочной картинкой → сброс |
| `+74843910910` | `dvanulya_reserve` | Резервная линия «Два Нуля» (5 с гудков): «Вы дозвонились… Направление всё ещё перегружено» → сброс |
| `+74842349981` | `dvanulya` | Компания «Два Нуля»: 45 с гудков; иногда «Направление перегружено» и реальная переадресация на `+7 484 391 09 10`; иначе женский автоответчик: любой 3-значный номер в тоне → «Ожидайте ответа сотрудника» + Opus No. 1 (2 минуты) → сброс; без ввода → 60 с ожидания оператора под музыку МТС → всё ещё сломанный факс без dial-up → сброс |
| любой 3-значный (кроме 100, 666) | `employee_hold` | «Ожидайте ответа сотрудника» → 120 с Tim Carleton «Opus No. 1» (Cisco hold music) → сброс |
| `+73834444444` | `mtt383` | Легендарная музыка из лифта (Kevin MacLeod — Local Forecast) + постоянная реклама «Этот номер можно приобрести у МТТ!» (63 с) |
| `88005551505` | `number8800_2` | 3 с красивой музыки из Deltarune (Field of Hopes and Dreams), затем старый Panasonic (35 с) → сброс (старый GSM-сценарий в `number8800`) |
| `100` | `galaktika-in` | «Залуп‑Таймс»: долгая генерация файла → точное время с точностью до зепто/иоктосекунд → файл удаляется через 5 с |
| `25580` | `chaos25580` | Жёсткая 60-секундная каша: заряд-стайл песня, hardstyle, «ало ало хуем по лбу не дало?», мем с Романцевым, тикток-мемы и пердежи |
| `666` | `demon666` | Фонк Last Message (Ur Final Message) → демон-рык → орёт «Кто ему звонит?!» / «Как же это бесит!» → бросает трубку |

В `asterisk/extensions.conf` также сохранены контексты `myasokombinat`
(полная история с панасоником, повторами и обратным звонком) и
`myasokombinat_hacked` (перехват с мемной кашей) — их можно подключить
к любому номеру одной строкой.

---

## Быстрый старт в WSL2 (Windows 11) — пошагово

### 1. Включить WSL2 и mirrored networking

В PowerShell (от админа):

```powershell
wsl --install -d Ubuntu
```

Для того чтобы телефон в Wi‑Fi видел SIP‑сервер в WSL2, включите
**mirrored networking** (Windows 11 22H2+ и WSL ≥ 2.0). Создайте/дополните
файл `C:\Users\<Пользователь>\.wslconfig`:

```ini
[wsl2]
networkingMode=mirrored
```

Затем:

```powershell
wsl --shutdown
```

и заново откройте Ubuntu.

> **Windows 10 / старый WSL2:** обычный NAT не пропускает UDP с телефона.
> Варианты: WSL1, Linux‑виртуалка с bridged‑сетью (VirtualBox/VMware/Hyper‑V)
> или VPS. `netsh portproxy` не подходит — он не умеет UDP.

### 2. Установить проект в Ubuntu (WSL)

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/japNslow/galaktika-atc.git ~/galaktika-atc
cd ~/galaktika-atc
sudo bash install-wsl.sh
```

Скрипт поставит `asterisk`, `ffmpeg`, `python3-numpy`, разложит конфиги в
`/etc/asterisk/`, звуки в `/var/lib/asterisk/sounds/galaktika/`, подставит
путь к проекту в `extensions.conf` и запустит Asterisk.

Если systemd в WSL не включён — запустите Asterisk вручную в отдельном окне:

```bash
sudo asterisk -f -vvv
```

### 3. Разрешить порты в Windows Firewall

PowerShell (от админа) — один раз:

```powershell
New-NetFirewallRule -DisplayName "Asterisk SIP/RTP" -Direction Inbound -Protocol UDP -LocalPort 5060,10000-10100 -Action Allow
```

### 4. Узнать IP компьютера

В Windows: `ipconfig` → IPv4‑адрес Wi‑Fi/Ethernet (например `192.168.0.106`).
Именно его указываем в телефоне.

Проверка из WSL:

```bash
sudo asterisk -rx 'pjsip show transports'   # transport-udp 0.0.0.0:5060
sudo asterisk -rx 'pjsip show endpoints'    # 1001..1003, 2000
```

### 5. Настроить телефон (Linphone и аналоги)

Установите на телефон **Linphone** (Android/iOS) и добавьте SIP‑аккаунт:

| Поле | Значение |
|---|---|
| Account type | SIP |
| SIP domain / server | `192.168.0.106` (IP компьютера; порт 5060 подставится) |
| Username | `1001` |
| Password | `galaktika1001` |
| Transport | UDP |
| Proxy / Outbound proxy | пусто |
| Encryption (TLS/SRTP) | выключено |
| Codec | PCMU / ulaw первым |
| DTMF | Auto / RFC2833 |

Другие аккаунты: `1002 / galaktika1002`, `1003 / galaktika1003`, `2000 / galaktika2000` (отдельный аккаунт для телефона).

**Звонок с ПК на телефон:** добавьте на телефон второй SIP‑аккаунт
`2000 / galaktika2000` (тот же сервер `192.168.0.106`), и с ПК (MicroSIP, аккаунт `1001`)
просто наберите `2000`. Внутренние вызовы работают и в обратную сторону: с телефона
наберите `1001` / `1002` / `1003` — придут прямо на софтфон.

После регистрации наберите `79273840910` (или другой номер из таблицы выше)
и нажмите вызов. Например, для автоменю (`79273840911`) дождитесь
приветствия и жмите `1` / `2` / `3` — можно прямо во время речи.

### 6. Диагностика

```bash
sudo asterisk -rx 'pjsip show endpoints'      # зарегистрирован ли 1001
sudo asterisk -rx 'dialplan show galaktika-in' # диалплан
sudo asterisk -rx 'core show channels'         # активные звонки
sudo tail -f /var/log/asterisk/messages        # лог
```

- **Нет звука:** проверьте, что телефон в той же сети, firewall разрешает UDP
  10000–10100, в Linphone выключено шифрование медиа, кодек PCMU.
- **Цифры в меню не работают:** DTMF Auto/RFC2833 (SIP INFO тоже поддержан,
  в `pjsip.conf` стоит `dtmf_mode=auto_info`).
- **Не регистрируется:** проверьте IP и что `transport-udp` слушает `0.0.0.0`.

---

## Как добавить новый номер и звуки

### 1. Сгенерировать голосовую реплику

Положите ключ Fish Audio в `.env` (см. `.env.example`; бесплатная модель
`s3-pro-free`):

```bash
cp .env.example .env
nano .env        # FISH_API_KEY=sk-fish-...
```

Сгенерировать реплику (8 кГц моно WAV, под телефонную полосу):

```bash
python3 scripts/add_voice.py "Здравствуйте! Это новый номер." audio/prompts/new_hello.wav
# с эффектом умирающей линии:
python3 scripts/add_voice.py --degrade "Алло? Кто звонит?" audio/prompts/new_hard.wav
# другой голос (reference_id из Fish Audio):
python3 scripts/add_voice.py --voice ef9ffe4583b14cada98a27f098fdf934 "Текст" audio/prompts/foo.wav
```

Готовый файл скопируйте в звуковую папку:

```bash
sudo cp audio/prompts/new_hello.wav /var/lib/asterisk/sounds/galaktika/
sudo chown asterisk:asterisk /var/lib/asterisk/sounds/galaktika/new_hello.wav
```

### 2. Добавить номер в диалплан

В `asterisk/extensions.conf` создайте контекст и маршрут:

```ini
; === +7 999 000-00-00 — НОВЫЙ НОМЕР ===
[my_new_number]
exten => s,1,NoOp(=== НОВЫЙ НОМЕР ===)
 same => n,Answer()
 same => n,Playback(${GAL}/new_hello)
 same => n,Wait(1)
 same => n,Playback(${GAL}/clunk)
 same => n,Hangup()
```

В конце контекста `[galaktika-in]` добавьте маршрут:

```ini
exten => 79990000000,1,Goto(my_new_number,s,1)
exten => +79990000000,1,Goto(my_new_number,s,1)
exten => 89990000000,1,Goto(my_new_number,s,1)
```

Скопируйте конфиг и перезагрузите диалплан (без разрыва звонков):

```bash
sudo cp asterisk/extensions.conf /etc/asterisk/extensions.conf
# если в конфиге есть @PROJECT_DIR@ — подставьте путь к проекту:
sudo sed -i "s#@PROJECT_DIR@#$HOME/galaktika-atc#g" /etc/asterisk/extensions.conf
sudo asterisk -rx 'dialplan reload'
sudo asterisk -rx 'dialplan show my_new_number'
```

Готово — звоните на новый номер с телефона.

### Полезные готовые скрипты

| Скрипт | Что делает |
|---|---|
| `scripts/add_voice.py` | универсальный синтез новой реплики (Fish Audio) |
| `scripts/make_dying_noise.py` | пересобирает «умирающие» помехи для промптов и SFX |
| `scripts/make_scenario2.py` | шаги/треск/оффлайн‑ветка + голос сценария 2 |
| `scripts/make_myaso.py`, `make_myaso_plot.py`, `make_myaso_battery.py`, `make_myaso_callback.py` | мясокомбинат: голоса, звуки, сюжет, обратный звонок |
| `scripts/make_otkaz.py` | Московская Служба Отказа |
| `scripts/make_vatsok.py` | интро Вацока + факс в такт треку |
| `scripts/make_meme_mashup.py` | мемная каша из скачанных видео (`audio/meme_src`/`/tmp/galaktika`) |
| `scripts/time_100.py` | «Залуп‑Таймс»: генерация файла точного времени |
| `scripts/callback.py` | обратный звонок через AMI (Originate с номера +79231509081) |
| `scripts/siptest2.py`, `siptest_rfc.py` | автотест звонка/DТМF без телефона |

> Для пересборки скачанных мемов/музыки нужен `yt-dlp` и исходники в
> `/tmp/galaktika/meme_*.wav` (какие видео качать — см. комментарии в начале
> `scripts/make_meme_mashup.py` и `scripts/make_vatsok.py`). Без этого готовые
> аудиофайлы уже лежат в репозитории и всё работает из коробки.

---

## Структура репозитория

```
asterisk/            конфиги Asterisk (PJSIP, dialplan, RTP, AMI, logger)
audio/prompts/       готовые голосовые промпты (.wav 8 кГц моно)
audio/sfx/           звуковые эффекты: гудки, треск, факс, мемы, музыка
audio/prompts_clean/ чистые исходники промптов для пересборки помех
scripts/             генерация звуков и автотесты
install-wsl.sh       установка в WSL2/Ubuntu
.env.example         пример ключа Fish Audio
```

## Лицензия

MIT (см. `LICENSE`). Звуки мемов и музыка скачаны из открытых источников
(YouTube) и принадлежат их авторам — используйте только в личных приколах.
