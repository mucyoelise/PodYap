# PodYap - AI Podcast Generator

PodYap turns PDFs into multi-voice podcasts. Google Gemini reads the PDF, writes the script and draws the cover, and Cartesia turns the script into speech with a different voice for each speaker.

## Features

- **PDF to podcast**: upload up to 2 PDFs and get a conversation about their content
- **Three formats**:
  - **Podcast**: a host interviews a guest
  - **Debate**: two speakers argue different sides
  - **Duck Mode**: a teacher answers a student's questions
- **Your instructions**: ask for a length, tone or focus, such as "Keep it to 2 minutes"
- **Audio player**: keyboard shortcuts, playback speed from 0.5x to 2x, and skipping
- **Library**: rename podcasts, delete them, and mark them as listened
- **Audio error messages**: the app says so if some or all of the audio could not be created
- **Cover art**: Gemini draws a cover for each podcast, with a simple built-in design as backup
- **Video call about a podcast** (optional): needs a Tavus account

The "AI Research" option on the create page is not finished. Use "File Summary".

## Requirements

- Node.js 20 or later
- Python 3.10 or later
- FFmpeg (on Ubuntu or Debian: `sudo apt install ffmpeg`)
- A [Gemini API key](https://aistudio.google.com)
- A [Cartesia API key](https://cartesia.ai)

## Installation

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then fill in `backend/.env`:

| Setting | Needed | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Writes the script and title, and draws the cover |
| `CARTESIA_API_KEY` | Yes | Creates the audio |
| `JWT_SECRET_KEY` | Yes | Signs logins. Use any long random string |
| `replica_id`, `api_key` | No | Tavus video calls |

Never commit or share `.env`.

### Frontend

```bash
cd frontend
npm ci
```

On 64-bit Linux, also run this, because the lockfile leaves out the Linux packages:

```bash
npm install --no-save @rollup/rollup-linux-x64-gnu@4.40.0 lightningcss-linux-x64-gnu@1.29.2 @tailwindcss/oxide-linux-x64-gnu@4.1.4 @esbuild/linux-x64@0.21.5
```

## Running the app

Start the backend:

```bash
cd backend
source venv/bin/activate
flask --app app run --port 5111
```

In a second terminal, start the frontend:

```bash
cd frontend
npm run dev
```

Open http://localhost:5173. Restart the backend after any change to `.env`.

## How it works

1. You upload a PDF, choose a format and describe what you want.
2. Gemini reads the PDF and writes the script, then a title.
3. The backend splits the script by speaker and gives each speaker a voice.
4. Cartesia creates the audio for each line, and FFmpeg joins the lines into one file.
5. Gemini draws a cover based on the script.
6. The podcast appears on your dashboard.

For scripts, the app tries `gemini-3.8-flash` first and uses `gemini-3.5-flash-lite` if that model is busy, rate limited or too slow. Titles and covers use the same two models in the opposite order. The models are set in `backend/services/gemini_client.py`.

## Project structure

```
backend/                      Flask API
  app.py                      Routes and startup
  *_prompt.txt                Instructions for each podcast format and the cover
  routes/
    pdf_processing.py         Receives PDFs and starts script generation
    script_generation.py      Builds the script and title requests
    audio_generation.py       Creates and serves audio
    cover_art_generation.py   Creates and saves covers
    replica.py                Optional Tavus video calls
    podcasts.py               Podcast library
    auth.py                   Registration and login
  services/
    gemini_client.py          Gemini integration
    script_processor.py       Splits scripts by speaker and calls Cartesia
    replica.py                Tavus client
  data/                       Users and podcasts, stored as JSON
  static/                     Generated audio and covers
frontend/                     React app
  app/routes/                 Dashboard, create, login and register pages
```

## Technologies

- **Frontend**: React, React Router, Tailwind CSS, Framer Motion
- **Backend**: Python, Flask
- **Script, title and cover**: Google Gemini
- **Speech**: Cartesia
- **Audio processing**: FFmpeg
- **Optional**: Tavus

## Limitations

- This is a development setup, not ready for public hosting. Data is stored in JSON files, and the podcast API does not check who is logged in.
- On free API plans, Google may use what you upload to improve its products. Don't upload confidential PDFs.

## Credits

PodYap is based on the Claude Yap project.
