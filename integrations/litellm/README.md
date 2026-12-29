# PrivAiTe guardrail for LiteLLM

`privaite_guardrail.py` is a LiteLLM custom guardrail. It runs PrivAiTe's engine
in-process inside the LiteLLM proxy: it anonymizes PII in the outgoing request and
restores it in the response (card numbers and security codes are masked for good), including inside **tool-call arguments and the legacy
function_call**, which LiteLLM's built-in Presidio guardrail does not touch.
Chat streaming responses are restored too (Responses API streaming restore is not
yet implemented).

## Install

1. Install this fork's `privaite` in the same environment (or image) as LiteLLM:
   `pip install "privaite @ https://github.com/danielabelski/PrivAiTe/archive/refs/tags/v0.13.1.tar.gz"`.
   A plain `pip install privaite` is the original project, not this fork.
2. Put `privaite_guardrail.py` next to your `config.yaml`.
3. Reference it by dot-notation in `config.yaml`:

```yaml
guardrails:
  - guardrail_name: "privaite"
    litellm_params:
      guardrail: privaite_guardrail.PrivaiteGuardrail
      mode: [pre_call, post_call]   # pre_call anonymizes input, post_call restores output
      default_on: true              # run on every request; or false to opt in per request
      preset: "adaptive"            # default: rules at once, MiniLM learns in the background.
                                    # "onnx" (a large model before every request), "light"
                                    # (rules and spaCy), "minilm" (PrivAiTe's own model before
                                    # every request), "ultrafast" (that one on a Mac's Neural Engine)
      # languages: "en,es"          # default: en,ru,fr,de,es,pt ("en,fr" with the other presets)
      deanonymize: true             # restore the real values in the response
      # block_entities: ["US_SSN", "CREDIT_CARD"]  # reject these types outright (see below)
```

The guardrail starts one background process that learns new names, secrets and
addresses; several LiteLLM workers share it. Its key and database are created on the
first request in `PRIVAITE_STATE_DIR` (`~/.privaite` by default): in Docker put that
folder on a volume. An unknown value can reach the provider until it is learned
([what it does and misses](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#adaptive-preset-the-default)).

If `default_on` is `false`, opt in per request by adding `"guardrails": ["privaite"]`
to the request body.

## Blocking specific PII types

By default every detected PII item is pseudonymized and the request goes through.
To make some types a hard stop, list them under `block_entities` (a YAML list or a
comma-separated string). A request with a listed type in a field the guardrail
scans is rejected with a `400` before anything reaches the model; the error names
the type(s), never the value. Types not listed are still masked as usual. The default `adaptive` preset cannot
reject: name another preset with it, or every request is refused. This needs a `privaite` build
that supports `pii.block_entities`; on an older one the guardrail refuses to start
with block rules set, rather than silently forwarding the PII. The gate also reads
the caller's own prompt (Responses `instructions`, Anthropic `system`), which is
relayed unchanged, and refuses a prompt or input sent as token IDs, since no
detector reads them.

## Notes

- Not scanned: `user`, `metadata`, tool and function definitions, and any other
  top-level field. LiteLLM forwards a field it does not know to the provider as it
  is, and `block_entities` does not read it either. Keep PII out of those fields.

- The first request after enabling it is slow: importing `privaite` pulls in
  Presidio, and the default preset downloads the MiniLM model (about 120 MB). The
  other presets download spaCy models, and `onnx` the Privacy Filter model
  (about 900 MB).
- This is local pseudonymization, not anonymization, and detection is best-effort.
  See the Threat model in the main README.
- If you do not want these dependencies inside your LiteLLM proxy image, run
  PrivAiTe as a standalone proxy instead and point a LiteLLM deployment at it.
- The LiteLLM proxy has loaded LiteLLM before the guardrail is imported, so
  PrivAiTe cannot stop its price-table download for it: set
  `LITELLM_LOCAL_MODEL_COST_MAP=True` on the proxy, and `ORT_DISABLE_TELEMETRY=1`. See
  [outbound connections](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#outbound-connections).

## What it covers that the built-in Presidio guardrail does not

LiteLLM's Presidio guardrail scrubs message text only. PrivAiTe's engine also
anonymizes PII inside tool-call arguments and multimodal text, and restores all of
it (content, `tool_calls`, and `function_call`) on the way back. See the
[head-to-head comparison](../../docs/comparison.md).
