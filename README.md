# VidMind · AI Learning Studio

**Find the moment a lecturer explains a concept, check the source and quiz yourself.**

VidMind is a Python and Streamlit app for studying YouTube lectures and transcripts. Search locally without an API key, or connect an AI provider to generate answers with passage references in English, Hindi or Hinglish.

[Quick start](#quick-start) · [Try it without a key](#try-it-without-a-key) · [AI setup](#ai-setup) · [Study workflows](#study-workflows) · [How retrieval works](#how-retrieval-works) · [Optional packages](#optional-packages) · [Evaluation](#evaluation) · [Troubleshooting](#troubleshooting)

| Workspace | Without an API key | With AI enabled |
| --- | --- | --- |
| **Lecture studio** | Search one transcript, follow YouTube timestamps, collect excerpts and fill in missing words. | Ask follow-up questions, generate revision notes and take multiple-choice quizzes with explanations. |
| **Research studio** | Search up to five sources together and see which lecture each match came from. | Compare lectures, make flashcards and concept graphs, review quiz scores, or discuss a slide alongside the transcript. |

## Quick start

Use **Python 3.12**. Clone the repository or [download the ZIP](https://github.com/Mouryahimanshu/VidMind/archive/refs/heads/main.zip) and extract it.

```sh
git clone https://github.com/Mouryahimanshu/VidMind.git
cd VidMind
```

**Windows users** can double-click [Start.bat](Start.bat). It creates a virtual environment, installs the base dependencies and starts Streamlit. Later runs reuse the environment and check for dependency changes.

<details>
<summary>Manual setup in Windows PowerShell</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

</details>

<details>
<summary>macOS or Linux</summary>

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address localhost
```

</details>

Open the local URL shown in the terminal, usually [localhost:8501](http://localhost:8501). Keep the terminal open while studying. Press **Ctrl+C** to stop the server.

## Try it without a key

VidMind opens with an empty lecture. In **Lecture studio**, turn **Use AI** off, choose **Paste text** and paste these three lines.

```text
Retrieval-augmented generation (RAG) searches a collection for relevant passages before a language model writes an answer. Timestamps help students verify the answer.
Keyword search finds exact terms such as a variable name. Semantic search compares vectors to find related ideas even when the wording changes.
Hybrid retrieval combines keyword and semantic scores. For example, a search for "vector search" can match the exact phrase and also find passages about embeddings.
```

1. Leave **Local · keyword** selected and click **Open lecture**.
2. In **AI Chat**, ask `What is hybrid retrieval?` The first match should be passage **[2]**, beginning “Hybrid retrieval combines keyword and semantic scores.”
3. Open **Practice Quiz** and click **Create quiz**. Fill in the missing words, select **Check answers** and expand a source passage to review a mistake.
4. Switch to **Research studio → Run**, enter `embeddings` and select **Search only**. Inspect **Retrieved evidence** and the model call count of zero.

**Using YouTube** · Enter a link or 11-character video ID, choose the preferred captions and click **Fetch video and transcript**. VidMind tries Hindi by default, then English and other available tracks. A playlist link loads only the specified video. The player and timestamp links require a fetched video.

## AI setup

Choose **AI provider** and **Model** in the sidebar, enter the matching key and enable **Use AI**. **Test connection** sends one short request without lecture data or history. API charges may apply.

| Provider and key console | Environment variable | Model preset in VidMind | Audio transcription |
| --- | --- | --- | --- |
| [Groq](https://console.groq.com/keys) | `GROQ_API_KEY` | `openai/gpt-oss-120b` | Yes |
| [OpenAI](https://platform.openai.com/api-keys) | `OPENAI_API_KEY` | `gpt-5.4-mini` | Yes |
| [Claude](https://console.anthropic.com/settings/keys) | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` | — |
| [Gemini](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` | `gemini-3.5-flash-lite` | — |
| [Grok](https://console.x.ai/) | `XAI_API_KEY` | `grok-4.3` | — |

The [presets](providers.py) depend on account access. Type another model ID and press Enter to override one. Groq and Grok require separate keys. The `openai/gpt-oss-120b` preset uses Groq.

<details>
<summary>Remember a key or set a default model</summary>

VidMind checks the typed key first, then the system credential store, then environment variables. **Clear API key** removes typed input. **Forget saved key** removes a stored credential.

- For system storage, install [keyring](#optional-packages), restart locally and select **Save API key**. This requires an available OS credential store.
- For file configuration, copy [.env.example](.env.example) to `.env` beside `app.py`. Fill in only the keys you use and restart. Keep this plaintext file private. Existing process variables take precedence.
- Set `VIDMIND_PROVIDER` to the preferred provider and use the matching model variable, such as `GROQ_MODEL`. Without a preference, VidMind selects the first provider in the table with an environment key, falling back to Groq.
- Claude, Gemini and Grok also accept `CLAUDE_API_KEY`, `GOOGLE_API_KEY` and `GROK_API_KEY` respectively.

</details>

## Study workflows

### Review one lecture

Use **Find in transcript** for a literal phrase or **AI Chat** for a question. Expand **View retrieved passages** to check citations like `[2]`. Adjust the passage count from 2 to 10 in the sidebar. The default is 5.

- **Study Notes** collects excerpts locally or generates a summary, definitions and revision questions with AI. Notes and quizzes sample up to 16 passages, so a short topic can be missed.
- **Practice Quiz** accepts 1–20 questions. AI mode requests up to five per call and may return fewer distinct questions. Review explanations and source passages, then choose **Try again** to repeat the quiz.
- **Downloads** include the transcript, a full text conversation with evidence, printable HTML chat and [optional PDF notes](#optional-packages). Open the HTML in a browser to print or save as PDF.

### Work across lectures

Research studio starts with a copy of the open lecture, if available. Under **Sources**, add a YouTube URL, named transcript or current lecture. Changing this independent collection clears the current result, discussion and frame descriptions.

In **Run**, pick an agent and a teaching style, then click **Run workflow**. Styles include beginner, advanced, research, interview and GATE preparation.

| Agent | Example |
| --- | --- |
| **Auto** or **Tutor** | “Why might keyword search miss a relevant passage?” Auto selects a task. Tutor answers directly from retrieved evidence. |
| **Compare** | “How do these two lectures explain embeddings?” Add at least two sources. Check any warnings about missing evidence. |
| **Notes**, **Quiz**, **Cards** or **Graph** | Focus on “ranking methods” or leave the field blank to sample up to 18 passages across the collection. |
| **Visual** | “Which part of the diagram corresponds to the retrieval step?” Describe a frame in **Media** first. |

**Progress** tracks research quiz accuracy and missed questions for the session. Export the latest result as Markdown or JSON before the next run. Research notes also have a printable HTML version.

### Add audio or a slide

In **Research studio → Media**, use Groq or OpenAI to transcribe a recorded question into the **Run** field. Uploading an MP3, WAV or M4A file up to 20 MB instead adds its transcript as a source without timestamps.

For slides, upload a PNG or JPEG, or [install OpenCV](#optional-packages) and extract one frame from a local MP4 at a chosen second. Select an image-capable model and click **Read slide and diagram**. The **Visual** agent uses that description alongside the transcript. VidMind does not scan the entire video or automatically align slides with captions.

## How retrieval works

Retrieval-augmented generation (RAG) starts by splitting transcripts into numbered passages and ranking them for a question. Local search shows the matches. AI mode also sends selected passages to a model to generate an answer.

| Stage | Lecture studio | Research studio |
| --- | --- | --- |
| Split | Up to 520 characters for captions or 320 for pasted text. Caption windows also split at 45 seconds from their start. | Direct imports use 210-character windows. Imported lectures retain their original windows. Semantic mode can merge adjacent windows. |
| Rank | Character TF-IDF matches short text fragments. Hybrid mode combines 35% TF-IDF with 65% multilingual MiniLM similarity using FAISS. | Reciprocal rank fusion combines BM25 word matches with the lecture index. An optional cross-encoder reranks up to 24 candidates. A diversity penalty reduces repetition. |
| Check | The prompt requests prose citations. Quiz validation checks options, answer indices and source IDs. | LangGraph coordinates evidence checks, a possible retry, citation or structure validation and review by the same model. |

A focused **Tutor** request follows this path.

```mermaid
flowchart TD
    Q["Question"] --> R["Expand query and retrieve passages"]
    R --> G{"Useful evidence?"}
    G -->|Yes| A["Draft an answer"]
    G -->|First miss| B["Broaden the search"]
    B --> R
    G -->|Second miss| S["Report insufficient evidence"]
    A --> C{"Valid passage IDs?"}
    C -->|Yes| V{"Model review passed?"}
    C -->|No| W["Withhold answer"]
    V -->|No| W
    V -->|Yes| D["Show answer and evidence"]
```

Tutor typically uses four model calls. **Auto** adds one for routing and a retry can add two more. Each run shows the steps, time and call count. Check the passages yourself, since the same model can overlook errors in its own answer.

## Optional packages

Stop the app, install only the extras you need and restart it. The commands below use PowerShell. On macOS or Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

| Feature | Install in the project environment |
| --- | --- |
| Hybrid search, semantic windows and reranking | `.\.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt` |
| MP4 frame extraction | `.\.venv\Scripts\python.exe -m pip install -r requirements-video.txt` |
| Lecture notes PDF | `.\.venv\Scripts\python.exe -m pip install fpdf2 uharfbuzz` |
| Save API keys in the system credential store | `.\.venv\Scripts\python.exe -m pip install keyring` |

For lecture search, select **Hybrid · FAISS + keyword** and reopen the lecture. In Research studio, choose a semantic option under **Retrieval**. The first use downloads model weights. Both the encoder and optional reranker run on CPU.

PDF export needs a supported font such as Segoe UI, Arial or DejaVu Sans. Hindi text also needs a Devanagari font such as Nirmala UI or Noto Sans Devanagari.

## Data and privacy

- Use VidMind on localhost. Anyone with access to a shared instance could use credentials configured on the server.
- Pasted text and local search work without a generation API. Loading YouTube captions contacts YouTube. AI requests can include questions, selected passages, short source samples, up to two recent turns and material submitted for review. Transcription and slide reading send the chosen media to the selected provider.
- Providers have separate conversation context and frame descriptions. Models from the same provider share context. The lecture and collection remain available when switching providers, so a new request can send excerpts to the newly selected service.
- **Download your work before refreshing.** The app keeps study data in session memory. Opening another lecture resets its chat, notes and quiz.

## Evaluation

Run these checks from the project folder using the same Python environment as the app.

```powershell
.\.venv\Scripts\python.exe evaluate.py
.\.venv\Scripts\python.exe -m unittest -v
```

[evaluate.py](evaluate.py) searches eight passages from [sample.py](sample.py) locally. Six questions have a designated target passage. Three are unrelated to the material.

| Retrieval check | Lecture | Research |
| --- | ---: | ---: |
| Target ranked first | 5/6 | 6/6 |
| Target in the first five | 6/6 | 6/6 |
| Unrelated question returned no matches | 0/3 | 0/3 |

For “How does RAG work?” Lecture studio ranked hybrid retrieval first. Research studio ranked the definition first. Both returned matches for all three unrelated questions. **A match alone does not show that a question is answerable.** This sample measures retrieval only. See [ANALYSIS.md](ANALYSIS.md) for the questions and proposed experiments.

> **Test status** · The index, provider adapter and LangGraph checks pass in a clean Python 3.12 environment. Several Streamlit tests still expect a preloaded sample and old shortcut buttons. The full suite currently fails on those assumptions. Provider tests use simulated responses.

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| Chat is disabled | Fetch a video or open pasted text first. |
| Captions are unavailable | Choose **Paste text**. A failed fetch leaves the previous lecture open. |
| Local results are weak | Try terms in the caption language, narrow the question or enable hybrid search. |
| API request fails | Check credentials and access for 401/403, model ID and input for 400/404, billing for 402 and quota for 429. Lecture chat falls back to local matches. VidMind never switches providers automatically. |
| NumPy binary incompatibility | Start from a fresh project folder and run the launcher or manual setup to isolate compiled dependencies. |

## Code guide

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Streamlit entry point, lecture state, chat, quizzes, exports and credential controls |
| [engine.py](engine.py) | YouTube captions, passage boundaries, retrieval, prompts and quiz validation |
| [studio.py](studio.py) | Source collections, media, research results and progress |
| [agents.py](agents.py) | Multi-source ranking and the LangGraph workflow |
| [providers.py](providers.py) | Provider settings, HTTP requests, response parsing and errors |
| [test_app.py](test_app.py), [test_providers.py](test_providers.py), [test_studio.py](test_studio.py) | Interface, provider and workflow tests |

Built by [Himanshu Mourya](https://github.com/Mouryahimanshu).
