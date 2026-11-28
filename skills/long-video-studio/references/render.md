# Рендер

## Локально
`templates/node_modules/.bin/hyperframes render work/project -o work/raw.mp4` (браузер Chrome скачается сам при первом запуске). Скорость на обычном ноутбуке: примерно 2-5 секунд рендера на секунду ролика 1080p. Для 5 минут это 10-25 минут, для 20 минут уже час и больше. Предупреди человека и предложи облако.

## Hugging Face Jobs (облако, параллельно кусками)
Нужно: аккаунт huggingface.co с доступом к Jobs (обычно подписка PRO около 9 $ в месяц, проверь на сайте) и токен с правом write в `.env` (`HF_TOKEN=`).
```bash
python3 scripts/hf_render.py work/project --out work/raw.mp4 --chunk-sec 30
```
Что делает: архив проекта → приватный датасет `<ник>/long-video-kit-renders` → по задаче на каждые 30 с (образ с Node и Chrome, в задаче ставятся ffmpeg и hyperframes) → куски обратно → склейка (видео без перекодирования, звук по точной длине куска). Стоимость: центы за ролик (cpu-upgrade считается поминутно). Упавший кусок перезапускается до 3 раз; перерендер отдельных кусков: `--only 3,7`.
Логи задач: huggingface.co/settings/jobs. Если задачи падают на установке: попробуй `--image node:22-bookworm` или напиши ошибку человеку.

## Modal (альтернатива)
Если у человека Modal, а не HF: тот же принцип (архив → функция на кусок → склейка). Скрипта в наборе нет: напиши по образцу `hf_render.py` (функция Modal с образом `node:22` + `apt install ffmpeg` + `npm i -g hyperframes@0.9.7`, вызов `hyperframes render --start --end`).

## После рендера
1. `ffprobe work/raw.mp4`: длина совпадает с выводом сборщика, 1920×1080.
2. Листы кадров (`qa.md`).
3. `bash scripts/finish.sh work/raw.mp4 work/final.mp4`.
