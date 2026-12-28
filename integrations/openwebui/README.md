# PrivAiTe filter for Open WebUI

`privaite_filter.py` is an Open WebUI Filter Function. It anonymizes PII in the
outgoing request and restores it in the reply (card numbers and security codes are masked for good), in-process, so you do not have to
run a separate proxy. It covers message text, tool-call arguments, and multimodal
text.

## Install

1. Make sure this fork's `privaite` is available to Open WebUI. The filter's
   `requirements` line points at the release archive of the fork, so Open WebUI
   installs it automatically. You can also install it into the Open WebUI
   environment yourself, which is the recommended path (see the first-run memory
   note below): `pip install "privaite @ https://github.com/danielabelski/PrivAiTe/archive/refs/tags/v0.13.0.tar.gz"`.
   A plain `pip install privaite` and the filter on the Open WebUI hub are the
   original project, not this fork.
2. In Open WebUI: Admin Panel, Functions, "+", paste the contents of
   `privaite_filter.py`, save, then enable it.
3. Open the function's valves to pick the preset and the languages. The default
   `adaptive` preset works on two paths: rules, a name dictionary and learned values
   mask each request at once, and PrivAiTe's MiniLM model learns new names, secrets
   and addresses in a background process the filter starts. An unknown value can
   reach the provider until it is learned
   ([what it does and misses](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#adaptive-preset-the-default)).
   `onnx` checks every request with a large model instead, `light` uses rules and
   spaCy only, `minilm` runs PrivAiTe's own model before every request, and
   `ultrafast` does so on the Apple Neural Engine of a natively installed Open WebUI.
4. In Docker, keep the learned values across updates: set
   `PRIVAITE_STATE_DIR=/app/backend/data/privaite`, a folder on Open WebUI's own data
   volume. The key and the database are created there on the first request.

A filter saved before 0.10.0 keeps the preset stored in its valves: set it to
`adaptive` to switch.

## Blocking specific PII types

By default every detected PII item is pseudonymized and the request goes through.
To make some types a hard stop instead, set the `block_entities` valve to a
comma-separated list of PII types (e.g. `US_SSN,CREDIT_CARD`). A message containing
any listed type is refused before it reaches the model, and Open WebUI shows the
error; it names the type(s), never the value. Types not listed are still masked as
usual. The default `adaptive` preset cannot reject: choose another one with this valve,
or the filter refuses every request and says so. This needs a `privaite` build that supports `pii.block_entities`; on an
older one the filter refuses the request rather than silently forwarding the PII.

## Notes

- **Open WebUI's own task calls skip every filter, this one included.** Open
  WebUI sends title, tag and follow-up generation through its Task Model without
  running any Filter `inlet`, so only the chat message is scrubbed and those
  calls carry the chat text as is. With a cloud model, run PrivAiTe as a
  standalone proxy and point the connection at it: the task calls go through the
  same connection, so the proxy scrubs them too. Checked on Open WebUI 0.10.0
  with a cloud model through Ollama: with the filter, the title, tag and
  follow-up requests went out with the real name, email and IBAN; with the
  proxy, all four requests carried placeholders. This is how Open WebUI works,
  so it applies to any redaction filter. Pointing the Task Model at a local model
  (Admin, Settings, Interface, Task Model) or turning those features off also
  works, if a local model fits in memory.

- **Open WebUI loads its libraries before the filter does.** PrivAiTe turns off
  the telemetry and downloads of its dependencies when it is imported, but a
  library Open WebUI already loaded has read its environment by then. Set
  `ORT_DISABLE_TELEMETRY=1` on the Open WebUI container:
  [outbound connections](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#outbound-connections).

- **First use can get the container OOM-killed. Pre-install instead.** The
  default `adaptive` preset needs no spaCy model and downloads about 120MB, but its
  background process takes about 700MB of memory. The other presets run spaCy inside
  Open WebUI and download its models on first use (en_core_web_lg alone is ~560MB),
  and `onnx` downloads the Privacy Filter model on top of that. Installing and
  loading all of it inside a running Open WebUI process is a real memory spike on
  top of Open WebUI's own footprint. This is not theoretical: the one external
  user who reported back on this integration had to bake `privaite` and the large
  spaCy model into his Open WebUI image beforehand, because the first request
  after enabling the filter was killed for running out of memory. Do the same:

  ```dockerfile
  FROM ghcr.io/open-webui/open-webui:main
  RUN pip install --no-cache-dir "privaite @ https://github.com/danielabelski/PrivAiTe/archive/refs/tags/v0.13.0.tar.gz"
  # Only for onnx, light or minilm, one line per configured language:
  # RUN python -m spacy download en_core_web_lg && python -m spacy download fr_core_news_md
  ```

  Then the first request only downloads the model of the preset. Raising the container's memory limit also helps, and
  running PrivAiTe as a standalone proxy avoids the problem entirely.
- This is local pseudonymization, not guaranteed anonymization. See the Threat
  model in the main README.
- For a lighter Open WebUI instance, run PrivAiTe as a standalone proxy and point
  your connection at it instead of using this filter.
