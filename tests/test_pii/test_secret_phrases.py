"""Passwords and keys in sentences, commands and generic fields. Every value is invented."""

from __future__ import annotations

import time

import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.engine import PIIEngine
from privaite.pii.recognizer_labeled import SecretPhraseRecognizer
from privaite.pii.recognizer_secret import StructuredSecretRecognizer

LANGUAGES = ["en", "ru", "fr", "de", "es", "pt"]
PW = "Kq7" + "vRtLmw2"
SYM = "Zx9" + "kLm!pQr"
WORDS = "Correct$" + "Horse"
QUOTED = "Zx9k" + '"L!m$pQr7'
KEY = "aB3" + "dE5fG7hJ9kL1mN3pQ5rS7tU9"
HEX = "0a1b2c3d" * 4


def _found(text: str) -> set[str]:
    rules = [StructuredSecretRecognizer(), *map(SecretPhraseRecognizer, LANGUAGES)]
    return {text[r.start : r.end] for x in rules for r in x.analyze(text, ["SECRET"])}


@pytest.mark.parametrize(
    "text, value",
    [
        (f"My password is {PW}.", PW),
        (f'the password for admin@db is "{SYM}"', SYM),
        (f"change the password to {SYM}, please", SYM),
        (f"log in as root with password {SYM}", SYM),
        (f"user root, pwd: {PW}", PW),
        (f"passcode is {PW}", PW),
        (f"**Password:** {PW}", PW),
        (f"Your initial password will be {SYM}", SYM),
        (f'"newPassword": "{PW}"', PW),
        (f"<password>{PW}</password>", PW),
        (f"mi contraseña es {PW}", PW),
        (f"Contraseña: {PW}", PW),
        (f"la contraseña para el servidor es {PW}", PW),
        (f"пароль: {PW}", PW),
        (f"пароль от сервера {QUOTED} и ключ", QUOTED),
        (f'{{"text": "my password is {PW}", "id": 1}}', PW),
        (f"Пароль от сервера {PW}, проверь", PW),
        (f"паролем для базы — {SYM}", SYM),
        (f"My API key is {KEY}", KEY),
        (f"the secret key {HEX}", HEX),
        (f"The key for the staging API is {KEY}", KEY),
        (f"Password: {WORDS}", WORDS),
        (f"вот токен: {KEY}", KEY),
        (f"el token es {KEY}", KEY),
        (f"mysql -u root -p{PW} shop", PW),
        (f"mysqldump -h db -p'{SYM}' shop", SYM),
        (f"sshpass -p {PW} ssh root@db", PW),
        (f'sshpass -p "{SYM}" ssh root@db', SYM),
        (f"docker login -u bob -p {PW} reg.example", PW),
        (f"redis-cli -h db -a {PW} ping", PW),
        (f"curl -s -u admin:{PW} https://x.example", PW),
        (f"curl \\\n  --user 'admin:{SYM}' https://x.example", SYM),
        (f"env PGPASSWORD={PW} psql", PW),
        (f"machine api.example login bob password {PW}", PW),
        (f"aws_secret_access_key = {KEY}", KEY),
        (f"X-Api-Key: {KEY}", KEY),
        (f'{{"token": "{KEY}"}}', KEY),
        (f'{{\\"client_secret\\": \\"x\\", \\"auth\\": \\"{KEY}\\"}}', KEY),
        (f"AccountName=x;AccountKey={KEY};E=1", KEY),
        (f"https://x.example/api?token={KEY}&a=1", KEY),
        (f"secret: {HEX}", HEX),
    ],
)
def test_secret_is_found(text, value):
    assert value in _found(text)


@pytest.mark.parametrize(
    "text",
    [
        "The password is required and must be 12 characters long",
        "password is sha256-hashed",
        "Your password is stored in /etc/app1.conf",
        "the password for the site was sent to bob1@example.org",
        "password to db2server",
        "Password Base64Encoder and OAuth2 flow",
        "contraseña: mínimo 8 caracteres",
        "La contraseña es obligatoria",
        "пароль: не менее 8 символов",
        "Пароль от сервера db01 не подходит",
        "ключ таблицы user_id_2026",
        f'"nextPageToken": "{KEY}"',
        f"cache_key={KEY}",
        f"public_key_id cache key {KEY}",
        "tokenizer: Qwen2TokenizerFast",
        "let{mode:a,pwd" + ":b}=A;A({x1:!0,B2:" + "c})",
        "userPassword: Sha256PasswordEncoder()",
        "<password>${env.PASS_1}</password>",
        "<label>Password</label><p>8 characters</p>",
        "token: user_token_provider_1",
        "secret = config.get_secret_value()",
        "auth: OAuth2PasswordBearerWithCookie",
        "commit key 0a1b2c3",
        "mysql -u root -p shop",
        "mysql -h db -p$DB_PASS shop",
        "mysql -P 3306 -h db",
        "mkdir -p /srv/app1 && docker ps",
        "docker run -p 8080:80 nginx",
        "docker login -u bob -p $TOKEN",
        "sshpass -p <password> ssh root@db",
        "curl -u $USER:$PASS https://x.example",
        "curl https://x.example:8080/login",
        HEX,
        KEY,
    ],
)
def test_other_text_stays(text):
    assert _found(text) == set()


async def test_phrases_of_every_language_reach_the_fast_path():
    rules = FastRulesDetector(PresidioDetectorConfig(languages=LANGUAGES, entities=["SECRET"]))
    await rules.initialize()
    text = f"password is {PW}1, contraseña: {PW}2, пароль: {PW}3"
    found = {e.text for e in await rules.detect(text) if e.entity_type == "SECRET"}
    assert found == {f"{PW}1", f"{PW}2", f"{PW}3"}


@pytest.mark.parametrize("disabled", [[], ["SecretPhraseRecognizer"]])
async def test_a_later_copy_is_masked(disabled):
    presidio = {
        "nlp_engine": "blank",
        "languages": ["en", "ru"],
        "entities": ["SECRET"],
        "disabled_recognizers": disabled,
    }
    engine = PIIEngine(PIIConfig(preset=None, detectors={"presidio": presidio}))
    await engine.initialize()
    masked, _ = await engine.scrub_document([f"пароль: {PW}", {"cmd": f"connect {PW}"}])
    assert (PW in str(masked)) == bool(disabled)


@pytest.mark.parametrize(
    "text",
    [
        "password " * 30_000,
        "password for a b c d " * 10_000,
        "пароль от a " * 20_000,
        "token: " + "a" * 200_000,
        "key " * 60_000,
        "mysql " * 40_000,
        "curl -u " * 30_000,
        "docker login " * 20_000,
        "login a " * 30_000,
        "secret=" + "aB" * 100_000,
    ],
)
def test_hostile_text_stays_fast(text):
    start = time.perf_counter()
    _found(text)
    assert time.perf_counter() - start < 3
