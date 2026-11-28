# Рендер

## По умолчанию: на компьютере человека
```bash
templates/node_modules/.bin/hyperframes render work/project -o work/raw.mp4
```
Браузер Chrome скачается сам при первом запуске. Ориентир для обычного ноутбука: 3-8 секунд рендера на секунду ролика 1080p. Ролик 5 минут: 15-40 минут, ролик 20 минут: 1-3 часа.

Как сделать удобнее:
- сначала пробный кусок 10 с (`--start 20 --end 30`), потом весь ролик;
- предупредить человека, сколько ждать, и попросить не закрывать крышку ноутбука (на Mac можно `caffeinate -i` перед командой);
- длинный ролик можно рендерить по главам (`--start/--end` по `CH[n].s` и `CH[n].e` из сборки) и склеить: видео `ffmpeg -f concat -c copy`, звук каждого куска обрезать ровно по длине (как в `scripts/hf_render.py`);
- если упало посередине: перерендерить только этот кусок, а не всё.

## Ускорение в 20-30 раз: облако (по желанию)
Облако режет ролик на куски по 30 секунд и считает их одновременно на десятках машин. 5 минут видео готовы за 5-10 минут, 20 минут за 10-15. Предлагай, когда роликов много или они длинные. Запуск только после «ок» человека.

| Сервис | Сколько стоит (ориентир на ноябрь 2026, проверь на сайте) | Что нужно |
|---|---|---|
| **Modal** (modal.com) | 30 $ бесплатных кредитов каждый месяц на тарифе Starter; ролика на 5 минут хватает с большим запасом | аккаунт, `pip install modal`, `modal token new` (вход через браузер) |
| **Hugging Face Jobs** (huggingface.co) | подписка PRO 9 $ в месяц, сам рендер стоит центы | токен с правом write в `.env` (`HF_TOKEN=`) |

### Hugging Face Jobs: готовый скрипт
```bash
python3 scripts/hf_render.py work/project --out work/raw.mp4 --chunk-sec 30
```
Что делает: архив проекта → приватный датасет `<ник>/long-video-kit-renders` → по задаче на каждые 30 с (образ с Node и Chrome, в задаче ставятся ffmpeg и hyperframes) → куски обратно → склейка (видео без перекодирования, звук по точной длине куска). Упавший кусок перезапускается до 3 раз. Перерендер отдельных кусков после правок: `--resume <id прогона> --only 3,7` (id печатается в начале как «прогон r…», папка `work/hf_<id>`). Логи задач: huggingface.co/settings/jobs. Если задачи падают на установке: покажи человеку ошибку из лога и рендери локально.

### Modal: рецепт (скрипта в наборе нет, напиши по образцу)
Принцип тот же, что в `hf_render.py`: проект целиком уходит в облако, каждый кусок считается отдельной функцией параллельно, куски возвращаются и склеиваются.
```python
import modal
image = (modal.Image.from_registry("mcr.microsoft.com/playwright:v1.49.1-noble", add_python="3.12")
         .apt_install("ffmpeg").run_commands("npm i -g hyperframes@0.9.7"))
app = modal.App("long-video-render", image=image)

@app.function(cpu=4, memory=8192, timeout=1800)
def chunk(bundle: bytes, start: float, end: float) -> bytes:
    import io, subprocess, tarfile
    tarfile.open(fileobj=io.BytesIO(bundle)).extractall("/tmp/p")
    subprocess.run(["hyperframes", "render", "/tmp/p/proj", "--start", str(start), "--end", str(end),
                    "-o", "/tmp/c.mp4", "--quiet"], check=True)
    return open("/tmp/c.mp4", "rb").read()
# локально: упаковать work/project в tar.gz (как в hf_render.py), границы кусков по целым кадрам,
# list(chunk.starmap([(bundle, a, b) for a, b in границы])), склейка как в hf_render.py.
```
Запуск: `modal run modal_render.py`. Перед первым запуском проверь на одном куске 10 с. Если архив больше ~100 МБ (много видео аватара), клади его в `modal.Volume`, а не передавай аргументом.

## После рендера
1. `ffprobe work/raw.mp4`: длина совпадает с выводом сборщика, 1920×1080.
2. Листы кадров (`qa.md`).
3. `bash scripts/finish.sh work/raw.mp4 work/final.mp4`.
