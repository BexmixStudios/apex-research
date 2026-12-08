# Privacy and security rules (public repository)

- Contains only code, configuration and simulated research results on public market data.
- Never committed: names, contact details, account numbers or balances, real trade records,
  Google Drive/Docs links or IDs, credentials, tokens or keys.
- Real trading records stay in the owner's private Google Drive. Data flows one way only:
  this repo → private Drive reports. Nothing flows from private sources into this repo.
- No secrets are configured, and none are needed: the workflow downloads public prices only.
- Runs exclusively on GitHub-hosted runners. No self-hosted runners, webhooks, open ports or
  any connection to a personal computer.
- Workflows trigger only on schedule, manual dispatch and pushes to this repo (never on
  pull requests from forks), and `scripts/privacy_check.py` blocks every run if a file
  looks like it contains private data.
