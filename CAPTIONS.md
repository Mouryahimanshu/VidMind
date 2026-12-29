# VidMind • YouTube caption recovery

This update applies to Mouryahimanshu/VidMind on main at 7533e56. It uses the Python packages already listed in requirements.txt. It is a patch for your existing project, not a standalone app.

## Install on Streamlit Community Cloud

1. Extract this ZIP. Open https://github.com/Mouryahimanshu/VidMind/upload/main while signed in as a maintainer.
2. Upload the files directly into the repository root, beside requirements.txt. Replace app.py, engine.py, studio.py and agents.py together. test_captions.py and this guide are optional for deployment. Do not upload the ZIP or place the files in a subfolder.
3. Review the changes and commit to main. If the branch has changed since 7533e56, merge any new changes first. Wait for Streamlit to pick up the commit, then reopen https://vidmind-ai.streamlit.app/.

## Use a video when the cloud request is blocked

YouTube can decline requests from a shared cloud IP. Selecting a different Groq model or search method does not change the server fetching the captions.

1. Try Fetch video and transcript once. When the server is blocked, click Open video on YouTube in the recovery panel.
2. Expand the video description and choose Show transcript when available. Copy the transcript with timestamps and paste it into the panel. Alternatively, upload a UTF-8 SRT, WebVTT or TXT file that you have permission to use. Choose one input only.
3. Select Use these captions. The app retains the video ID, links timed passages to the player and activates chat, notes and quizzes. A transcript without timestamps works too, with plain passage numbers. A failed import leaves the previous lecture open.
4. If a video has no captions, you need a transcript or your own permitted recording. The existing Research studio supports audio transcription with a compatible provider.

For an independent transcript without a video, select Paste text. In Research studio choose Text transcript to paste captions, or use Current lecture to bring in an imported lecture that is not already in the collection.

## Optional automatic fallback for public videos

The fallback is off by default. With no Supadata key, the free import workflow above remains available. A Groq key is separate and cannot enable this service.

To enable it, get a Supadata key from https://dash.supadata.ai/ and open Streamlit Community Cloud → your app → Settings → Secrets. Put the following entry at the top level, above any TOML section headings. Replace the example value in the settings only.

```toml
SUPADATA_API_KEY = "replace-with-your-supadata-key"
```

Save the settings. For local use you can instead set the same variable in your private .env file. Never commit a secret to GitHub. Remove this setting to turn the backup off.

When YouTube raises RequestBlocked or IpBlocked, VidMind makes a single request to Supadata for existing captions. It sends the canonical video URL and preferred language. It does not forward your Groq key, chats, uploaded files or pasted captions. The returned track may be in another available language. The service can use credits even when captions are unavailable. On a public app, visitors can consume the owner's quota. Leave the key unset if you do not want that behavior or cannot share video URLs. No AI transcription is requested. A timeout, missing track, pending job or quota error leaves the manual workflow available.

## Verify

From the existing project directory with dependencies installed, run:

```powershell
python -m unittest test_captions -v
```

The seven tests simulate external responses. They require no real keys. The file uploader UI test uses Streamlit AppTest with upload support and skips on older versions. These tests do not establish that YouTube will serve any specific video or that a real Supadata account has credits.

## References

- https://github.com/jdepoix/youtube-transcript-api#working-around-ip-bans-requestblocked-or-ipblocked-exception
- https://support.google.com/youtube/answer/15930243
- https://docs.supadata.ai/get-transcript
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
