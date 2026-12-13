# Deploy SoundStick publicly

## Why there are two deployments

SoundStick is not a static website. The API runs Python, FFmpeg, ffprobe, yt-dlp, Pillow, and an async job queue, so it needs a real server/container.

| Piece | Host | URL |
| --- | --- | --- |
| Frontend | GitHub Pages (static export) | `https://jackyt9561.github.io/SoundStick/` |
| Media + AI API | Render (Docker) | expected: `https://soundstick-jackyt9561-api.onrender.com` |

GitHub Pages cannot run the API. Deploying the API to Render is the one external step that requires your account.

---

## 1. Deploy the API to Render

1. Click the Deploy to Render button:

   [![Deploy API to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/jackyt9561/SoundStick)

2. Sign in with the GitHub account that can access this repository.
3. Render reads [`render.yaml`](render.yaml), shows the `soundstick-jackyt9561-api` service, and applies the free plan.
4. Wait for the first Docker build to finish.
5. Open `https://soundstick-jackyt9561-api.onrender.com/api/health`. It should return JSON containing `"ok": true`.

The default configuration is the zero-key demo mode:

```text
MOCK_AI=true
SEARCH_MODE=mock
```

This is intentional: the public demo works without paid AI keys and does not rely on copyright-sensitive YouTube downloads.

### If Render assigns a different API URL

Render may add a suffix if the service name is unavailable, or you may choose a different name. In that case:

1. Open **GitHub → SoundStick → Settings → Secrets and variables → Actions → Variables**.
2. Create or update `SOUNDSTICK_API_URL` with your API origin, for example:

   ```text
   https://soundstick-api-xxxx.onrender.com
   ```

   No trailing slash.

3. Re-run the **Deploy static app to GitHub Pages** workflow.

Or from a terminal:

```bash
gh variable set SOUNDSTICK_API_URL \
  --body "https://your-api.onrender.com" \
  --repo jackyt9561/SoundStick
gh workflow run pages.yml --repo jackyt9561/SoundStick
```

---

## 2. GitHub Pages

The workflow at [`.github/workflows/pages.yml`](.github/workflows/pages.yml) does the static build automatically:

```text
GITHUB_PAGES=true
NEXT_PUBLIC_BASE_PATH=/SoundStick
NEXT_PUBLIC_SITE_URL=https://jackyt9561.github.io
NEXT_PUBLIC_API_BASE_URL=<SOUNDSTICK_API_URL>
```

Then it uploads `web/out` to Pages.

### One-time Pages setting

The repository Pages source must be **GitHub Actions** rather than “Deploy from a branch”:

**Settings → Pages → Build and deployment → Source → GitHub Actions**

Then run the workflow:

```bash
gh workflow run pages.yml --repo jackyt9561/SoundStick
```

The workflow badge is at the top of the README. When it completes:

**https://jackyt9561.github.io/SoundStick/**

---

## 3. Enable real AI providers (optional)

The public demo intentionally runs without paid keys. To enable real AI:

1. Render Dashboard → `soundstick-jackyt9561-api` → Environment.
2. Set:

   ```dotenv
   MOCK_AI=false
   LLM_PROVIDER=gemini
   IMAGE_PROVIDER=gemini
   GEMINI_API_KEY=...
   AUDIO_PROVIDER=edge
   SEARCH_MODE=live
   TARGET_SIZE_KB=480
   ```

3. Optionally add `TENOR_API_KEY`, `OPENAI_API_KEY`, `FREESOUND_API_KEY`, or `ELEVENLABS_API_KEY`.
4. For YouTube downloading in a cloud IP range, add `YTDLP_COOKIES_FILE` or use Tenor. YouTube may block anonymous cloud downloads.
5. Redeploy.

Keep `CORS_ORIGINS=https://jackyt9561.github.io` in the Render environment. If you add a custom domain, include that origin too.

---

## 4. Verify

1. `GET https://soundstick-jackyt9561-api.onrender.com/api/health` → `ok: true`.
2. Open the Pages URL on a phone.
3. Enter `老闆又叫我加班了`.
4. Choose **AI 直接生成** and verify the progress view reaches the WhatsApp preview.
5. Download the MP4 and confirm the spec badges show 512×512 / H.264 + AAC / ≤480 KB.

The API is stateless apart from ephemeral SQLite/job/cache files inside the container. A Render restart clears old job links, which is acceptable for this demo.

---

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Pages shows README/setup docs | Pages is still using the legacy branch source. Set Source to **GitHub Actions** and run `pages.yml`. |
| App loads but every request fails | Render API is asleep or not deployed; open `/api/health` and wait 60s. |
| Browser console reports CORS | Confirm `CORS_ORIGINS` exactly includes `https://jackyt9561.github.io`. |
| Render build fails at FFmpeg | Check the Docker build logs; the image installs `ffmpeg` from Debian. |
| Free Render instance is slow | It sleeps after inactivity. Upgrade the plan or keep it warm. |

