# VidMind code review and retrieval check

**Scope.** The uploaded project contains 14 files. Its two Streamlit workspaces already include local retrieval, a LangGraph workflow and optional media processing. The main integration issue was that the lecture engine, research workflow and media controls each called Groq independently. A single configurable generation layer now serves both workspaces.

## What happens to a question

| Stage | Lecture studio | Research studio |
| --- | --- | --- |
| Ingestion | YouTube captions, pasted text or sample. Caption windows normally hold up to 520 characters and start a new window at a 45-second gap from the window start. | Up to five sources. Direct imports use 210-character windows. The current lecture keeps its original windows. |
| Indexing | Character TF-IDF with 2–4 character sequences. Optional FAISS uses normalized multilingual MiniLM embeddings. | BM25 plus the lecture index. Optional semantic grouping merges adjacent windows. |
| Retrieval | The default is five passages. Short follow-ups can use the previous question. Overview requests or no matches in AI mode use a spaced sample of up to 16 passages. | The model can suggest two extra queries. Reciprocal rank fusion combines results. The best 24 candidates can be reranked. A diversity penalty reduces repetition. |
| Generation | One request per AI chat, notes or quiz action. The local fallback returns excerpts or recall prompts. | LangGraph routes the task, retrieves passages, checks evidence, retries once if needed, composes the result and reviews it. An unfocused study task samples up to 18 passages. |
| Checking | Quiz structure, four options, answer range and source IDs are validated. Prose citations are requested in the prompt. | Prose must cite retrieved passage numbers or a valid visual context. Structured outputs are checked before the same model reviews the answer. |
| Storage | Session memory with optional downloads. | A separate collection, results, discussion and quiz scores in the same session. |

**Cost implications.** A successful Tutor request usually costs four model calls for query expansion, evidence grading, generation and review. Auto adds a routing call. One corrective retrieval and regrade can bring the total to seven. Unfocused Notes, Quiz, Cards and Graph usually need two calls. Search only uses zero generation calls. Model switching does not rebuild the index or change the embedding model.

## Changes and why they matter

- The sidebar selects the API service, model, language and key. Simple HTTPS requests replace two separate Groq client dependencies. Each provider has a fixed destination and its own authentication headers. The connection test sends only a synthetic prompt.
- Model-specific parsers extract text from completed responses, ignoring separate reasoning blocks. Network failures and rate limits produce concise messages. Error bodies are excluded from the UI. No second provider receives an automatic retry.
- Conversation context and frame descriptions are scoped to the selected provider. Outputs carry their model labels. The collection is intentionally shared, so running a new provider on existing sources sends selected excerpts to that provider.
- The original Compare branch chose the first window of any source missing from its ranked candidates. That could introduce irrelevant evidence. Compare now flags uncovered sources and checks that two lectures are present even when Auto selects it. A missing candidate indicates a retrieval gap. The lecture may still cover that topic.
- The previous verifier accepted any answer starting with PASS. The revised grader and verifier require the requested verdict, allowing trailing periods or exclamation marks. A reply such as “PASS with errors” is rejected.
- The Windows launcher compares the dependency list to the last successful install so an existing installation can detect a changed requirements file.

## Reproducible retrieval check

Run `python evaluate.py` with the project environment. The script uses eight sample passages, six questions with a manually chosen target passage, and three unrelated questions. It uses the default local retrieval paths with no history, query expansion, reranker, semantic model or external API. Passage IDs start at one.

| Question | Expected ID | Lecture top result | Research top result |
| --- | ---: | ---: | ---: |
| How does RAG work? | 3 | 6 | 3 |
| Why keep timestamps? | 4 | 4 | 4 |
| Explain hybrid retrieval | 6 | 6 | 6 |
| What do embeddings represent? | 5 | 5 | 5 |
| How can we evaluate retrieval? | 7 | 7 | 7 |
| What should happen if evidence is missing? | 8 | 8 | 8 |

| Metric | Lecture | Research |
| --- | ---: | ---: |
| Expected passage ranked first | 5/6 | 6/6 |
| Expected passage among the first five | 6/6 | 6/6 |
| Unrelated questions returning zero passages | 0/3 | 0/3 |

The first question illustrates why rank matters. Lecture search placed a passage on hybrid retrieval ahead of the RAG definition. Research search ranked the definition first. Both searches returned five passages for each unrelated question about quantum computers, France and the World Cup. A retrieved passage does not establish answerability. These nine examples measure retrieval only. They cannot rank the providers or predict accuracy on real lectures.

## Remaining limitations and next experiments

1. **Evidence quality.** Lecture prose lacks the research workflow's citation checks. A valid source number is also insufficient to establish a claim. First build a larger evaluation set with English, Hindi and Hinglish questions, timestamps and deliberately unanswerable queries. Compare retrieval rank, answer support and abstention before tuning thresholds.
2. **Provider comparison.** Use the same fixed source, question, passages, language and style. Record the model ID, latency, API calls, correct citations and unsupported claims. Evaluate a second set of full research runs separately because each model may generate different search queries.
3. **Long lectures and media.** Spaced sampling can miss a short topic. Text splitting can cut a word, and the semantic encoder can truncate long windows. The visual workflow reads a single chosen frame. It cannot follow an entire video or align a frame to its transcript automatically.
4. **Deployment.** This is a personal localhost application. Any visitor with access to a shared deployment could use configured server keys. Review authentication, spending limits, data retention and handling of untrusted content before hosting. Prompt instructions and self-review can fail. Check the evidence before using generated study material.

## Verification boundary

The base dependencies installed in a clean Python 3.12 environment on Linux. Dependency checks and the local Streamlit health check passed. The 16 automated tests cover local study, simulated captions, research routing and validation, all five provider request formats, slide payloads, two transcription routes, provider switching and error handling. API responses were simulated. Windows launcher execution, live accounts, live YouTube access, optional model downloads and MP4 decoding were outside these tests.

## API references

- [OpenAI Responses and images](https://developers.openai.com/api/docs/guides/images-vision) and [speech to text](https://developers.openai.com/api/docs/guides/speech-to-text)
- [Anthropic models](https://platform.claude.com/docs/en/models/overview) and [vision](https://platform.claude.com/docs/en/build-with-claude/vision)
- [Gemini generateContent](https://ai.google.dev/api/generate-content) and [model catalog](https://ai.google.dev/gemini-api/docs/models)
- [Grok Responses](https://docs.grok.com/developers/model-capabilities/text/generate-text) and [image inputs](https://docs.grok.com/developers/model-capabilities/images/understanding)
- [Groq models](https://console.groq.com/docs/models), [vision](https://console.groq.com/docs/vision) and [speech](https://console.groq.com/docs/speech-to-text)
