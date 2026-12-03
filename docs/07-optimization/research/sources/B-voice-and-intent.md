# Research B — Voice and intent (technology scouting)

> Working notes of the technology scouting of 3 Dec 2026. **Research, not reviewed; proposals for the optimization backlog.** Written by a research agent from public pages; nothing was cloned, installed or run. The pages were read through a tool that extracts text, so wording was not always seen character by character. Kept as the source of [../A-landscape.md](../A-landscape.md) and [../B-ranking.md](../B-ranking.md).

Date checked for every item: **3 Dec 2026**. Read-only web research; nothing was cloned, installed or run.

## How to read this file

- Each claim carries one marker and its source: `[verified 3 Dec 2026: URL]`, `[unverified claim 3 Dec 2026: URL]` or `[assumption 3 Dec 2026]`.
- **verified** = the fact was on the primary page (the project's own repository, model card or vendor documentation) when fetched today. **unverified claim** = secondary source, vendor blog, or search snippet. **assumption** = inference of this report.
- Method limit: pages were read through a fetch tool that converts the page to text and extracts answers; one PDF (the paper on the incremental-unit model) was read page by page. GitHub main pages did not expose the release list, so releases were read from each `/releases/latest` page; those pages show day and month but **not the year** (the year 2026 is an assumption wherever a release date is given without a year).
- Star counts are rounded as shown on the page.

---

## 1. Speech-to-text, local

### B1. whisper.cpp
- URL: https://github.com/ggml-org/whisper.cpp
- Licence: MIT (code) `[verified 3 Dec 2026: https://github.com/ggml-org/whisper.cpp]`. Model weights are OpenAI Whisper weights converted to ggml; their licence was not read today `[assumption 3 Dec 2026]`.
- Maturity: about 55.8k stars, no archive notice `[verified 3 Dec 2026: https://github.com/ggml-org/whisper.cpp]`; latest release v1.9.6, published 23 November (year not shown) `[verified 3 Dec 2026: https://github.com/ggml-org/whisper.cpp/releases/latest]`.
- Facts: Windows is supported (MSVC and MinGW); GPU backends include CUDA and Vulkan; a real-time example (`whisper-stream`, needs SDL2) samples the audio every half second; VAD is available through a `--vad` flag with a separate VAD model such as Silero `[verified 3 Dec 2026: https://github.com/ggml-org/whisper.cpp]`.
- Access: none / local.
- Fit: a native binary or library without a Python GPU stack; good when the server shall only start a subprocess or a small local HTTP server. German is covered by the multilingual Whisper models `[assumption 3 Dec 2026]` (the README did not list languages).
- Main risk: Whisper is not a true streaming model; "streaming" is repeated decoding of a sliding window, so partial text changes and latency depends on the hardware `[assumption 3 Dec 2026]`.

### B2. faster-whisper, and the streaming wrappers RealtimeSTT and WhisperLive
- URLs: https://github.com/SYSTRAN/faster-whisper , https://github.com/KoljaB/RealtimeSTT , https://github.com/collabora/WhisperLive
- faster-whisper: MIT; about 27.2k stars; no archive notice; Python 3.9 or later; GPU needs CUDA 12 and cuDNN 9; Silero VAD is integrated (`vad_filter=True`); the page does not claim streaming for the library itself and points to third-party projects for that `[verified 3 Dec 2026: https://github.com/SYSTRAN/faster-whisper]`. Latest release 1.2.1, published 31 October (year not shown) `[verified 3 Dec 2026: https://github.com/SYSTRAN/faster-whisper/releases/latest]`.
- Published benchmark on the repository page: 13 minutes of audio, model `small`, CPU Intel Core i7-12700K with 8 threads, int8: 1 min 42 s (51 s with batch size 8); `large-v2` on an RTX 3070 Ti, fp16: 1 min 03 s `[verified 3 Dec 2026: https://github.com/SYSTRAN/faster-whisper]`.
- RealtimeSTT: Apache-2.0 for its own code (releases up to 1.1.2 were MIT); about 10.3k stars; README describes version 1.2.0; VAD through WebRTC VAD and Silero VAD; wake word through Porcupine or openWakeWord; default engine faster-whisper, further engines include whisper.cpp, Moonshine, sherpa-onnx and Parakeet; offers real-time and final transcription callbacks and a FastAPI server; no maintenance notice on the page today `[verified 3 Dec 2026: https://github.com/KoljaB/RealtimeSTT]`.
- WhisperLive: MIT; about 4.4k stars; backends faster_whisper, TensorRT, OpenVINO; a WebSocket server that accepts 16 kHz mono PCM and returns partial and committed transcripts through callbacks; optional server-side VAD `[verified 3 Dec 2026: https://github.com/collabora/WhisperLive]`.
- Access: none / local.
- Fit: the shortest path in a Python server: faster-whisper for the final transcript of a push-to-talk utterance; RealtimeSTT or WhisperLive only if live partial text is wanted.
- Main risk: on a machine without an NVIDIA GPU, only the small models are fast enough for dialogue `[assumption 3 Dec 2026]`; the wrappers are single-maintainer or small-team projects `[assumption 3 Dec 2026]`.

### B3. Moonshine
- URL: https://github.com/moonshine-ai/moonshine
- Licence: MIT for code; the page states the models are MIT in every language and size, **except** legacy non-streaming models for languages other than English, which are under a non-commercial community licence `[verified 3 Dec 2026: https://github.com/moonshine-ai/moonshine]`.
- Maturity: about 11.7k stars; no archive notice `[verified 3 Dec 2026: https://github.com/moonshine-ai/moonshine]`; latest release v0.1.6, published 6 November (year not shown) `[verified 3 Dec 2026: https://github.com/moonshine-ai/moonshine/releases/latest]`.
- Facts: speech-to-text languages include English and German; the toolkit is described as optimised for live streaming; one library for Python, JavaScript/WASM, Windows and other platforms; the same page lists text-to-speech for languages including German; no latency numbers are given on the page `[verified 3 Dec 2026: https://github.com/moonshine-ai/moonshine]`.
- Access: none / local.
- Fit: the only candidate found that is designed for streaming, runs on CPU, covers German and also runs in the browser through WASM.
- Main risk: version 0.1.x signals a young API `[assumption 3 Dec 2026]`; German accuracy against Whisper was not checked; the licence of each model file must be read before use because of the exception above.

### B4. NVIDIA Parakeet and Canary
- URLs: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 , https://huggingface.co/nvidia/canary-1b-v2
- Licence: weights CC-BY-4.0 for both `[verified 3 Dec 2026: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3]` `[verified 3 Dec 2026: https://huggingface.co/nvidia/canary-1b-v2]`. Licence of the NeMo toolkit code was not read today.
- Maturity: both released 14 Aug 2025; Parakeet v3 has 600 million parameters, 25 European languages including German with automatic language detection, a chunked streaming script in NeMo, at least 2 GB RAM to load, Linux named as preferred operating system; Canary v2 has about 978 million parameters, the same 25 languages plus translation, and the card does not mention streaming `[verified 3 Dec 2026: same two URLs]`.
- Access: none / local (NeMo, or an ONNX export through sherpa-onnx; the sherpa-onnx README lists a Parakeet TDT 0.6b **v2** export `[verified 3 Dec 2026: https://github.com/k2-fsa/sherpa-onnx]`; whether a v3 export exists there was not checked).
- Fit: high accuracy and speed with an NVIDIA GPU; German included.
- Main risk: NeMo on native Windows is not the documented path (the card prefers Linux) `[verified 3 Dec 2026: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3]`; this conflicts with a Windows 11 host unless a container or the ONNX route is used `[assumption 3 Dec 2026]`.

### B5. sherpa-onnx (and Vosk as the older alternative)
- URLs: https://github.com/k2-fsa/sherpa-onnx , https://github.com/alphacep/vosk-api
- sherpa-onnx: Apache-2.0 (code); about 16.4k stars; no archive notice; streaming and non-streaming speech-to-text, text-to-speech, VAD (Silero) and keyword spotting in one runtime; Windows x64/x86/arm64 and WebAssembly; model lists include Whisper, Parakeet and Moonshine; Piper voices appear in its web demos `[verified 3 Dec 2026: https://github.com/k2-fsa/sherpa-onnx]`. Latest release v2.0.3, published 22 November (year not shown) `[verified 3 Dec 2026: https://github.com/k2-fsa/sherpa-onnx/releases/latest]`. Each model keeps its own licence `[assumption 3 Dec 2026]`.
- Vosk: Apache-2.0; about 15.3k stars; no archive notice; more than 20 languages including German; streaming API; small models of about 50 MB `[verified 3 Dec 2026: https://github.com/alphacep/vosk-api]`. Release and last commit dates were not visible.
- Access: none / local.
- Fit: sherpa-onnx is the one-runtime option (STT, TTS, VAD, keyword spotting, no PyTorch) on Windows; Vosk gives true streaming on weak hardware.
- Main risk: sherpa-onnx — many models and options, documentation spread over several sites `[assumption 3 Dec 2026]`. Vosk — accuracy below current Whisper-class models `[assumption 3 Dec 2026]`.

### B6. In the browser: Web Speech API and WASM/WebGPU models (transformers.js)
- URLs: https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition , https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API , https://github.com/huggingface/transformers.js
- Web Speech API recognition: marked "Limited availability", not Baseline; on some browsers the default engine is server-based and the audio is sent to a web service; `processLocally = true` requires on-device recognition, with `SpeechRecognition.available()` and `install()` for a one-time language pack; if the pack is missing, `start()` fails with `service-not-allowed`; `interimResults` yields results with `isFinal` false; `continuous` defaults to single result `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition]` `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API]`.
- Which browsers: partial support in Chrome (25 and later) and Safari (14.1 and later), disabled by default in Firefox, listed as not supported in Edge `[unverified claim 3 Dec 2026: https://caniuse.com/speech-recognition]`. Which browsers implement the on-device mode and for which languages (German?) is **not** stated on MDN and could not be verified.
- transformers.js: Apache-2.0; about 16.5k stars; runs models on CPU through WASM by default and on GPU with `device: 'webgpu'`; automatic speech recognition and text-to-speech are listed tasks; WebGPU is called experimental in many browsers `[verified 3 Dec 2026: https://github.com/huggingface/transformers.js]`. That Whisper models run in it is `[unverified claim 3 Dec 2026: https://github.com/huggingface/transformers.js]` (the model list was truncated in the fetch).
- Licence: browser API — none (browser feature); transformers.js — Apache-2.0, model licences separate.
- Access: none; the browser's server engine needs no key but is a third-party service.
- Fit: zero-install prototype for English in Chrome; the WASM route keeps audio local without a Python audio stack.
- Main risk: with the default engine the audio leaves the machine to the browser vendor, without a contract or a retention setting of the application; behaviour differs per browser.

---

## 2. Speech-to-text, hosted (B7)

| Service | Streaming partial results | Price (order of magnitude) | Data-use terms read today |
|---|---|---|---|
| Deepgram | Interim results with `is_final`; endpointing sets `speech_final`; Flux model emits turn events `[verified 3 Dec 2026: https://developers.deepgram.com/docs/interim-results]` `[verified 3 Dec 2026: https://developers.deepgram.com/docs/endpointing]` | Streaming Nova-3 0.0048 to 0.0058 USD/min, Flux 0.0065 to 0.0078 USD/min; 200 USD free credit `[verified 3 Dec 2026: https://deepgram.com/pricing]` | Model-improvement programme is opt-out; `mip_opt_out=true` excludes a request, and opted-out data is kept only as long as needed to process it `[verified 3 Dec 2026: https://developers.deepgram.com/docs/the-deepgram-model-improvement-partnership-program]` |
| AssemblyAI | `Turn` messages; each one supersedes the previous; `end_of_turn` true marks the final `[verified 3 Dec 2026: https://www.assemblyai.com/docs/universal-streaming/turn-detection]` | Streaming 0.30 USD per hour of open session (idle time counts); 50 USD free credit `[verified 3 Dec 2026: https://www.assemblyai.com/pricing]` | Not stated on the pricing page; EU data residency listed at the same price `[verified 3 Dec 2026: https://www.assemblyai.com/pricing]`. German for general streaming: not confirmed on the page. |
| OpenAI | Realtime transcription with delta events and a completed event; the recommended model does not support server VAD, so the client detects end of speech and commits `[verified 3 Dec 2026: https://developers.openai.com/api/docs/guides/realtime-transcription]` | 0.003 to 0.006 USD/min depending on model `[verified 3 Dec 2026: https://developers.openai.com/api/docs/pricing]` | API data not used for training by default; abuse logs up to 30 days; audio endpoints eligible for zero data retention `[verified 3 Dec 2026: https://developers.openai.com/api/docs/guides/your-data]` |
| ElevenLabs Scribe | Realtime models over WebSocket with partial and committed transcripts and turn prediction; 90+ languages including German `[verified 3 Dec 2026: https://elevenlabs.io/docs/overview/capabilities/speech-to-text]` | Realtime 0.22 USD/hour, batch 0.20 USD/hour; free tier 2.5 hours realtime `[verified 3 Dec 2026: https://elevenlabs.io/pricing/api]` | Not stated on the pages read; "Zero Retention Mode" is mentioned only for the medical model `[verified 3 Dec 2026: https://elevenlabs.io/pricing/api]` |
| Azure Speech | `Recognizing` (intermediate) and `Recognized` (final) events; segmentation silence timeout 100 to 5000 ms; optional semantic segmentation `[verified 3 Dec 2026: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech]` | Free tier 5 audio hours per month; paid price not rendered in the fetch `[verified 3 Dec 2026: https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/]` | Not read today |
| Google Speech-to-Text | `interim_results`, `is_final`, and a `stability` value from 0.0 to 1.0 for interim results `[verified 3 Dec 2026: https://docs.cloud.google.com/speech-to-text/docs/reference/rpc/google.cloud.speech.v1]` | Not readable today (pricing page did not render) | Not read today |

- Licence: proprietary services. Access: API key of the respective vendor; pay as you go.
- Fit: best partial-result and turn-detection quality with the least local setup; a few US cents per hour of speech for one user.
- Main risk: spoken audio (and with it names of projects and work items) leaves the machine; terms differ per vendor and can change.

---

## 3. Text-to-speech

### B8. Piper (local)
- URLs: https://github.com/rhasspy/piper (old), https://github.com/OHF-Voice/piper1-gpl (current)
- Repository move and licence: the old repository (MIT, about 11.3k stars) was archived on 6 Oct 2025 and states that development has moved to `OHF-Voice/piper1-gpl` `[verified 3 Dec 2026: https://github.com/rhasspy/piper]`. The new repository is **GPL-3.0**, about 6.5k stars, embeds espeak-ng for phonemisation, installs with `pip install piper-tts`, and states that the foundation is looking for maintainers `[verified 3 Dec 2026: https://github.com/OHF-Voice/piper1-gpl]`. Latest release v1.8.0, published 4 September (year not shown) `[verified 3 Dec 2026: https://github.com/OHF-Voice/piper1-gpl/releases/latest]`.
- Voices (weights): downloaded from a separate voice repository on Hugging Face; German (de_DE) voices are listed; each voice has its own model card with licence information and the page warns that some voices have restrictive licences `[verified 3 Dec 2026: https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md]`.
- Access: none / local.
- Fit: fast CPU speech output with German voices; easy to call as a separate process, which also keeps the GPL code outside the application's own code `[assumption 3 Dec 2026]`.
- Main risk: GPL-3.0 obligations if it is linked or redistributed; maintainer search signals an uncertain future; Windows support is not stated on the page.

### B9. Kokoro, and the status of Coqui XTTS (local)
- URLs: https://github.com/hexgrad/kokoro , https://huggingface.co/hexgrad/Kokoro-82M , https://github.com/coqui-ai/TTS , https://github.com/idiap/coqui-ai-TTS , https://huggingface.co/coqui/XTTS-v2
- Kokoro: code Apache-2.0, about 10.5k stars `[verified 3 Dec 2026: https://github.com/hexgrad/kokoro]`; weights Apache-2.0, 82 million parameters, version 1.0 of 27 Jan 2025 `[verified 3 Dec 2026: https://huggingface.co/hexgrad/Kokoro-82M]`. Voice list covers American and British English, Japanese, Mandarin, Spanish, French, Hindi, Italian and Brazilian Portuguese — **no German** `[verified 3 Dec 2026: https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md]`. On Windows espeak-ng is installed from its `.msi` `[verified 3 Dec 2026: https://github.com/hexgrad/kokoro]`.
- Coqui: the original repository (MPL-2.0, about 46.3k stars) shows no archive or shutdown notice today `[verified 3 Dec 2026: https://github.com/coqui-ai/TTS]`; a fork calls the original unmaintained and continues it (MPL-2.0, about 2.4k stars, mentions version 0.27.x) `[verified 3 Dec 2026: https://github.com/idiap/coqui-ai-TTS]`. XTTS-v2 **weights** are under the Coqui Public Model License, 17 languages including German `[verified 3 Dec 2026: https://huggingface.co/coqui/XTTS-v2]`. That this licence is non-commercial and that the company closed is an `[assumption 3 Dec 2026]` from training knowledge, not read today.
- Access: none / local.
- Fit: Kokoro for a pleasant English voice with a permissive licence; not usable for German. XTTS only if German with a cloned voice is wanted and the model licence is acceptable.
- Main risk: Kokoro — no German. XTTS — model licence and no vendor behind it.

### B10. Browser `speechSynthesis` and hosted text-to-speech
- Browser `speechSynthesis`: Baseline, widely available since September 2018; `getVoices()` returns the voices available on the device `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis]`. Licence: none (browser feature). Access: none. German depends on the voices installed in Windows and the browser `[assumption 3 Dec 2026]`; some browser voices are network voices, so text may leave the machine unless a voice with `localService` true is chosen `[assumption 3 Dec 2026]`.
- ElevenLabs: Flash v2.5 with about 100 ms median model latency (excluding network), 32 languages including German; WebSocket input streaming `[verified 3 Dec 2026: https://elevenlabs.io/docs/overview/models]`; 0.04 to 0.08 USD per 1,000 characters; free tier 10,000 to 20,000 characters `[verified 3 Dec 2026: https://elevenlabs.io/pricing/api]`. Access: API key.
- OpenAI: `gpt-4o-mini-tts`, `tts-1`, `tts-1-hd`; streaming by chunked transfer; voices optimised for English but German is supported; the page says all three models shut down on 6 January 2027 and points to the Realtime API; end users must be told the voice is AI-generated `[verified 3 Dec 2026: https://developers.openai.com/api/docs/guides/text-to-speech]`; `tts-1` 15 USD per 1 million characters `[verified 3 Dec 2026: https://developers.openai.com/api/docs/pricing]`. Access: API key.
- Azure: German neural voices exist, for example `de-DE-KatjaNeural` and `de-DE-ConradNeural` `[verified 3 Dec 2026: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts]`; free tier 0.5 million characters per month; paid price not rendered `[verified 3 Dec 2026: https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/]`. Access: Azure subscription key.
- Deepgram Aura-2: 0.030 USD per 1,000 characters `[verified 3 Dec 2026: https://deepgram.com/pricing]`.
- Fit: `speechSynthesis` costs nothing and needs no code on the server — a sound default for version one. Hosted voices sound better and cover German well.
- Main risk: hosted — the spoken text (project data) leaves the machine; OpenAI's speech endpoint models have an announced end date five weeks after today.

---

## 4. B11. Does Anthropic offer speech input or output?

- Messages API: the input content block types listed are text, image, document, search result, thinking, tool use, tool result and server-tool result types, and container upload; **no audio type** appears `[verified 3 Dec 2026: https://platform.claude.com/docs/en/api/messages/create]` (the fetch covered the first two thirds of a long page; the output schema was in the unread part).
- Features overview: lists vision, PDF support, structured outputs, strict tool use, tool use and others; **no speech, audio, speech-to-text or text-to-speech feature** is listed `[verified 3 Dec 2026: https://platform.claude.com/docs/en/build-with-claude/overview]`.
- Claude Code: has "voice dictation" (`/voice`), which is **input only** — speech is transcribed into the prompt; the page says audio is streamed to Anthropic's servers and is not processed locally; it works only with a claude.ai account sign-in and not with an API key or third-party provider; 20 dictation languages including German; Windows is supported `[verified 3 Dec 2026: https://code.claude.com/docs/en/voice-dictation]`. The page describes no spoken output.
- Conclusion: the developer API is text (plus image and document) in, text out; the dictation service of Claude Code is tied to the terminal product and to a claude.ai sign-in and is not an API an application can call `[assumption 3 Dec 2026]`. **Speech-to-text and text-to-speech must come from elsewhere.** Voice features of the consumer Claude apps were not checked.
- Access for the understanding step: API key of Anthropic.
- Data note: API data is not used for training without express permission; the newest model families are "Covered Models" that require 30-day retention `[verified 3 Dec 2026: https://platform.claude.com/docs/en/manage-claude/api-and-data-retention]`.

---

## 5. Voice pipelines, VAD and turn detection

### B12. Pipecat (with Smart Turn)
- URLs: https://github.com/pipecat-ai/pipecat , https://github.com/pipecat-ai/smart-turn , https://docs.pipecat.ai/guides/learn/speech-input
- Licence: BSD-2-Clause; about 17.6k stars; no archive notice; Python 3.11 to 3.14 `[verified 3 Dec 2026: https://github.com/pipecat-ai/pipecat]`; latest release v1.17.0, published 22 November (year not shown) `[verified 3 Dec 2026: https://github.com/pipecat-ai/pipecat/releases/latest]`.
- Facts: Anthropic is a listed LLM service; listed STT services include Whisper, Moonshine, Deepgram, AssemblyAI, ElevenLabs, Azure, Google; listed TTS services include Piper and Kokoro; transports include a FastAPI WebSocket, a small WebRTC transport and local audio; Silero VAD analyser `[verified 3 Dec 2026: https://github.com/pipecat-ai/pipecat]`. Turn handling: VAD `start_secs` and `stop_secs` default to 0.2 s; Smart Turn is the default end-of-turn strategy; interruptions are enabled by default and stop the bot's speech when a user turn starts `[verified 3 Dec 2026: https://docs.pipecat.ai/guides/learn/speech-input]`.
- Smart Turn: BSD-2-Clause for repository and model; version 3.2; audio-based end-of-turn model, 23 languages including German; about 8 MB CPU model; stated to run in as little as 10 ms on some CPUs `[verified 3 Dec 2026: https://github.com/pipecat-ai/smart-turn]`.
- Access: none for the framework; keys only for the services chosen.
- Fit: fits a local Python server and a browser client, mixes local and hosted parts, and already contains VAD, turn detection and barge-in.
- Main risk: a fast-moving framework (version 1.17 already) with a frame-pipeline model to learn; Windows is not mentioned on the page; more than a push-to-talk first version needs.

### B13. LiveKit Agents; Vocode; Home Assistant Assist and Wyoming
- LiveKit Agents: Apache-2.0 for code, a separate LiveKit Model License for the turn-detection models; about 15.4k stars; semantic turn detection with a transformer model; connects to LiveKit Cloud or a self-hosted server; a console mode needs no external server `[verified 3 Dec 2026: https://github.com/livekit/agents]`; latest release 1.9.1, published 2 December (year not shown) `[verified 3 Dec 2026: https://github.com/livekit/agents/releases/latest]`. Turn modes: detector model, realtime model, VAD only, STT endpointing, and **manual (push-to-talk)** with explicit commit or clear of the user turn; adaptive interruption handling and resume after a false interruption `[verified 3 Dec 2026: https://docs.livekit.io/agents/build/turns/]`. Anthropic as an LLM plugin was not named on the repository page (not verified).
  - Fit: strong turn and interruption handling. Risk: needs a WebRTC media server beside the existing Python server — heavy for one user on one machine `[assumption 3 Dec 2026]`.
- Vocode (vocode-core): MIT; about 3.8k stars; integrations include Anthropic, Whisper.cpp, Deepgram `[verified 3 Dec 2026: https://github.com/vocodedev/vocode-core]`; most recent commit on `main` is dated 15 Nov 2024 `[verified 3 Dec 2026: https://github.com/vocodedev/vocode-core/commits/main]`. Risk: appears dormant; not recommended `[assumption 3 Dec 2026]`.
- Home Assistant Assist pipeline: stages wake word, speech-to-text, intent recognition, text-to-speech; events `run-start`, `wake_word-start/end`, `stt-start`, `stt-vad-start`, `stt-vad-end`, `stt-end`, `intent-start`, `intent-progress`, `intent-end`, `tts-start`, `tts-end`, `run-end`, `error` `[verified 3 Dec 2026: https://contributors.home-assistant.io/core/internals/assist-pipelines/]`.
- Wyoming protocol: MIT; about 424 stars; a TCP protocol with JSON-lines headers and PCM payloads; event groups for audio, ASR (also streaming chunks), TTS, wake, VAD and intent; implementations listed for faster-whisper, Vosk, whisper.cpp, Piper, openWakeWord, microWakeWord `[verified 3 Dec 2026: https://github.com/OHF-Voice/wyoming]`.
  - Fit: not a framework to adopt, but a tested **event vocabulary** for the application's own pipeline log. Risk: built around Home Assistant.

### B14. Voice activity detection: Silero VAD and WebRTC VAD
- Silero VAD: MIT; about 10.8k stars; one audio chunk of 30 ms or more is processed in under 1 ms on one CPU thread; model about 2 MB; ONNX available, browser use through ONNX Runtime Web `[verified 3 Dec 2026: https://github.com/snakers4/silero-vad]`; latest release v6.3, published 23 November (year not shown) `[verified 3 Dec 2026: https://github.com/snakers4/silero-vad/releases/latest]`. Note: the fetch reported a badge whose alternative text names a non-commercial licence while the badge and the licence file say MIT; the licence file was not opened separately.
- py-webrtcvad: licence type not named on the page (a LICENSE file exists); about 2.5k stars; version 2.0.10; frames of 10, 20 or 30 ms of 16-bit mono PCM; aggressiveness 0 to 3; no dates visible `[verified 3 Dec 2026: https://github.com/wiseman/py-webrtcvad]`.
- Access: none / local.
- Fit: Silero is the default VAD in faster-whisper, whisper.cpp, sherpa-onnx, Pipecat and LiveKit, so it comes along with any of them. WebRTC VAD is only an energy-style fallback.
- Main risk: VAD alone detects silence, not the end of a thought; a pause in the middle of a sentence ends the turn unless a turn model or push-to-talk is used `[assumption 3 Dec 2026]`.

---

## 6. B15. Wake word, and push-to-talk as the simple alternative

- openWakeWord: code Apache-2.0; **pre-trained models CC BY-NC-SA 4.0** (non-commercial); about 3.0k stars; last release named on the page is v0.6.0 of 11 Feb 2024; English only; on Windows only the ONNX runtime is used; target below 5 % false rejects and below 0.5 false accepts per hour `[verified 3 Dec 2026: https://github.com/dscripka/openWakeWord]`. Access: none / local. Risk: no release for almost three years; model licence.
- Porcupine: repository Apache-2.0; an AccessKey from the vendor's console is required; v4.0.0 of 11 Dec 2025; about 5.0k stars; runs in browsers through WebAssembly, on Windows and in Python; German supported `[verified 3 Dec 2026: https://github.com/Picovoice/porcupine]`. The vendor's FAQ says there are no dedicated free or paid plans for personal or non-commercial use and that the free trial is a one-time offer for enterprise developers `[verified 3 Dec 2026: https://picovoice.ai/docs/faq/general]`. A community thread reports that free-tier keys stop working after 30 June 2026 `[unverified claim 3 Dec 2026: https://community.home-assistant.io/t/fyi-picovoice-confirmed-free-tier-accesskeys-will-stop-working-after-june-30-2026/1012744]`. The pricing page itself returned no text. Access: AccessKey of Picovoice. Risk: access terms for a single private user are unclear and seem to have tightened.
- microWakeWord: Apache-2.0; about 983 stars; models for TensorFlow Lite for Microcontrollers on low-power devices; desktop use not stated `[verified 3 Dec 2026: https://github.com/OHF-Voice/micro-wake-word]`. Not a fit for a desktop browser application `[assumption 3 Dec 2026]`.
- Push-to-talk: a held key or a tap starts and ends recording, so no wake word, no always-open microphone and no end-of-turn guessing is needed. Prior art read today: Claude Code dictation has hold mode and tap mode, shows the transcript dimmed until final, auto-submits only from three words on, and `Esc` discards the recording `[verified 3 Dec 2026: https://code.claude.com/docs/en/voice-dictation]`; LiveKit offers a manual turn mode for the same purpose `[verified 3 Dec 2026: https://docs.livekit.io/agents/build/turns/]`.
- Fit and recommendation: push-to-talk for version one; a wake word only later, and then openWakeWord for private use or keyword spotting in sherpa-onnx `[assumption 3 Dec 2026]`.

---

## 7. B16. Intent recognition and corrections while speaking

### LLM tool calling and structured output versus classic NLU
- Claude: structured outputs constrain the answer to a given JSON schema by constrained decoding; strict tool use makes tool inputs match the tool's schema; status stable on the Claude API; limits include no recursive schemas and no numeric range constraints; the first use of a schema adds compile latency and the compiled grammar is cached for 24 hours `[verified 3 Dec 2026: https://platform.claude.com/docs/en/build-with-claude/structured-outputs]`. Custom tools: Claude asks to call a tool and the application's code runs it `[verified 3 Dec 2026: https://platform.claude.com/docs/en/build-with-claude/overview]`.
  - Fit: the "propose only" rule maps directly to this split: the model may only emit a proposal object; the application decides what runs, and no approval tool is ever offered to the model `[assumption 3 Dec 2026]`.
  - Risk: one model round trip per utterance (latency, cost, text leaves the machine); the model can choose a wrong but schema-valid intent.
- Rasa (open source): Apache-2.0; about 21.4k stars; the page states that Rasa Open Source is in maintenance mode and names another product line as the future; the visible branch is 3.6.x `[verified 3 Dec 2026: https://github.com/RasaHQ/rasa]`. Not recommended for a new project `[assumption 3 Dec 2026]`.
- Sentence templates (hassil and the Home Assistant intents data): hassil is Apache-2.0, about 123 stars; templates with alternatives `( | )`, optional parts `[ ]`, slot lists `{list}`, expansion rules `<rule>` and number ranges `[verified 3 Dec 2026: https://github.com/OHF-Voice/hassil]`. The intents repository (sentence data per language) is CC-BY-4.0, about 638 stars `[verified 3 Dec 2026: https://github.com/OHF-Voice/intents]`.
  - Fit: a small template layer for a closed set of navigation commands ("open project X", "next", "read that again") answers locally within milliseconds and deterministically; everything else falls through to the model `[assumption 3 Dec 2026]`.
  - Risk: every phrasing must be written by hand, per language.

### How streaming STT exposes interim versus final hypotheses
- Browser: `interimResults` and `SpeechRecognitionResult.isFinal` `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition]`.
- Google: `is_final` false marks a result that may still change; `stability` estimates from 0.0 to 1.0 how unlikely a revision is; `single_utterance` ends recognition after the first pause `[verified 3 Dec 2026: https://docs.cloud.google.com/speech-to-text/docs/reference/rpc/google.cloud.speech.v1]`.
- Deepgram: interim results may revise earlier words as audio arrives; a final transcript covers the audio up to a point; endpointing is separate, default 10 ms of silence, and sets `speech_final`, which can differ from `is_final` `[verified 3 Dec 2026: https://developers.deepgram.com/docs/interim-results]` `[verified 3 Dec 2026: https://developers.deepgram.com/docs/endpointing]`.
- Deepgram Flux: `EagerEndOfTurn` allows the application to start a draft answer early, `TurnResumed` says the user kept speaking so the draft is cancelled, `EndOfTurn` closes the turn; thresholds `eot_threshold` (default 0.7) and `eager_eot_threshold`; eager mode can raise the number of LLM calls by 50 to 70 % `[verified 3 Dec 2026: https://developers.deepgram.com/docs/flux/quickstart]`.
- AssemblyAI: each `Turn` message replaces the previous text of the turn; `end_of_turn` true is final; the end is decided by a model check after a pause, not by silence alone; entity-aware holding of a turn `[verified 3 Dec 2026: https://www.assemblyai.com/docs/universal-streaming/turn-detection]`.
- Azure: `Recognizing` and `Recognized` events; segmentation silence timeout or semantic segmentation `[verified 3 Dec 2026: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech]`.
- OpenAI: `...transcription.delta` and `...transcription.completed` events per committed audio item `[verified 3 Dec 2026: https://developers.openai.com/api/docs/guides/realtime-transcription]`.
- ElevenLabs: partial and committed transcripts `[verified 3 Dec 2026: https://elevenlabs.io/docs/overview/capabilities/speech-to-text]`.
- WhisperLive: partial and committed transcripts through callbacks `[verified 3 Dec 2026: https://github.com/collabora/WhisperLive]`. Wyoming: `transcript-start`, `transcript-chunk`, `transcript-stop` `[verified 3 Dec 2026: https://github.com/OHF-Voice/wyoming]`.

### Prior art for the intent states provisional, corrected, abandoned, committed
- Incremental-unit model ("A General, Abstract Model of Incremental Dialogue Processing", EACL 2009, pages 710–718) `[verified 3 Dec 2026: https://aclanthology.org/E09-1081/]`. Read in the PDF `[verified 3 Dec 2026: https://aclanthology.org/E09-1081.pdf]`:
  - Modules exchange incremental units (IUs); each IU has an identifier, same-level links, **grounded-in** links to the units it was built from, a confidence value, a **committed** flag, a seen field and a payload.
  - Output produced from incomplete input may have to be revised; the paper's example is a recogniser that first hypothesises "four" and then "forty", and it stresses that later modules may already work with the first hypothesis, so the change of status must be communicated too.
  - **Revoke**: a producer withdraws a hypothesis by setting its confidence to a special value; consumers then **purge** it and revoke everything grounded in it, so the revision travels through the whole network.
  - **Update**: new input units are integrated and new output units built.
  - **Commit**: the producer guarantees it will never revoke the unit; a commit can come from the module itself, from a previous module, or from the output side once a publicly observable action was made; a revoke that arrives after the action was performed calls for a self-correction.
- Mapping to the four states of the task `[assumption 3 Dec 2026]`:
  - *provisional* = unit added and not committed (interim transcript, `is_final` false, eager end of turn); may be shown, must not be acted on.
  - *corrected* = revoke of the old unit plus a new unit for the same stretch of speech (AssemblyAI's superseding `Turn`, Deepgram's revised interim result); every proposal grounded in the old text is purged, which requires each proposal to store the identifier of the transcript it came from.
  - *abandoned* = revoke without replacement (Flux `TurnResumed` cancelling a draft, cancel key discarding a recording, a spoken "no, forget it").
  - *committed* = final transcript and closed turn; in this application, committing the **intent** additionally needs the human's explicit act, because the assistant only proposes.
- Barge-in: Pipecat stops the bot's speech and cancels in-flight work when a user turn starts `[verified 3 Dec 2026: https://docs.pipecat.ai/guides/learn/speech-input]`; LiveKit pauses speech, truncates the history to what the user actually heard, distinguishes back-channel sounds from real interruptions, and resumes after a false interruption `[verified 3 Dec 2026: https://docs.livekit.io/agents/build/turns/]`.
- Confirmation patterns: Google's conversation-design guidance distinguishes explicit, implicit and no confirmation; explicit confirmation is to be used rarely and before actions that are hard to reverse, such as deleting user data or completing a transaction; users should be able to correct in one step ("no" plus the fix) without restarting the dialogue `[verified 3 Dec 2026: https://developers.google.com/assistant/conversation-design/confirmations]`. Amazon's and Apple's voice guidelines were not read today.
- Consequence for the design `[assumption 3 Dec 2026]`: read-only requests (read aloud, summarise, navigate) may run on a committed transcript with implicit confirmation; anything that changes state stays a visible proposal that a human confirms by a non-voice act; approvals are never reachable by voice.

---

## 8. Latency

Figures found in primary documentation or repository pages:
- Silero VAD: under 1 ms per 30 ms chunk on one CPU thread `[verified 3 Dec 2026: https://github.com/snakers4/silero-vad]`.
- Smart Turn v3: as little as 10 ms on some CPUs, under 100 ms on most cloud instances `[verified 3 Dec 2026: https://github.com/pipecat-ai/smart-turn]`.
- Pipecat: VAD stop time 0.2 s by default; local VAD described as 150 to 200 ms faster than remote VAD `[verified 3 Dec 2026: https://docs.pipecat.ai/guides/learn/speech-input]`.
- Deepgram Flux: end-of-turn detection in about 260 ms `[verified 3 Dec 2026: https://developers.deepgram.com/docs/flux/quickstart]` (vendor's own figure).
- ElevenLabs Flash v2.5: about 100 ms median, excluding application and network latency `[verified 3 Dec 2026: https://elevenlabs.io/docs/overview/models]` (vendor's own figure).
- faster-whisper, model `small`, int8, 8 CPU threads: 13 minutes of audio in 1 min 42 s, that is roughly 7 to 8 times faster than real time `[verified 3 Dec 2026: https://github.com/SYSTRAN/faster-whisper]`; hence a 5-second utterance in roughly 0.7 s on such a CPU `[assumption 3 Dec 2026]`.
- whisper.cpp stream example: samples every 0.5 s `[verified 3 Dec 2026: https://github.com/ggml-org/whisper.cpp]`.

End-to-end budgets (not primary benchmarks):
- A telephony vendor's guide of 17 Nov 2025 gives targets of 350 ms for speech-to-text, 375 ms for the model's first token, 100 ms for the first audio byte, and 885 ms platform turn gap (upper limit 1,100 ms), and calls them starting benchmarks `[unverified claim 3 Dec 2026: https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents]`.
- Ranges of 100–200 ms for the final transcript, 300–600 ms for the first model token and 100–250 ms for the first audio byte, and a target of under one second from end of speech to first audio `[unverified claim 3 Dec 2026: search snippets of https://builder.aws.com/content/3JDFAfXBiuwPP5MPzgf4RUWSAIp/the-800ms-rule-budgeting-latency-for-a-real-time-voice-agent-on-aws and https://perspectives.nvidia.com/nemotron-speech/task/faq/what-end-to-end-latency-should-i-target-for-a-conversational-voice-agent-to-feel/]`.
- No latency figure for Claude models (time to first token) was read today.
- Expected budget for the local push-to-talk variant: key release → transcript about 0.5 to 1.5 s on CPU, model first sentence about 1 s, speech start under 0.3 s; about 2 to 3 s in total `[assumption 3 Dec 2026]`. Acceptable for a command-and-read-aloud assistant, not for free conversation.

---

## 9. Privacy: what leaves the machine

| Option | Leaves the machine |
|---|---|
| Local STT (B1–B5), local TTS (B8, B9), Silero VAD, openWakeWord | Nothing after the one-time model download `[assumption 3 Dec 2026]` |
| Browser Web Speech recognition, default engine | Audio goes to a web service of the browser vendor on some browsers; avoidable only with `processLocally` where implemented `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition]` |
| Browser `speechSynthesis` | Nothing with a local voice; with a network voice the text may be sent `[assumption 3 Dec 2026]` |
| Hosted STT | The audio; terms as in the table of section 2 |
| Hosted TTS | The text to be spoken, that is, project data |
| Claude API (in every variant) | The transcript and whatever project data is put in the prompt; not used for training without express permission; 30-day retention for the newest model families `[verified 3 Dec 2026: https://platform.claude.com/docs/en/manage-claude/api-and-data-retention]` |
| Porcupine | AccessKey handling with the vendor; whether the key is validated online was not stated on the page read |

Consequence: even the "local" variant is local only for audio; the text of each request still goes to the model vendor. Data minimisation therefore belongs in the prompt builder (send identifiers and the fields needed, not whole records) `[assumption 3 Dec 2026]`.

Microphone in the browser:
- `getUserMedia()` works only in secure contexts; a page loaded from `localhost` counts as secure, as do HTTPS and `file:///`; in an insecure context `navigator.mediaDevices` is undefined `[verified 3 Dec 2026: https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia]`.
- The browser must ask the user at least the first time and must show an indicator while the device is in use; denial gives `NotAllowedError`; the `microphone` Permissions-Policy directive can restrict access, also inside iframes `[verified 3 Dec 2026: same URL]`.
- Consequence: serve the UI on `http://localhost:<port>` or `http://127.0.0.1:<port>`; a LAN address or a custom host name over plain HTTP will not get the microphone `[assumption 3 Dec 2026]` (MDN names `localhost`; the equal treatment of `127.0.0.1` was not read today). Windows also has a system-level microphone switch for desktop apps `[verified 3 Dec 2026: https://code.claude.com/docs/en/voice-dictation]`.

---

## 10. Recommended minimal stack for a first version

Common to both variants `[assumption 3 Dec 2026]`:
- **Push-to-talk** (hold or tap a key or button in the browser UI); no wake word, no open microphone. This removes end-of-turn detection and barge-in from version one: a new key press stops playback.
- Capture with `getUserMedia` on `localhost`; send the audio over a WebSocket to the existing Python server.
- Intent: Claude with strict tool use and a closed set of tools — read-only tools (read, summarise, navigate) run directly; state-changing wishes produce only a `propose_action` object shown in the UI; no approval tool exists. A handful of fixed navigation phrases may be matched locally first (template style) to answer instantly.
- Intent states kept as an explicit small state machine modelled on add / revoke / commit, each proposal storing the transcript identifier it is grounded in, with pipeline events named after the Assist pipeline events.

**Local variant (preferred for privacy)**
- STT: faster-whisper (`small`, or a larger model if an NVIDIA GPU is present) with its built-in Silero VAD filter to trim silence; one final transcript per key release. Reasons: MIT, active, one `pip` package, German and English in one model, published CPU figures.
- TTS: browser `speechSynthesis` with an installed Windows voice (English and German) as default; Piper as an optional upgrade, run as a separate process, with a German voice whose model card licence has been read.
- Why: audio never leaves the machine; no extra account; smallest number of moving parts for six weeks. Trade-off: no live partial text (or only choppy text); 2 to 3 s to the first spoken word.
- Upgrade path if partial text is wanted: Moonshine streaming models or sherpa-onnx streaming models; then Smart Turn for hands-free turns.

**Hosted variant (best interaction quality)**
- STT: one streaming service with interim and final results and a clear opt-out — Deepgram (Nova-3 or Flux multilingual) with `mip_opt_out=true`, or OpenAI realtime transcription (no training by default) — relayed through the local server so that the key stays out of the browser.
- TTS: ElevenLabs Flash v2.5 (German available, about 100 ms model latency) or Azure neural German voices; avoid building on OpenAI's `/v1/audio/speech` models because of the announced shutdown on 6 January 2027.
- Framework: none at first; Pipecat only when hands-free turn-taking and barge-in are added, because it already combines Anthropic, these services, Silero VAD and Smart Turn.
- Why: live partial transcript (shows the *provisional* state on screen), sub-second turn end, natural voices, cost of cents per hour. Trade-off: audio and spoken text leave the machine to one or two more vendors, each with its own key and terms.

Suggested order: build the local variant behind two small interfaces (`transcribe(audio) -> events`, `speak(text)`), so that the hosted services are a later configuration choice and not a redesign.

---

## 11. Uncertain / not verified

- Release **years**: release pages showed day and month only; 2026 is assumed.
- Web Speech API: which browsers implement on-device recognition (`processLocally`), on which platforms and for German — not stated on MDN; the Chrome page tried returned 404. Browser support table only from a secondary site, including the surprising entry that Edge does not support recognition.
- Whether Windows 11 ships German `speechSynthesis` voices by default, and which browser voices are network voices — not checked.
- Picovoice/Porcupine: the pricing page returned no text; free-plan terms for a single private user and the reported end of free-tier keys after 30 June 2026 are unconfirmed.
- Google Speech-to-Text pricing and data-logging terms; Azure paid prices (placeholders in the fetch); Azure and Google data-use terms — not read.
- AssemblyAI and ElevenLabs: retention and training terms were not on the pages read; German support for AssemblyAI general streaming not confirmed.
- Deepgram: the default (opt-out) is described indirectly on the page; no retention period for requests that are not opted out; the ten Flux multilingual languages (German?) were not listed.
- Licences not opened as files: Whisper weights, NeMo toolkit, py-webrtcvad, the Silero VAD licence file (conflicting badge text reported), individual Piper voice model cards, the text of the Coqui Public Model License, the LiveKit Model License.
- Coqui: company closure and the non-commercial nature of the XTTS licence come from training knowledge only.
- Parakeet v3 availability as an ONNX export in sherpa-onnx (only v2 seen); NeMo on native Windows.
- Kokoro: no German voice in the official voice list today; community German models were not searched.
- Piper on Windows (wheels) — not stated on the pages read.
- Anthropic: the Messages API reference was read only up to about two thirds (input types); the output schema was not reached. Voice features of the consumer Claude apps were not checked. No Claude time-to-first-token figure was read.
- LiveKit Agents: Anthropic plugin not confirmed on the page read. transformers.js: Whisper support not confirmed in the fetched part of the README.
- Whether `http://127.0.0.1` is treated like `localhost` for `getUserMedia` — MDN names only `localhost`.
- All end-to-end latency budgets are vendor blog figures or search snippets; the local budget is an estimate, not a measurement. No German word-error-rate comparison between the local models was found or made.
- Amazon and Apple voice-design guidance on confirmations, and the later journal version of the incremental-unit model, were not read.
- Method caveat: page content was extracted by a fetch tool; long pages were truncated at 100,000 characters, so a statement "not on the page" may mean "not in the part read".
