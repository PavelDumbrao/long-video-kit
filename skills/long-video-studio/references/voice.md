# Голос: ElevenLabs

## Ключ и голос
- Аккаунт на elevenlabs.io. Для старта хватает тарифа Starter (около 5 $ в месяц, ~30 минут озвучки); для клона голоса высокого качества (Professional Voice Clone) нужен Creator. Цены проверяй на сайте, они меняются.
- Ключ: Profile → API Keys. Человек сам вписывает его в `.env` (`ELEVENLABS_API_KEY=`).
- **Клон своего голоса (Instant Voice Clone):** Voices → Add voice → Instant Voice Clone, загрузить 1-2 минуты чистой речи (тихая комната, телефон в 20 см, без музыки, ровным голосом, как в ролике). Скопировать Voice ID в `.env` (`ELEVENLABS_VOICE_ID=`).
- **Готовый голос:** Voices → Voice Library, фильтр Russian. Послушать 2-3, добавить в «My voices», Voice ID в `.env`.

## Озвучка
```bash
python3 scripts/tts.py work/script.md --out work/voice
```
- Модель по умолчанию `eleven_v4_turbo` (можно `--model eleven_v3` или `eleven_multilingual_v2`, либо `ELEVENLABS_MODEL=` в `.env`). Если модель недоступна на тарифе, скрипт покажет ошибку HTTP: смени модель.
- `--seed 7`: другой дубль. `--only 3`: переозвучить только главу 3. `--pause 1.0`: пауза между главами.
- Выход: `voice.wav` (для сборки), `voice.mp3` (послушать), `words.json` (слова с временем), `chapters.json` (границы глав).

## Своя запись вместо синтеза
Человек читает сценарий (можно по главам, отдельными файлами). Склей файлы: `ffmpeg -f concat …` или по одному. Затем `python3 scripts/stt.py voice.wav -o work/voice/words.json`, главы размечаешь по первому слову каждой главы. Шум и эхо: в ElevenLabs есть Voice Isolator (раздел Audio Tools), можно прогнать запись через него.

## Проверка голоса
1. Человек слушает `voice.mp3` целиком (на 1,5x можно).
2. `python3 scripts/stt.py work/voice/voice.mp3 -o work/voice/check.json --text work/voice/check.txt` и сравнить `check.txt` со сценарием: пропущенные или лишние слова, странные места.
3. Битую главу переозвучить `--only N --seed <другой>`.
