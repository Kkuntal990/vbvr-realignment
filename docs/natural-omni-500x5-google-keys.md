# Add Google API keys

Run this command once for each key. Only the API key is required.

```bash
python3 /Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/scripts/natural_omni/credentials.py add
```

The command prompts for a hidden key, creates a private directory if needed, and
atomically appends it to `~/.config/vbvr/google-keys.json` with mode `0600`.
It does not put the key in shell history, command arguments, repository files, or
logs. An optional `--name lab-key-1` assigns a readable label. Duplicate keys or
names are rejected without replacing the existing file.

If you know the Google Cloud project ID, optionally add `--project YOUR_PROJECT_ID`.
Otherwise the file records `unknown`. All keys without project IDs share one
routing group; the client does not assume that they provide separate quotas.

To list labels and project IDs without displaying credentials:

```bash
python3 /Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex/scripts/natural_omni/credentials.py list
```

The `check` command validates the file format and permissions locally; it does
not prove model access or make Google requests. `--file /private/path/keys.json`
overrides the default location. The optional manual file format is:

```json
{
  "version": 1,
  "keys": [
    {"name": "lab-1", "project": "unknown", "api_key": "PASTE_KEY_LOCALLY"}
  ]
}
```

## Runtime integration

The client enables the pool only when `GOOGLE_API_KEYS_FILE` points to the private
file. Creating the local file alone does not alter an already running Kubernetes
controller. New requests are distributed across project IDs first, then across
keys in that project. Adding more keys to the same project does not increase its
share of requests. Existing campaign concurrency and backoff remain in force.

Each response and ledger entry records only a credential hash, label, and project
ID. All polling and media downloads for an interaction use its original key;
resuming a saved interaction requires that key to remain available. Old requests
without pool metadata continue to use the original `GOOGLE_API_KEY` credential.
An unknown POST result is never automatically resubmitted under another key.

Upload the populated file into the separate Kubernetes Secret using:

```bash
python3 infra/natural-omni-500x5/credentials.py --pool-file "$HOME/.config/vbvr/google-keys.json"
```

The uploader sends credentials only through subprocess stdin, suppresses raw
server diagnostics, and never writes a Secret manifest into the worktree or
gallery. An existing pool Secret requires explicit `--replace`; the original
single-key Secret remains available for old interaction resumes.

The next controller deployment must mount Secret
`natural-omni-500x5-v1-google-pool` read-only with `defaultMode: 256` (`0400`),
and set `GOOGLE_API_KEYS_FILE` to the mounted `keys.json`. It must retain the
original `GOOGLE_API_KEY` environment reference. Before deployment, archive the
current code and controller state, drain active workers, stage and verify the
new module/client, and start a new controller Job so its cache is rebuilt.
Do not change code underneath active workers. No deployment is implied by adding
a local key; the keys must first be present and validated.

Google applies rate limits per project, not per API key. Keys in one project
therefore share quota. Key availability does not establish Omni model access.
New AI Studio keys use Google's current authorization-key mechanism.

Sources: [Google rate limits](https://ai.google.dev/gemini-api/docs/rate-limits),
[Google API keys](https://ai.google.dev/gemini-api/docs/api-key).
