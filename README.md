<h1 align="center"><a href="https://vidmind-ai.streamlit.app/">
  <img src="docs/images/vidmind.png" width="100%" alt="VidMind · AI Learning Studio — Find the moment that answers your question. Open the live app.">
</a></h1>

<p align="center">
  <strong><a href="https://vidmind-ai.streamlit.app/">Open the live app</a></strong>
  &nbsp; · &nbsp; <a href="#try-it-without-an-api-key">Try the demo</a>
  &nbsp; · &nbsp; <a href="#inside-the-retrieval-pipeline">Architecture</a>
  &nbsp; · &nbsp; <a href="#retrieval-results">Results</a>
  &nbsp; · &nbsp; <a href="#run-locally">Run locally</a>
</p>

**VidMind** turns YouTube captions and transcripts into a searchable study workspace. Ask a question, inspect the passage that answers it, then use the same material to make revision notes or a practice quiz.

Built with **Python, Streamlit and LangGraph**, VidMind supports retrieval-augmented generation (RAG) in English, Hindi and Hinglish. You can also search, collect excerpts and practise recall **without an API key**.

[![Lecture studio showing a five-passage transcript and the first match for a question about hybrid retrieval at 02:30](docs/images/lecture-studio.png)](https://vidmind-ai.streamlit.app/)

<p align="center"><em>Lecture studio · The top match is passage 4 at 02:30. The matching excerpt appears beside the lecture source.</em></p>

## Try it without an API key

1. Open [vidmind-ai.streamlit.app](https://vidmind-ai.streamlit.app/). In **Lecture studio**, leave **Use AI** off and choose **Paste text**.
2. Copy the five lines below. Keep **Local · keyword** selected and click **Open lecture**.

```text
00:00 A search engine starts with a question and a collection of passages. The goal is to find the passage that helps answer the question.
00:50 Keyword search is useful for exact terms, such as a function name or an error code.
01:40 Semantic search compares embeddings. It can match related ideas even when the words differ.
02:30 Hybrid retrieval combines keyword and semantic scores. It can find exact terms and related ideas in the same search.
03:20 A language model can use retrieved passages to write a response. Check each citation against the original lecture.
```

3. In **AI Chat**, ask **What does hybrid retrieval combine?** Expand **View retrieved passages**.

> **Passage 4 · 02:30**  
> Hybrid retrieval combines keyword and semantic scores. It can find exact terms and related ideas in the same search.

4. Choose **Study Notes → Collect key excerpts → Download notes (PDF)**, or **Practice Quiz → Create quiz** to test your recall.

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Study Notes</strong><br>
      <sub>Check each excerpt against its timestamp.</sub><br><br>
      <a href="docs/images/notes.png"><img src="docs/images/notes.png" width="100%" alt="Five revision excerpts with timestamps and the Download notes PDF button"></a>
    </td>
    <td width="50%" valign="top">
      <strong>Practice Quiz</strong><br>
      <sub>Choose the question count and fill in a missing term.</sub><br><br>
      <a href="docs/images/quiz.png"><img src="docs/images/quiz.png" width="100%" alt="A five-question practice quiz with the first fill-in-the-blank exercise"></a>
    </td>
  </tr>
</table>

**Bring your own lecture.** Select **YouTube**, enter a link or video ID, choose a caption language and click **Fetch video and transcript**. Follow a timestamp to replay the relevant section. If YouTube blocks a cloud request, choose **Paste text** and upload a UTF-8 `.srt`, `.vtt` or `.txt` file. You can also paste the transcript directly.

## Two ways to study

| Workspace | Without a generation API | With AI enabled |
| --- | --- | --- |
| **Lecture studio** | Search one transcript, inspect matching passages, collect excerpts and try missing-word questions. | Ask follow-ups with source references, generate structured notes and answer multiple-choice questions with explanations. |
| **Research studio** | Search up to five sources at once and see which lecture each passage came from. | Compare explanations, make flashcards or a concept graph, and review quiz results in **Progress**. |

<details>
<summary><strong>Explore Research studio</strong> · See the search results and try a comparison</summary>

After opening the example, switch to **Research studio → Run**. Enter `hybrid retrieval` and click **Search only**. Check **Retrieved evidence** and the model call count.

<img src="docs/images/research-studio.png" width="100%" alt="Research studio performing a local search for hybrid retrieval with zero model calls and expandable evidence">

For a comparison, add another lecture under **Sources**, enable AI and choose **Compare**. Ask *How do the two lectures explain embeddings, and what example does each use?* Check whether both sources appear in the evidence.

**Research tools** include Auto, Tutor, Compare, Notes, Quiz, Cards, Graph and Visual. Choose a teaching style such as beginner, research or GATE preparation. Export a result as Markdown or JSON before the next run.

</details>

<details>
<summary><strong>Study with audio, a slide or a video frame</strong></summary>

In **Research studio → Media**, record a question or upload an MP3, WAV or M4A file up to 20 MB for transcription with Groq or OpenAI. A recording fills the question field. An uploaded audio file becomes a text source.

Upload a PNG or JPEG slide, or use the optional OpenCV package to extract one frame from an MP4. An image-capable model describes the selected image. The **Visual** workflow uses that description alongside transcript evidence. Video frames are selected manually.

</details>

## Inside the retrieval pipeline

VidMind keeps retrieval separate from generation. With AI off, the ranked passages are the result. With AI on, the selected model receives excerpts to compose a response.

| Stage | Lecture studio | Research studio |
| --- | --- | --- |
| Prepare | Group captions into numbered passages, retaining their start times. | Build a collection with a source label for each passage. |
| Retrieve | Match character sequences with TF-IDF. Optional hybrid search combines 35% keyword similarity and 65% multilingual MiniLM similarity with FAISS. | Combine BM25 and the lecture index using reciprocal rank fusion. An optional cross-encoder reranks up to 24 candidates. A diversity penalty reduces repetition. |
| Inspect | Display source passages beside the answer. | Show the search queries, evidence, workflow steps, elapsed time and model call count. |

**How a Research studio Tutor request works**

```mermaid
flowchart TD
    Q["Question and recent context"] --> R["Expand the query and rank passages"]
    R --> G{"Useful evidence?"}
    G -->|Yes| D["Draft an answer with citations"]
    G -->|First miss| B["Broaden the search once"]
    B --> R
    G -->|Second miss| S["Report insufficient evidence"]
    D --> C{"Cited IDs in retrieved passages?"}
    C -->|Yes| V{"Model review passed?"}
    C -->|No| H["Withhold the answer"]
    V -->|No| H
    V -->|Yes| A["Show the answer and sources"]
```

A valid passage number tells you where to look. It cannot prove a claim is correct. The same model drafts and reviews the answer, so open the cited passage when accuracy matters.

## Retrieval results

[The evaluation script](evaluate.py) ranks **eight sample passages** for six questions with a known target and three unrelated questions. It runs locally without a language model.

| Check | Lecture studio | Research studio |
| --- | ---: | ---: |
| Correct passage ranked first | 5/6 | 6/6 |
| Correct passage in the top five | 6/6 | 6/6 |
| Unrelated question returned no matches | 0/3 | 0/3 |

For *How does RAG work?*, Lecture studio ranked the passage on hybrid retrieval first. Research studio put the definition first. Both returned passages for all three unrelated questions, including *Who won the World Cup?*

This small test measures ranking only. A useful next experiment is to tune a rejection threshold on a larger set of English and Hindi lectures, then check how often it discards a correct answer. [Read the evaluation notes](ANALYSIS.md#reproducible-retrieval-check).

## Run locally

Use **Python 3.12**. Clone the repository or [download the source](https://github.com/Mouryahimanshu/VidMind/archive/refs/heads/main.zip).

```sh
git clone https://github.com/Mouryahimanshu/VidMind.git
cd VidMind
```

On **Windows**, double-click [Start.bat](Start.bat). It creates a virtual environment on the first run and reuses it later. For a manual setup, use the commands below.

<details>
<summary>Windows · PowerShell</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

</details>

<details>
<summary>macOS and Linux · Terminal</summary>

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address localhost
```

</details>

Open [localhost:8501](http://localhost:8501) or the address shown in the terminal. On subsequent runs, only the last command is needed.

### AI providers and API keys

Select a provider and model in the sidebar. Enter the matching key, choose a storage option, then enable **Use AI**. **Test connection** sends a short request to the provider. Usage charges may apply.

| Provider | Local environment variable | Audio transcription |
| --- | --- | --- |
| [Groq](https://console.groq.com/keys) | `GROQ_API_KEY` | Yes |
| [OpenAI](https://platform.openai.com/api-keys) | `OPENAI_API_KEY` | Yes |
| [Claude](https://console.anthropic.com/settings/keys) | `ANTHROPIC_API_KEY` | — |
| [Gemini](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` | — |
| [Grok](https://console.x.ai/) | `XAI_API_KEY` | — |

- **Guest session** · A temporary key clears on refresh. The selected provider determines which key is used.
- **Google account** · On deployments with [Google sign-in configured](GOOGLE_SETUP.md), sign in before studying and choose **Save to Google account**. VidMind encrypts keys in the user's Google Drive app-data folder. The app server can decrypt them for provider requests. Use **Manage saved key → Forget saved key** to remove one.
- **Personal computer** · For a private local setup, copy [.env.example](.env.example) to `.env` and fill in only the keys you use. An optional OS credential store is available on localhost with `keyring` when account storage is off.

> [!IMPORTANT]
> On the hosted demo, local search runs on the Streamlit server. For private transcripts, run VidMind on your own machine with AI off. AI requests can send selected passages, questions, recent conversation and submitted media to the chosen provider. Download your work before refreshing. Account key storage does not sync study sessions.

<details>
<summary><strong>Optional dependencies and exports</strong></summary>

Run these commands in your activated project environment, then restart VidMind.

| Feature | Command |
| --- | --- |
| Semantic search, FAISS and reranking | `python -m pip install -r requirements-semantic.txt` |
| Frame extraction from MP4 | `python -m pip install -r requirements-video.txt` |
| Local OS credential store | `python -m pip install keyring` |

Select **Hybrid · FAISS + keyword** and reopen the lecture to rebuild the index. The first use downloads model weights.

[Base requirements](requirements.txt) include `fpdf2` and `uharfbuzz` for PDF notes. Install a compatible font for your language, such as Noto Sans Devanagari for Hindi. You can also download the conversation as text or print the readable HTML chat to PDF.

</details>

<details>
<summary><strong>Deploy to Streamlit Community Cloud</strong></summary>

1. Fork the repository. In [Community Cloud](https://share.streamlit.io/), create an app from the fork, select `main` and set the entry point to `app.py`. Choose Python 3.12.
2. Keep [requirements.txt](requirements.txt) and [packages.txt](packages.txt) at the repository root for Python dependencies and fonts. Deploy the app and try the transcript example above.
3. Optionally follow [Google account setup](GOOGLE_SETUP.md) for persistent keys. Use your own deployment URL in the OAuth callback. Keep all secrets out of Git. A shared server-level AI key can let visitors spend your quota.
4. For a caption fallback, optionally set `SUPADATA_API_KEY` in Streamlit Secrets. A blocked request can then send the video URL to Supadata and use credits. Pasted transcripts work without this service.

</details>

<details>
<summary><strong>Troubleshooting</strong></summary>

| Symptom | What to try |
| --- | --- |
| Chat input is disabled | Fetch a video or open a transcript first. |
| YouTube works on localhost but returns <code>RequestBlocked</code> in the cloud | Upload captions under <strong>Paste text</strong>. Changing the language model cannot unblock YouTube's caption request. |
| A provider request fails | Check the key, model access and quota. The lecture chat can fall back to local matches. |
| Search misses a concept | Ask in the caption language or enable hybrid search and reopen the lecture. |
| The PDF is missing Hindi characters | Check <code>uharfbuzz</code> and the Devanagari font on the machine running Streamlit. |

</details>

<details>
<summary><strong>Tests and code guide</strong></summary>

Run from an activated project environment.

```sh
python -m unittest discover -v
python evaluate.py
```

The automated tests simulate external services. Live Google sign-in and storage require the [deployment checks](GOOGLE_SETUP.md#3-verify-persistence).

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Streamlit interface, lecture state, chat, quizzes and PDF export |
| [engine.py](engine.py) | Caption loading, passage boundaries, indexing and retrieval |
| [studio.py](studio.py) | Research interface, media inputs and learning progress |
| [agents.py](agents.py) | Multi-source ranking, LangGraph routing and evidence checks |
| [providers.py](providers.py) | Model selection and provider requests |
| [account_keys.py](account_keys.py) | Optional Google identity checks and encrypted key storage |
| [sample.py](sample.py) and [evaluate.py](evaluate.py) | Sample passages and reproducible retrieval checks |

</details>

---

<p align="center">
  Built by <strong><a href="https://github.com/Mouryahimanshu">Himanshu Mourya</a></strong><br>
  M.Tech · Computer Science and Information Security · NIT Calicut<br><br>
  <strong><a href="https://vidmind-ai.streamlit.app/">Try VidMind</a></strong>
  &nbsp; · &nbsp; <a href="https://github.com/Mouryahimanshu/VidMind/issues">Report an issue</a>
</p>
