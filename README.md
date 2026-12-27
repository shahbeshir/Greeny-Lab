# Greeny Lab

Greeny Lab is a cross-platform plant-care game for young gardeners. Every plant keeps its own hydration, forecast-driven sunlight, mood, care history, reminders, and growth progress.

## Run locally

```powershell
python -m pip install -r requirements.txt
python Main.py
```

The app uses the modern `ft.run(main)` entry point and opens in a mobile-sized window that can be resized on desktop. Set `GEMINI_API_KEY` in `.env` or `.env.api` to enable photo recognition. Without a key, the offline plant guide remains available.

## Plants and progress

The starter garden includes Aloe Vera, Tomato, and Rose. You can add more plants, including another plant of a species you already own. Each scanned pet asks for a unique name, then gets its own care profile, growth path, reminders, and saved history. App data is stored in `garden_data.json` beside `Main.py` (or in `FLET_APP_STORAGE_DATA` for packaged deployments).

Tap a plant in My Garden or Pets to open its individual profile. Watering uses glasses for smaller plants and buckets for trees. Sunlight syncs automatically with the live forecast. The growth path pauses at scan checkpoints until the plant is scanned.

## Navigation and weather

The bottom tabs are **My Garden**, **AI Scan**, **Pets**, and **Reminders**. Weather and local time for the selected Azerbaijan city appear above My Garden. Open the location bar to choose a city; Open-Meteo provides the forecast and sunrise/sunset data without an API key. A preview menu lets you try different garden weather and time-of-day scenes.
