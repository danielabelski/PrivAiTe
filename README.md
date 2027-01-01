# PrivAiTe

**Your coding agent reads your `.env` files, logs and command output, and everything it reads goes to the LLM provider.** PrivAiTe is a local proxy that replaces the secrets and personal data in every request before it leaves your machine, then puts them back in the reply.

> **This is a fork.** It is built on [crp4222/PrivAiTe](https://github.com/crp4222/PrivAiTe) but differs from it: more languages, national ID numbers, no model list. [What is different](https://github.com/danielabelski/PrivAiTe#about-this-fork). Every install command on this page installs the fork.

[![CI](https://github.com/danielabelski/PrivAiTe/actions/workflows/ci.yml/badge.svg)](https://github.com/danielabelski/PrivAiTe/actions) [![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/) [![License](https://img.shields.io/badge/license-BSD--3--Clause-green.svg)](https://github.com/danielabelski/PrivAiTe/blob/main/LICENSE)

```text
# your agent reads and sends:
OPENAI_API_KEY=sk-demo-fake000
DB_PASSWORD=demo-pass-4821
ADMIN_EMAIL=marie@example.com
# the provider receives:
OPENAI_API_KEY=<SECRET_PVT_1>
DB_PASSWORD=<SECRET_PVT_2>
ADMIN_EMAIL=<EMAIL_ADDRESS_PVT_1>
```

That is real engine output with the shipped config, not a mock-up. In the reply, every placeholder becomes the real value again, streaming included, so the agent can use a password it never showed the provider. Only card numbers and security codes are masked for good. To destroy secrets too, set `SECRET` to `redact`, a [per-type setting](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#entity-overrides-per-type-methods). Detection runs locally and is best-effort, not a guarantee: the [threat model](https://github.com/danielabelski/PrivAiTe#threat-model) says what it does not cover.

By default PrivAiTe works on two paths. The **synchronous** one masks each request with rules, a name dictionary and everything learned so far, in milliseconds. The **asynchronous** one runs PrivAiTe's own model, [`crp4222/privaite-pii-minilm`](https://huggingface.co/crp4222/privaite-pii-minilm), in the background and teaches the first path new names, secrets and addresses through a local database. [How it works and what it costs](https://github.com/danielabelski/PrivAiTe#about-this-fork).

## About this fork

[danielabelski/PrivAiTe](https://github.com/danielabelski/PrivAiTe) is an independent fork of [crp4222/PrivAiTe](https://github.com/crp4222/PrivAiTe), based on its 0.8.5. Russian version: [README.ru.md](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md). It focuses on English, Spanish, Russian and Serbian, then the languages of the countries under GDPR and Russia's 152-FZ, and on low latency for agent CLIs.

| What the fork adds | How to get it |
|---|---|
| **Personal numbers by rule**, next to their name or by check digit: US SSN and ITIN, Mexican CURP, RFC, NSS and INE, Spanish DNI, NIE and social security, Russian INN and SNILS, Serbian JMBG; passports and driver's licences next to their word | on by default |
| **Birth dates** next to "date of birth" or the same words in Spanish or Russian; every other date stays readable | on by default |
| **More secret formats**: DigitalOcean, SendGrid, Slack app, Yandex Cloud, Tavily, Groq and NVIDIA keys, temporary AWS key ids, `passphrase` fields, 64 formats from Gitleaks | on by default |
| **Passwords outside a field**: in a sentence (English, Spanish, Russian) and in commands such as `mysql -p`, `sshpass -p` and `curl -u` | on by default |
| **PINs and card security codes** right behind their word (`PIN`, `NIP`, `CVV`, `CVC`), in English, Spanish and Russian; a PIN comes back in the reply, a security code is masked for good like a card number | on by default |
| **Device numbers and licence plates**: IMEI, ICCID and national plate formats | on by default |
| **No model list**: every model name goes to your provider or router unchanged, and `GET /v1/models` returns its list | on in the OpenAI config below; elsewhere [`model_name: "*"`](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#any-model-of-an-upstream-router) |
| **[Street addresses](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#street-addresses)**: a street with a house number, in English, Spanish, Russian, German, French and Portuguese | on by default |
| **Russian names in every case form** | on by default |
| **Name dictionary**: 90,166 first names and surnames from Europe, the US, Russia and the Balkans; only full names are masked, not single words. A full name after a title ("Mr", "Sra."), or a known first name with an unknown surname, needs no dictionary entry for the surname | on by default |
| **Name propagation**: a name found once is masked everywhere in the request | `pii.propagate_names` |
| **Two paths**: rules answer at once, and MiniLM learns new names, secrets and addresses in the background into a local database | [on by default](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#adaptive-preset-the-default) |

Placeholders also look different: `<PERSON_PVT_1>` here, `<PERSON_1>` in the original. The full list is in the [changelog](https://github.com/danielabelski/PrivAiTe/blob/main/CHANGELOG.md).

**How it works by default: two paths and a learning database.**

| | When | What it does |
|---|---|---|
| **Synchronous path** | before every request leaves | Rules, a dictionary of 90,166 names and everything learned so far mask the request. No model runs here, so the median is a few milliseconds |
| **Asynchronous path** | after the request, in a separate process | PrivAiTe's MiniLM model studies the same text and finds new names, secrets and street addresses |
| **Learning database** | connects the two | Keeps what MiniLM found as keyed hashes, never as text. The next request with that value is masked |

All of it is on without any setting: the first start creates the key, the database and the encrypted queue by itself. In gateway mode the agent's own prompt takes the same two paths.

**What that costs.** A name, secret or address that no rule and no dictionary knows can reach the provider until it is learned, and nothing else is learned. Dates (except a labeled birth date), single names, and cities or countries without a street and a number are not masked on purpose. If finding more at the first mention matters more to you than speed, set `preset: onnx` ([how](https://github.com/danielabelski/PrivAiTe#other-presets)).

**Do not mix the two projects.** `pip install privaite`, `ghcr.io/crp4222/privaite`, `crp4222/privaite` on Docker Hub and the Open WebUI hub listing are the original, without these changes. The fork is not on PyPI or Docker Hub. Its versions are its own from 0.9.0 on, so the same number in both projects does not mean the same code. Report problems with the fork in [its issues](https://github.com/danielabelski/PrivAiTe/issues).

**Image tags:** `0.13.2` and `latest` are releases for amd64 and arm64; `main` is the newest commit, amd64 only. They contain the default two-path scheme. The same tags with `-full` (`0.13.2-full`, `latest-full`) also contain the models of the [other presets](https://github.com/danielabelski/PrivAiTe#other-presets), which start only from a `-full` image.

## See it work in one command, no API key

```bash
docker run --rm ghcr.io/danielabelski/privaite:0.13.2 python -m privaite verify
```

```text
  value                                          where                  direct   proxied
  Marie Dupont                                   message text             LEAK     clean
  marie.dupont@example.com                       tool-call argument       LEAK     clean
  4111 1111 1111 1111                            tool-call argument       LEAK     clean
  SERVICE_API_KEY=sk-demo-0000-not-a-real-key    tool output              LEAK     clean
RESULT: PASSED, every planted value was replaced before the request left.
```

It starts a throwaway provider on 127.0.0.1, sends the same agent-shaped request straight to it and then through PrivAiTe, and prints what each request body contained: every planted value shows `LEAK` when sent directly and `clean` through the proxy. About 30 seconds on a laptop CPU once the image is pulled (about 1.5 GB on disk, the detection model included). It checks the learning too: a name that no rule and no dictionary knows must be masked once the model has learned it. With pip, `privaite verify` does the same after the install below; its first run downloads the model (about 120 MB). It exits non-zero if a value leaks: [docs/verify.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/verify.md).

## Quick start

**Docker:** the detection model is baked in, so it runs offline. `PRIVAITE_API_KEYS` is the key your client sends to PrivAiTe (pick any value); `OPENAI_API_KEY` is your real provider key, which stays in the container.
```bash
docker run -d -p 8400:8400 -v privaite-state:/state -e PRIVAITE_API_KEYS=change-me -e OPENAI_API_KEY=sk-... ghcr.io/danielabelski/privaite:0.13.2
```

The container is ready when `http://localhost:8400/ready` answers 200. The `privaite-state` volume holds the key and everything learned, so both survive an upgrade of the container. It needs about 1.5 GB of memory.

**pip** (Python 3.11 to 3.13): the same proxy with the same shipped config, which forwards any model name to OpenAI.
```bash
python -m pip install "privaite @ https://github.com/danielabelski/PrivAiTe/archive/refs/tags/v0.13.2.tar.gz"
curl -fsSLO https://raw.githubusercontent.com/danielabelski/PrivAiTe/v0.13.2/config/privaite.openai.yaml
OPENAI_API_KEY=sk-... PRIVAITE_API_KEYS=change-me python -m privaite --config privaite.openai.yaml
```

The first start downloads the detection model (about 120 MB) and creates the key and the database in `~/.privaite`. In Windows PowerShell use `curl.exe`, and set the keys before the last command: `$env:OPENAI_API_KEY="sk-..."; $env:PRIVAITE_API_KEYS="change-me"`.

**Connect:** point any OpenAI-compatible client at `http://localhost:8400/v1` with the key `change-me` (from Open WebUI running in Docker: `http://host.docker.internal:8400/v1`). For Ollama, Azure or any other provider, [write your own config](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md) and [mount it in Docker](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#docker-with-a-custom-config). Client snippets are in [`examples/`](https://github.com/danielabelski/PrivAiTe/tree/main/examples/).

## Other presets

The default two-path scheme needs no setting. If some clients go to the provider and others through your own proxy, run it as [one learner with two proxies](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#one-learner-two-proxies). Everything else is one line in the config, `pii.preset`:

| Preset | What it does instead | Docker | pip |
|---|---|---|---|
| `onnx` | A large model checks every request before it leaves. Finds more at the first mention and can [block types](https://github.com/danielabelski/PrivAiTe/blob/main/docs/policy.md); slower, about 4 GB of memory, learns nothing | `-full` image | download the spaCy models once |
| `light` | Rules and spaCy, no model of its own; about 2.5 GB of memory | `-full` image | the same |
| `minilm` | PrivAiTe's MiniLM checks every request before it leaves, learns nothing; about 3 GB of memory | `-full` image, and set `pii.detectors.minilm.backend: onnx_int8` | the same |
| `ultrafast` | The same on the Apple Neural Engine, for agent CLIs on a Mac | not available | macOS only, install the [`ane` extra](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#privaite-minilm-model) |

For example `onnx`, in Docker:
```bash
curl -fsSL https://raw.githubusercontent.com/danielabelski/PrivAiTe/v0.13.2/config/privaite.openai.yaml | sed 's/preset: "adaptive"/preset: "onnx"/' > privaite.yaml
docker run -d -p 8400:8400 -e PRIVAITE_API_KEYS=change-me -e OPENAI_API_KEY=sk-... -v "$PWD/privaite.yaml:/app/config/privaite.yaml:ro" ghcr.io/danielabelski/privaite:0.13.2-full
```

With pip, take the same `privaite.yaml`, download the spaCy models it needs, then start:
```bash
python -m privaite download-models --config privaite.yaml
OPENAI_API_KEY=sk-... PRIVAITE_API_KEYS=change-me python -m privaite --config privaite.yaml
```

On Windows, download the file with `curl.exe -fsSLo privaite.yaml` and change its `preset:` line by hand. How they compare: [benchmark](https://github.com/danielabelski/PrivAiTe#benchmark) and [detection](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#presets).

## Claude Code and Codex

[![Comic: how to install PrivAiTe and use it with Claude Code, Codex and OpenCode](https://raw.githubusercontent.com/danielabelski/PrivAiTe/main/docs/comic/privaite-agents.png)](https://github.com/danielabelski/PrivAiTe/blob/main/docs/comic/privaite-agents.svg)

Gateway mode (opt-in, off by default) speaks the native protocols of agent CLIs. It scrubs each request, tool results and tool-call arguments included, relays the CLI's own auth upstream untouched, and restores the reply.

Save this as `privaite.yaml`:
```yaml
gateway:
  enabled: true
  anthropic:
    base_url: "https://api.anthropic.com/v1"
```

Start it on localhost only, then run `ANTHROPIC_BASE_URL=http://localhost:8400 claude` (PowerShell: `$env:ANTHROPIC_BASE_URL="http://localhost:8400"; claude`):
```bash
docker run -d -p 127.0.0.1:8400:8400 -v privaite-state:/state -e PRIVAITE_API_KEYS=change-me -v "$PWD/privaite.yaml:/app/config/privaite.yaml:ro" ghcr.io/danielabelski/privaite:0.13.2
```

OpenCode works with API keys: [its setup](https://github.com/danielabelski/PrivAiTe/blob/main/docs/gateway.md#opencode). Codex support is beta; setup, scanned surface and limits are in [docs/gateway.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/gateway.md). In wire-level captures of real sessions on a repository with 24 planted values, Claude Code sent 24 of 24 to its provider and Codex 20 of 24 when run directly. Through the gateway with the `onnx` preset, none reached it on the small fixture and 2 of 24 did on a larger session; the default `adaptive` preset was not measured there: [the measurement](https://github.com/danielabelski/PrivAiTe/blob/main/docs/agent-leak-measurement.md).

- **Measured, not promised.** Those numbers do not establish zero leaks on arbitrary agent traffic.
- **It protects the egress, not the agent.** The CLI keeps the real values in its own context and local transcripts.
- **The agent's own prompt is scanned too.** Claude Code puts your `CLAUDE.md` into the `system` field, Codex uses `instructions`; both are masked like a message. Tool definitions are not. `gateway.scrub_system: false` turns it off, and so do the other presets unless you set it to `true`.
- **The gateway routes are open.** They accept a request that carries no `PRIVAITE_API_KEYS` value, and the server binds `0.0.0.0` by default with no rate limit: bind it to localhost or keep the port off untrusted networks.

## What it does

- **It reads inside the JSON.** Tool-call arguments are parsed and scrubbed value by value; tool results and multimodal text parts are scanned like any message.
- **It restores the reply, streaming included**, in content, tool calls and reasoning.
- **It fails closed and stays local.** If detection errors, the request is blocked, not forwarded. Detection runs on your machine, with no telemetry: the [outbound connections](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#outbound-connections) page lists what the dependencies tried to send and how each is turned off.

## Benchmark

**Personal data and passwords, default preset.** Only what points at a person: dates, single names, bank account and court case numbers are not counted, because the default preset leaves them readable on purpose.

| What | In the test | At the first mention | Once learned | `minilm` before every request |
|---|---|---|---|---|
| Full names | 385 | 82% | **97%** | 95% |
| Emails and phone numbers | 19 | 95% | 95% | 100% |
| Personal documents (SSN, ITIN, passport, driver's licence) | 40 | 78% | 78% | 95% |
| Passwords | 6 | 33% | 83% | 83% |
| **All** | 450 | **82%** | **95%** | 95% |

Share of values masked in full, on the three corpora described below. The document labels and the title rule for names ("Mr", "Dr.") were added after looking at this test, and most titles stand in its court judgments, so expect less on other text: on four other corpora 24% to 71% of full names are masked at the first mention. Six passwords are too few to conclude from; on 55 labeled passwords and API keys of four corpora (these six included), the rules mask 37 at the first mention. PINs and card security codes are counted apart: the rules mask 28 of the 38 labeled ones in two of those corpora, whose wording was used to write the rule, and the model cannot learn the rest.

**The same data, compared with other tools.** The same 450 values for every row.

| Solution | Personal data and passwords masked | Precision | Latency (median) |
|---|---|---|---|
| `adaptive` (default) | 82% at the first mention, 95% once learned\*\* | **95.1%** | **6 ms**\*\* |
| `minilm` (the same model before every request) | **95%** | 83.5% | 88 ms |
| `ultrafast` (the same, Neural Engine) | 90% | 85.4% | 17 ms |
| `onnx` (opt-in) | **95%** | 66.5% | 196 ms |
| `light` | 76% | 64.1% | 60 ms |
| LiteLLM Presidio guardrail\* | 87% | 73.6% | 60 ms |
| LLM Guard (Anonymize) | 71% | 51.9% | 256 ms |

The values come from the 3 corpora of [privaite-bench](https://github.com/crp4222/privaite-bench) that PrivAiTe's model never trained on, 627 English documents labeled by their authors: TAB (127 court judgments), PIILO (200 student essays) and Privy (300 synthetic API payloads). A value counts only when every character of it is masked. **Precision** is the share of masked characters that belong to any labeled entity, on TAB and Privy (PIILO labels only part of its personal data). **Latency** is per document on an Apple M1 Pro, on CPU except `ultrafast`. \*Its detection is Presidio's: the row is Presidio 2.2.364 alone, in-process, without the guardrail's HTTP hop; the guardrail also does not read tool-call arguments ([measured](https://github.com/danielabelski/PrivAiTe/blob/main/docs/comparison.md#the-tool-call-gap-measured)). \*\*Measured on another machine (a Windows PC), so compare the latency only roughly. "Once learned" is a calculated estimate for text sent again after the model has studied it.

The `adaptive` row is 0.13.0; the other rows are computed from the published privaite-bench runs (PrivAiTe 0.8.5). All 8 corpora, 25 systems and every labeled type, also the ones the default preset leaves readable: [RESULTS.md](https://github.com/crp4222/privaite-bench/blob/main/RESULTS.md). Details on the model, false positives on code included: [detection](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#privaite-minilm).

## Integrations

- **Open WebUI filter** ([setup](https://github.com/danielabelski/PrivAiTe/blob/main/integrations/openwebui/README.md)): the engine in-process, no separate proxy. Open WebUI sends its title, tag and follow-up calls without running filters, so with a cloud model use the standalone proxy instead: it sees those calls too.
- **LiteLLM guardrail** ([setup](https://github.com/danielabelski/PrivAiTe/blob/main/integrations/litellm/README.md)): a custom guardrail for teams already on the LiteLLM proxy. It anonymizes requests and restores responses inline, including tool-call arguments, which LiteLLM's built-in Presidio guardrail does not scan.

## Threat model

PrivAiTe does **local pseudonymization**, not anonymization: by default the real-to-placeholder mapping lives in memory for the duration of a request. The default preset also keeps keyed hashes of learned values and an encrypted queue of requests waiting to be studied on disk, with their key in the same folder: protect that folder. The opt-in loopback-only persistent restoration store retains encrypted reversible mappings for up to seven days since issuance. It protects against the provider storing, training on or logging your raw values: for everything the detector catches, the provider receives placeholders, in message text, tool-call arguments and multimodal text. It does not protect against:

- **Missed detections.** Detection is statistical; a value it does not recognize reaches the provider (see the [benchmark](https://github.com/danielabelski/PrivAiTe#benchmark)).
- **Unrecognized secret formats:** unknown field names, encoded or split values, bare values without their field context, such as a PIN or a security code that is a tool-call argument of its own.
- **Re-identification.** The surrounding text can stay identifying ("the CEO of `<ORG_PVT_1>` who resigned in March"), and the provider can correlate requests within a session.
- **A compromised local machine.** The mapping and the raw text live in local memory.
- **A model inventing a value** instead of copying a placeholder: nothing can be restored then.
- **The agent itself, in gateway mode.** The CLI keeps the real values locally, and its tool definitions are relayed unscanned.

For GDPR or HIPAA, treat this as pseudonymization plus transfer minimization; you remain the data controller. The full version, including what the optional detection cache keeps in memory: [docs/threat-model.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/threat-model.md).

## Docs

- **Presets:** the default and the [other presets](https://github.com/danielabelski/PrivAiTe#other-presets), with measurements. [Presets](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#presets)
- **Your own types and hard blocks:** regex `custom_patterns`, an `allow_list` for strings that only look like PII, a per-type fate, and `block_entities` for what must never leave. [Your policy, your types](https://github.com/danielabelski/PrivAiTe/blob/main/docs/policy.md)
- **What is scanned and what is not:** the exact request fields. [API reference](https://github.com/danielabelski/PrivAiTe/blob/main/docs/api.md#what-gets-anonymized)
- **Everything else:** [detection](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md), [configuration](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md), [redacting PII before an LLM call](https://github.com/danielabelski/PrivAiTe/blob/main/docs/redact-pii-before-llm.md), [changelog](https://github.com/danielabelski/PrivAiTe/blob/main/CHANGELOG.md). To develop: clone, then follow [CONTRIBUTING.md](https://github.com/danielabelski/PrivAiTe/blob/main/CONTRIBUTING.md).

## License

BSD 3-Clause, the same as the [original project](https://github.com/crp4222/PrivAiTe), whose authors wrote most of this code. See [LICENSE](https://github.com/danielabelski/PrivAiTe/blob/main/LICENSE).
