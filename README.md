# Earth Jukebox

Turn NASA Earth Information Center (EIC) visualizations into sound.
Pick a visualization, press play, and every frame becomes a few seconds of music.

Built for the 2026 NASA Space Apps Challenge ("Earth Jukebox").

## Why

Most Earth science visualizations are only visual, which leaves out blind and low-vision users.
Earth Jukebox translates what is on screen into sound, so the same data can be heard as well as seen.

## How it works

1. `extract.py` reads a video, saves one frame per second, and measures each frame:
   brightness, dominant color (hue), edge density, change from the previous frame,
   and where the light sits (left/right, top/bottom).
2. The FastAPI backend serves the frames and measurements as JSON.
3. The React app plays them with Tone.js, one frame at a time.

### Image to sound mapping

| Visual feature | Sound |
| --- | --- |
| Dominant color (hue) | Chord (major pentatonic scale, so notes always sound good together) |
| Brightness | Loudness |
| Edge detail | How busy the notes are |
| Where the light is | Pitch (up/down) and stereo position (left/right) |
| Sudden change between frames | Drum hit |

## Accessibility

- Every frame has a text description, announced through an `aria-live` region and used as the image alt text
- Full keyboard control: Space plays or pauses, Left and Right arrows step through frames
- Labeled controls and visible focus outlines
- A chart shows brightness and change over time, next to the audio

## Tech

- Python, OpenCV, NumPy, FastAPI
- React, Vite, Tone.js

## Project structure

```
earth-jukebox/
  backend/
    extract.py        video -> frames + features (JSON)
    main.py           FastAPI API
    make_demo.py      makes a demo video for testing
    requirements.txt
    videos/           put input videos here
  web/
    src/App.jsx       player, audio engine, UI
    src/App.css
```

## Run it

Backend (PowerShell):

```powershell
cd backend
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe make_demo.py
venv\Scripts\python.exe extract.py videos\demo.mp4
venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

Frontend (new terminal):

```powershell
cd web
npm install
npm run dev
```

Open http://localhost:5173

## Add a NASA visualization

1. Download a video from the [EIC content gallery](https://svs.gsfc.nasa.gov/gallery/earth-information-center/) and put it in `backend/videos/`
2. Run `venv\Scripts\python.exe extract.py videos\your_video.mp4`
3. Refresh the page. The new track appears as a button.

## Data and credits

Visualizations come from NASA's Scientific Visualization Studio, for example
[Change in Night Lights between 2012 and 2023 - EIC Version](https://svs.gsfc.nasa.gov/5313/)
(visualizations by Kel Elkins, based on NASA Black Marble data).
NASA videos are public domain. This project is not endorsed by NASA.

## Author

Mohamed - [github.com/Eng-mohamed33](https://github.com/Eng-mohamed33)
