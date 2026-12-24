# VPS deployment

This repository is deployed to the existing Helsinki VPS as a Python application managed by systemd. GitHub Actions performs validation and, after a push to `main`, updates the checkout in `/opt/message-classifier` and restarts `message-classifier.service`.

## Prerequisites on the VPS

The existing server must already have:

- Python 3.12 or newer and Git.
- The systemd unit installed as `/etc/systemd/system/message-classifier.service`.
- The environment file `/etc/message-classifier.env` containing `TELEGRAM_BOT_TOKEN`, `OPENAI_API_KEY`, and optionally `OPENAI_MODEL`.
- The application directory `/opt/message-classifier` writable by the SSH deployment user.
- A sudoers rule allowing that user to run `systemctl restart message-classifier.service` and `systemctl is-active message-classifier.service` without a password.

Do not put production secrets in this repository. The service's SQLite state is held in systemd's `StateDirectory=message-classifier`, outside the Git checkout, so updating source does not replace the database.

## GitHub Actions secrets

Create these repository secrets (Settings → Secrets and variables → Actions):

| Secret | Value |
|---|---|
| `VPS_HOST` | VPS IP address or hostname |
| `VPS_USER` | Dedicated SSH deployment user |
| `VPS_SSH_KEY` | Private SSH key for that user |
| `VPS_KNOWN_HOSTS` | Verified SSH host-key line for the VPS |

Obtain the host key fingerprint from the VPS provider console or another trusted channel. Do not blindly trust an unverified `ssh-keyscan` result.

## How deployment works

1. A push to `main` affecting application files starts the workflow.
2. The validation job installs Python dependencies and compiles the Python modules.
3. The deployment job connects over SSH, fetches the latest `main` branch into `/opt/message-classifier`, installs requirements, restarts the systemd service, and verifies that it is active.
4. A manual run is available through Actions → Validate and deploy → Run workflow.

The workflow does not install Docker or Coolify. This project is currently managed by systemd, so the deployment preserves that arrangement.

## Important operational notes

- Configure the SSH user and restricted sudo permissions before enabling the workflow.
- The SSH user needs write access to `/opt/message-classifier`.
- The workflow assumes the systemd unit and environment file have already been provisioned on the VPS. It does not create, overwrite, or print the environment file.
- First deployment should be supervised. Confirm the current service, database location, and backup before enabling automatic deployment.
- If a deployment fails, inspect the GitHub Actions log and check `journalctl -u message-classifier.service` on the VPS. Restore the previous Git revision and restart the service if necessary.
