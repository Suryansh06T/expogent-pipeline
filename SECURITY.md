# Security policy

## Supported versions

This repository is a personal, actively developed study pipeline. Only the
current `main` branch is supported.

## Reporting a vulnerability

Please report security issues privately to the repository owner rather than
opening a public issue. Include:

- a description of the issue and its impact;
- the affected file, command, or configuration;
- reproduction steps;
- any suggested fix.

## Secrets

The repository must never contain:

- `DEEPSEEK_API_KEY` values or other provider credentials;
- `.env` files;
- SSH private keys, tokens, or downloaded cloud credentials;
- private course material that the owner is not allowed to redistribute.

Configuration references credentials through environment variables, for
example `{env:DEEPSEEK_API_KEY}`. If a secret is committed:

1. Revoke and rotate it at the provider immediately.
2. Remove it from the working tree.
3. Rewrite history if the repository has been pushed, then force-push with
   coordination.
4. Audit logs and forks for exposure.

## Generated content and third-party material

Source notes, past question papers, and generated PDFs may be subject to
third-party copyright. The MIT license in [LICENSE](LICENSE) covers the
pipeline code only. Do not publish or redistribute the content trees without
permission.
