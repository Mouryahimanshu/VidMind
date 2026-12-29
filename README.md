# VidMind | Multi-provider lecture and research studio

Use a YouTube transcript, pasted text or the built-in sample to study with Groq, OpenAI, Claude, Gemini or Grok. Both workspaces use the same sidebar. Local retrieval and recall exercises work without an API key.

## Windows quick start

1. Extract the full ZIP into a fresh folder. Open the **VidMind** folder and double-click **Start.bat** with Python 3.12 installed. The launcher creates a project environment, installs the base dependencies and opens Streamlit on localhost. It reuses the environment and checks for changes to the requirements file on later runs.
2. In **Tutor settings**, pick the **AI provider** and **Model**. Enter the matching provider's API key in its password field. Check **Use AI**. A configured key enables AI by default. You can also type a model ID into the model selector and press Enter.
3. Click **Test connection** for one short API request without lecture text or history. This can incur a small charge. Model access, billing and quotas depend on your API account.
4. Try **Explain hybrid retrieval** on the sample. Expand the passages to check the answer. Switch to **Research studio** for multi-source tasks and media.
5. Keep the terminal open. Download your work before refreshing or closing the tab. Press Ctrl+C in the terminal to stop the app.

## API settings

| Sidebar choice | Key variable | Default model | API key console |
| --- | --- | --- | --- |
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | [Groq](https://console.groq.com/keys) |
| OpenAI | `OPENAI_API_KEY` | `gpt-5.4-mini` | [OpenAI](https://platform.openai.com/api-keys) |
| Claude | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` | [Anthropic](https://console.anthropic.com/settings/keys) |
| Gemini | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` | [Google AI Studio](https://aistudio.google.com/apikey) |
| Grok | `XAI_API_KEY` | `grok-4.3` | [xAI](https://console.x.ai/) |

Groq and Grok use separate accounts and keys. The Groq preset named `openai/gpt-oss-120b` runs through Groq. Use the **OpenAI** provider for the direct OpenAI API.

To persist your selection, copy `.env.example` to `.env` next to `app.py`, set only the keys you use and restart the server. Keep this file private. The app reads existing process environment variables first. Claude, Gemini and Grok also recognize `CLAUDE_API_KEY`, `GOOGLE_API_KEY` and `GROK_API_KEY` respectively if the primary key is blank. Set `VIDMIND_PROVIDER` to a sidebar name to choose the startup provider. Otherwise the first configured provider in the table is selected. A provider's `*_MODEL` setting is added at the top of its dropdown. No configuration file is needed for manual entry. You may have to re-enter a manually typed key after switching providers.

**Data sent to the provider.** Chat can send the question, selected passages and up to two recent chat turns for that provider. Notes and quizzes send sampled passages. Research tasks may also send short source samples, search terms, earlier answers for review and the requested frame description. The active lecture and source collection, including transcribed audio and the visible question field, stay available when switching providers. Earlier outputs remain visible with their original labels. Automatic history and frame descriptions are separate for each provider. Different models from the same provider share context. Review any sensitive material before using a new service.

**If a request fails.** A 401 or 403 suggests checking the key or model permissions. Check model IDs and input size for 400 or 404 errors. A 429 can indicate a rate or quota limit. Wait or check your API usage. Lecture chat falls back to local excerpts. Notes, quizzes and research runs display errors. VidMind never tries a different provider automatically. An earlier set of notes or questions may remain visible until a successful replacement.

## Manual launch in PowerShell

From the extracted project folder, run these commands if you prefer manual setup. The first command is needed only once.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
~~~

If you encounter a NumPy binary incompatibility, use a clean project folder with the bundled launcher to avoid mixing global packages with compiled dependencies.

## Lecture studio

1. The built-in English sample is original teaching text. Try "Explain hybrid retrieval", expand the passages, then create a practice quiz.
2. Open the sidebar, choose YouTube and click **Open lecture**. The example ID is from Himanshu's original project. Paste a different watch link, Shorts link or video ID at any time. A playlist link with a video ID loads that single video.
3. YouTube must expose captions to your computer. Hindi is preferred by default, then English, then an available alternative. When captions are unavailable or access is blocked, choose **Paste text**, paste a transcript and click **Open lecture**. Failed loads leave the previous lecture in place. Only fetched videos have a player and timestamp links.
4. Local mode finds matching passages using character TF-IDF, collects spaced excerpts and creates missing-word exercises. Use caption-language terms. Local search uses no generation API.
5. Keep **Use AI** enabled for synthesized answers, revision notes and multiple-choice quizzes. Disable it for local work.
6. Bracket numbers identify passages. Check generated claims and quiz answers against the captions. Notes and quizzes sample up to 16 passages and may omit topics. Follow-up retrieval is heuristic. Short questions also use the previous question. This workspace uses transcript text. To analyze slides, open Research studio.
7. Download your work before refreshing or opening another lecture. Index, chat and quizzes live in Streamlit session memory. This is intended for personal local use.

## Optional multilingual semantic search

With the app stopped, run the following after Start.bat setup.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt
~~~

For the manual setup use the same interpreter as the initial install. Restart, select Hybrid and **Open lecture** again. Allow time and disk space for PyTorch and the first Hugging Face model download. The CPU model is cached and shared. Each session holds its own FAISS index. Retrieval combines 65% multilingual MiniLM cosine similarity with 35% character TF-IDF. Long passages can be truncated by the encoder. These weights are starting values for evaluation.

## Tests

Run `.\.venv\Scripts\python.exe -m unittest -v` from the project folder after the launcher setup. Tests exercise the Streamlit interface using a sample and simulated API responses. They make no live API requests. Run `.\.venv\Scripts\python.exe evaluate.py` for a separate local retrieval check. See [ANALYSIS.md](ANALYSIS.md) for the findings and limitations.

## Research studio • advanced workflows

Use **Workspace → Research studio**. On first entry it copies the current lecture. Remove the sample if you started there. Add up to five sources under Sources. Later changes in Lecture studio are independent. The Current lecture option imports an opened video. For smaller semantic windows, add its URL directly in Sources.

1. Select **Run**, enter a topic and click **Search only**. This works locally. The default combines BM25 word matches with character TF-IDF through reciprocal rank fusion. MMR discourages duplicate results.
2. For semantic chunking and FAISS install the optional semantic requirements described above. A separate retrieval option downloads a multilingual cross-encoder to reorder the best 24 candidates. Try on short lectures first. The CPU downloads can be large. Avoid simultaneously running other heavy models on a 16 GB laptop.
3. Enable AI with your selected provider. Choose **Tutor** or **Auto** and ask a question. LangGraph coordinates routing, alternative query creation, retrieval, relevance grading, one corrective retry, response generation, citation checks and a second model review. Auto uses an extra call. Review uses the same model and can be wrong. Inspect the underlying excerpts. If citations are invalid or the review fails, the output is withheld.
4. Select **Compare** and ask e.g. “How do the lectures explain embeddings?” Check coverage of each source. For **Notes**, **Quiz**, **Cards** and **Graph**, leave the focus empty for a sample across lectures (up to 18 passages) or specify a narrow topic. Print the downloaded notes HTML with Ctrl+P → Save as PDF. Progress shows research quizzes and missed questions for this session. Only the latest result is retained in full. Export it before running another task.
5. Under **Media** record a spoken question or upload audio. Transcription is available here with Groq or OpenAI. An audio file becomes a text source without timestamps. Upload a screenshot or extract one frame from an authorized local MP4. Choose an image-capable model from the selected provider, click Read slide and diagram, then select **Visual** in Run. The workflow combines the last frame description with retrieved passages. Check the displayed filename and clear stale descriptions before switching topics. MP4 extraction requires the following optional installation.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-video.txt
~~~

Video processing uses a manually selected frame. It does not automatically scan a YouTube video or align every frame to captions. The slide reader uses the vision model for text recognition. Voice and visual requests require a supported provider model. Session progress is local to the open tab. No account, hosted database or separate web server setup is required.

## Code map

- app.py handles Streamlit layout, session state and single-lecture tasks.
- engine.py handles caption retrieval, passage metadata, search and study prompts.
- providers.py contains provider settings, HTTPS requests, response parsing and errors.
- agents.py implements the retrieval and LangGraph workflow.
- studio.py connects collections, models, media, progress and the graph UI.
- test_app.py, test_studio.py and test_providers.py cover local behavior and simulated services.
