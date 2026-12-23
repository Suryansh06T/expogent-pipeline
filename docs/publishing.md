# Publishing

There are two publish destinations in the full workspace: the Git repository
and an optional Google Drive mirror. They serve different purposes.

| Destination | What is published | Why |
| --- | --- | --- |
| GitHub (`Suryansh06T/expogent-pipeline`) | The source-only pipeline repository: code, prompts, docs, tools, fixtures | Versioned code, review, and sharing |
| Google Drive (optional, local workspace) | Only the PDFs under `Exposition/` and `Vam/Exposition/` | Convenient reading on phone/tablet |

This public repository does **not** include `Notes/`, `Questions/`, `Output/`,
`Exposition/`, or `Vam/`. Keep course content and generated PDFs out of this
repository unless you have the right to publish them.

## GitHub

The remote is:

```text
git@github.com:Suryansh06T/expogent-pipeline.git
https://github.com/Suryansh06T/expogent-pipeline
```

`origin` points at the SSH URL and `main` tracks `origin/main`.

### Push a change

```bash
git status --short
git diff
git add <paths>
git commit -m "Scope of the change"
git push origin main
```

The SSH key is passphrase-protected. If the push asks for a passphrase in a
non-interactive context:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
git push origin main
```

Stop the agent when done if the key should not remain loaded.

### What to commit

Commit pipeline source, docs, tools, and fixtures. Do not commit `.env`,
build debris, caches, generated manifest dumps, course inputs, or PDFs in this
public repository. The rules are in [Repository layout](repository-layout.md).

### Verify the remote

```bash
git remote -v
git status -sb
git log --oneline -5
git ls-remote --heads origin main
```

`git status -sb` should show `## main...origin/main` and no unexpected files.

### Roll back a bad publish

Prefer a revert commit over rewriting shared history:

```bash
git revert <commit>
git push origin main
```

If a secret was committed, rotate it first, then remove it from history and
coordinate a force-push. See [SECURITY.md](../SECURITY.md).

## Google Drive

`tools/publish_expositions.sh` mirrors PDFs one way from a full local
workspace (the trees it reads are not present in this source-only repository):

```text
<ROOT>/Exposition/      ->  att@drive:Expositions
<ROOT>/Vam/Exposition/  ->  att@drive:VamExpositions
```

It uses `rclone sync --include "*.pdf" --delete-after`, so local deletions and
renames are mirrored to the Drive trash. Nothing flows cloud → local: a file
deleted in Drive is re-uploaded on the next run.

### Prerequisites

Install rclone and configure a remote. The default remote name is `att@drive`:

```bash
rclone config
# n) New remote
# name> att@drive
# Storage> drive
# follow the OAuth flow
```

Confirm:

```bash
rclone listremotes
rclone lsd att@drive:
```

The rclone token lives in `~/.config/rclone/rclone.conf`, outside the
repository. Never commit it.

### Run manually

```bash
tools/publish_expositions.sh
```

The script writes `Output/.publish.log` and takes `Output/.publish.lock`. A
second concurrent run exits cleanly instead of racing. The log is rotated when
it exceeds about 5 MB.

### Test against a scratch destination

```bash
EXPOSITIONS_REMOTE="att@drive:Expositions-Test" \
VAM_EXPOSITIONS_REMOTE="att@drive:VamExpositions-Test" \
tools/publish_expositions.sh
```

Verify before touching the real folders.

### Schedule it

A systemd user timer is a simple option. Create
`~/.config/systemd/user/expogent-publish.service`:

```ini
[Unit]
Description=Publish expogent PDFs to Google Drive

[Service]
Type=oneshot
WorkingDirectory=%h/path/to/expogent
ExecStart=%h/path/to/expogent/tools/publish_expositions.sh
```

and `expogent-publish.timer`:

```ini
[Unit]
Description=Hourly expogent publish

[Timer]
OnCalendar=hourly
Persistent=true

[Install]
WantedBy=timers.target
```

Enable it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now expogent-publish.timer
systemctl --user list-timers
```

Check the log after the first run:

```bash
tail -n 30 Output/.publish.log
```

### Verify a sync

```bash
rclone check Exposition/ att@drive:Expositions --include "*.pdf"
rclone check Vam/Exposition/ att@drive:VamExpositions --include "*.pdf"
```

A `rclone check` reports differences without changing either side. Use it after
a large rename or move.

### Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `another run is still going` | A publisher holds the lock | Wait; remove the lock only if no process is running |
| `no directory at .../Exposition` | Wrong working tree | Run from the repository root or fix `ROOT` |
| 403/quota error | Drive auth or quota | Re-run `rclone config reconnect att@drive:` |
| Files not deleted remotely | Local deletion not yet synced | Run the publisher again; check the log |
| Wrong destination | Env override left set | Unset `EXPOSITIONS_REMOTE`/`VAM_EXPOSITIONS_REMOTE` |

## Licensing and content

The MIT license covers the pipeline code only. Notes, past papers, and
generated PDFs are not included here and are not licensed for redistribution.
Publishing to a private Drive folder or a private repository does not change
the underlying rights. See [LICENSE](../LICENSE).
