"""Vetted provider-specific patterns adapted from Gitleaks, MIT.

Source: https://github.com/gitleaks/gitleaks/blob/5f6ec56cfa6f8c67648d863582c7ae2f206d5c1c/config/gitleaks.toml
Only exact prefix-based provider formats are included; entropy and
allowlists are not imported. Runtime never fetches upstream data.

MIT License

Copyright (c) 2019 Zachary Rice

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

# (upstream rule id, required prefix, regex, secret capture group)
RULES = (
    (
        "1password-secret-key",
        "a3-",
        "\\bA3-[A-Z0-9]{6}-(?:(?:[A-Z0-9]{11})|(?:[A-Z0-9]{6}-[A-Z0-9]{5}))-[A-Z0-9]{5}-[A-Z0-9]{5}-[A-Z0-9]{5}\\b",
        0,
    ),
    ("1password-service-account-token", "ops_ey", "ops_eyJ[a-zA-Z0-9+/]{250,}={0,3}", 0),
    ("adobe-client-secret", "p8e-", "\\b(p8e-(?i)[a-z0-9]{32})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "age-secret-key",
        "age-secret-key-1",
        "AGE-SECRET-KEY-1[QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L]{58}",
        0,
    ),
    ("alibaba-access-key-id", "ltai", "\\b(LTAI(?i)[a-z0-9]{20})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    ("artifactory-api-key", "akcp", "\\bAKCp[A-Za-z0-9]{69}\\b", 0),
    ("artifactory-reference-token", "cmvmd", "\\bcmVmd[A-Za-z0-9]{59}\\b", 0),
    (
        "aws-amazon-bedrock-api-key-long-lived",
        "absk",
        "\\b(ABSK[A-Za-z0-9+/]{109,269}={0,2})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("clickhouse-cloud-api-secret-key", "4b1d", "\\b(4b1d[A-Za-z0-9]{38})\\b", 0),
    ("clojars-api-token", "clojars_", "(?i)CLOJARS_[a-z0-9]{60}", 0),
    (
        "cloudflare-origin-ca-key",
        "v1.0-",
        "\\b(v1\\.0-[a-f0-9]{24}-[a-f0-9]{146})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "databricks-api-token",
        "dapi",
        "\\b(dapi[a-f0-9]{32}(?:-\\d)?)(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("doppler-api-token", "dp.pt.", "dp\\.pt\\.(?i)[a-z0-9]{43}", 0),
    ("duffel-api-token", "duffel_", "duffel_(?:test|live)_(?i)[a-z0-9_\\-=]{43}", 0),
    ("dynatrace-api-token", "dt0c01.", "dt0c01\\.(?i)[a-z0-9]{24}\\.[a-z0-9]{64}", 0),
    ("easypost-api-token", "ezak", "\\bEZAK(?i)[a-z0-9]{54}\\b", 0),
    ("easypost-test-api-token", "eztk", "\\bEZTK(?i)[a-z0-9]{54}\\b", 0),
    (
        "facebook-page-access-token",
        "eaac",
        "\\b(EAA[MC](?i)[a-z0-9]{100,})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "facebook-page-access-token",
        "eaam",
        "\\b(EAA[MC](?i)[a-z0-9]{100,})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("flutterwave-secret-key", "flwseck_test", "FLWSECK_TEST-(?i)[a-h0-9]{32}-X", 0),
    (
        "flyio-access-token",
        "fm1",
        "\\b((?:fo1_[\\w-]{43}|fm1[ar]_[a-zA-Z0-9+\\/]{100,}={0,3}|fm2_[a-zA-Z0-9+\\/]{100,}={0,3}))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "flyio-access-token",
        "fm2_",
        "\\b((?:fo1_[\\w-]{43}|fm1[ar]_[a-zA-Z0-9+\\/]{100,}={0,3}|fm2_[a-zA-Z0-9+\\/]{100,}={0,3}))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "flyio-access-token",
        "fo1_",
        "\\b((?:fo1_[\\w-]{43}|fm1[ar]_[a-zA-Z0-9+\\/]{100,}={0,3}|fm2_[a-zA-Z0-9+\\/]{100,}={0,3}))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("frameio-api-token", "fio-u-", "fio-u-(?i)[a-z0-9\\-_=]{64}", 0),
    ("gitlab-cicd-job-token", "glcbt-", "glcbt-[0-9a-zA-Z]{1,5}_[0-9a-zA-Z_-]{20}", 0),
    ("gitlab-deploy-token", "gldt-", "gldt-[0-9a-zA-Z_\\-]{20}", 0),
    ("gitlab-feed-token", "glft-", "glft-[0-9a-zA-Z_\\-]{20}", 0),
    ("gitlab-incoming-mail-token", "glimt-", "glimt-[0-9a-zA-Z_\\-]{25}", 0),
    ("gitlab-kubernetes-agent-token", "glagent-", "glagent-[0-9a-zA-Z_\\-]{50}", 0),
    ("gitlab-oauth-app-secret", "gloas-", "gloas-[0-9a-zA-Z_\\-]{64}", 0),
    ("gitlab-ptt", "glptt-", "glptt-[0-9a-f]{40}", 0),
    ("gitlab-rrt", "gr1348941", "GR1348941[\\w-]{20}", 0),
    ("gitlab-runner-authentication-token", "glrt-", "glrt-[0-9a-zA-Z_\\-]{20}", 0),
    ("gitlab-scim-token", "glsoat-", "glsoat-[0-9a-zA-Z_\\-]{20}", 0),
    (
        "grafana-api-key",
        "eyjrijoi",
        "(?i)\\b(eyJrIjoi[A-Za-z0-9]{70,400}={0,3})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "grafana-cloud-api-token",
        "glc_",
        "(?i)\\b(glc_[A-Za-z0-9+/]{32,400}={0,3})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "grafana-service-account-token",
        "glsa_",
        "(?i)\\b(glsa_[A-Za-z0-9]{32}_[A-Fa-f0-9]{8})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "harness-api-key",
        "pat.",
        "(?:pat|sat)\\.[a-zA-Z0-9_-]{22}\\.[a-zA-Z0-9]{24}\\.[a-zA-Z0-9]{20}",
        0,
    ),
    (
        "harness-api-key",
        "sat.",
        "(?:pat|sat)\\.[a-zA-Z0-9_-]{22}\\.[a-zA-Z0-9]{24}\\.[a-zA-Z0-9]{20}",
        0,
    ),
    (
        "heroku-api-key-v2",
        "hrku-aa",
        "\\b((HRKU-AA[0-9a-zA-Z_-]{58}))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "huggingface-organization-api-token",
        "api_org_",
        "\\b(api_org_(?i:[a-z]{34}))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("infracost-api-token", "ico-", "\\b(ico-[a-zA-Z0-9]{32})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    ("linear-api-key", "lin_api_", "lin_api_(?i)[a-z0-9]{40}", 0),
    (
        "notion-api-token",
        "ntn_",
        "\\b(ntn_[0-9]{11}[A-Za-z0-9]{32}[A-Za-z0-9]{3})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("octopus-deploy-api-key", "api-", "\\b(API-[A-Z0-9]{26})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "planetscale-api-token",
        "pscale_tkn_",
        "\\b(pscale_tkn_(?i)[\\w=\\.-]{32,64})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "planetscale-oauth-token",
        "pscale_oauth_",
        "\\b(pscale_oauth_[\\w=\\.-]{32,64})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "planetscale-password",
        "pscale_pw_",
        "(?i)\\b(pscale_pw_(?i)[\\w=\\.-]{32,64})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "postman-api-token",
        "pmak-",
        "\\b(PMAK-(?i)[a-f0-9]{24}\\-[a-f0-9]{34})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("prefect-api-token", "pnu_", "\\b(pnu_[a-zA-Z0-9]{36})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    ("pulumi-api-token", "pul-", "\\b(pul-[a-f0-9]{40})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    ("readme-api-token", "rdme_", "\\b(rdme_[a-z0-9]{70})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "rubygems-api-token",
        "rubygems_",
        "\\b(rubygems_[a-f0-9]{48})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("scalingo-api-token", "tk-us-", "\\b(tk-us-[\\w-]{48})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "sendinblue-api-token",
        "xkeysib-",
        "\\b(xkeysib-[a-f0-9]{64}\\-(?i)[a-z0-9]{16})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("sentry-user-token", "sntryu_", "\\b(sntryu_[a-f0-9]{64})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "shippo-api-token",
        "shippo_",
        "\\b(shippo_(?:live|test)_[a-fA-F0-9]{40})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("shopify-access-token", "shpat_", "shpat_[a-fA-F0-9]{32}", 0),
    ("shopify-custom-access-token", "shpca_", "shpca_[a-fA-F0-9]{32}", 0),
    ("shopify-private-app-access-token", "shppa_", "shppa_[a-fA-F0-9]{32}", 0),
    ("shopify-shared-secret", "shpss_", "shpss_[a-fA-F0-9]{32}", 0),
    ("slack-config-access-token", "xoxe.xox", "(?i)xoxe.xox[bp]-\\d-[A-Z0-9]{163,166}", 0),
    ("slack-config-refresh-token", "xoxe-", "(?i)xoxe-\\d-[A-Z0-9]{146}", 0),
    (
        "slack-webhook-url",
        "hooks.slack.com/",
        "(?:https?://)?hooks.slack.com/(?:services|workflows|triggers)/[A-Za-z0-9+/]{43,56}",
        0,
    ),
    (
        "slack-webhook-url",
        "https://hooks.slack.com/",
        "(?:https?://)?hooks.slack.com/(?:services|workflows|triggers)/[A-Za-z0-9+/]{43,56}",
        0,
    ),
    (
        "square-access-token",
        "eaaa",
        "\\b((?:EAAA|sq0atp-)[\\w-]{22,60})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "square-access-token",
        "sq0atp-",
        "\\b((?:EAAA|sq0atp-)[\\w-]{22,60})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "stripe-access-token",
        "rk_prod",
        "\\b((?:sk|rk)_(?:test|live|prod)_[a-zA-Z0-9]{10,99})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    (
        "stripe-access-token",
        "sk_prod",
        "\\b((?:sk|rk)_(?:test|live|prod)_[a-zA-Z0-9]{10,99})(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
    ("vault-batch-token", "hvb.", "\\b(hvb\\.[\\w-]{138,300})(?:[\\x60'\"\\s;]|\\\\[nr]|$)", 1),
    (
        "vault-service-token",
        "hvs.",
        "\\b((?:hvs\\.[\\w-]{90,120}|s\\.(?i:[a-z0-9]{24})))(?:[\\x60'\"\\s;]|\\\\[nr]|$)",
        1,
    ),
)
