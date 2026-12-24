# Plant — My Cozy Garden

A cross-platform Flet garden game. Each plant has independent hydration, forecast-driven sunlight, mood, and care history.

## Run

```powershell
python -m pip install -r requirements.txt
python Main.py
```

The app opens at a mobile-first 430 × 840 window and can be resized on desktop. It uses the modern `ft.run(main)` entry point.

## Garden and saved progress

Progress is stored in `garden_data.json` beside `Main.py` while running from source. Packaged Flet apps use `FLET_APP_STORAGE_DATA`. Existing saves are migrated while preserving plants, XP, streak, quests, and reminders; each plant keeps its own category, weather-aware statuses, and care log.

The starting landscape contains **Limon Ağacı**, **Qızılgül**, **Paporotnik**, **Aloye**, and **Palma**. Its open grassy scene has no buildings or pathways. Tap a plant in the garden to open its focused detail overlay in **Pets**; the Pets tab also has a scrollable directory of every saved plant. Trees use buckets (**vedrə**); smaller plants use cups (**stəkan**). Transparent PNG illustrations are local files in `assets/plants/`.

## Navigation and live weather

The bottom tabs are **My Garden**, **Pets**, **Weather**, and **Shop**. Weather contains the live forecast, quests, and reminders; Shop contains plant scanning and the badge shelf.

Current temperature, humidity, cloud cover, and today's daily forecast are fetched from Open-Meteo. Baku is the default location; **Change place** searches for another city. Each plant's sunlight bar is automatically calculated from forecast sunshine and daylight hours, weather code, cloud cover, and air temperature. Warm, sunny weather also increases water evaporation and changes recommended watering amounts. The profile shows the forecast condition and temperature used for its automatic sunlight status. If weather is offline, the last saved sunlight status remains visible and saved care tools and sample scans still work.

Sunlight is forecast-driven and has no manual action. Daily mini-quests are watering and scanning.

## Scanner

The scanner has built-in offline sample diagnoses. To analyze a picked photo with Gemini Vision, set `GEMINI_API_KEY` before launch. `GEMINI_MODEL` can choose another supported model; the default is `gemini-2.5-flash`. Picked photos stay on-device unless Gemini is enabled.


## Azerbaijan city weather

The Garden location bar opens a searchable selector for 18 Azerbaijan cities. The chosen city is saved in `garden_data.json`; live weather and daily sunrise/sunset come from Open-Meteo using `Asia/Baku`, with no weather key or map service required. The Garden preview menu can show sunny, cloudy, rain, snow, thunder, dawn, golden hour, or night scenes.
