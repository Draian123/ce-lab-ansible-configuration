# Lab M5.07 - Configuration Management with Ansible

**Cloud Engineering Bootcamp - Week 5, Day 4**
**Module:** Cloud Automation & CI/CD

## What This Project Does

Ansible playbooks that configure a server with nginx, git, curl, application
directories, and a custom web server configuration. A GitHub Actions workflow
validates the playbooks on every push.

The repository has two layers:

1. **The core lab** (repository root) — playbooks targeting `localhost` over a
   local connection, safe to dry-run anywhere.
2. **An extended multi-tier project** (`ansible/`) — the same ideas applied to a
   real fleet: nginx + application servers in front of PostgreSQL, with
   multi-environment inventories, dynamic AWS inventory, and an idempotency-
   enforcing pipeline. See [Extended Project](#extended-project) below.

---

## Project Structure

```
.
├── .gitignore                      # Keeps .venv out of the repo
├── ansible.cfg                     # Ansible defaults
├── inventory.ini                   # Target hosts
├── group_vars/
│   └── all.yml                     # Shared variables
├── templates/
│   └── app.conf.j2                 # Application config template
├── roles/
│   └── webserver/                  # Reusable webserver role
│       ├── tasks/main.yml
│       ├── templates/index.html.j2
│       ├── defaults/main.yml
│       ├── handlers/main.yml
│       └── meta/main.yml
├── site.yml                        # Base configuration playbook
├── webserver.yml                   # Web server playbook
├── role-webserver.yml              # Playbook that applies the role
├── .github/workflows/
│   ├── ansible-ci.yml              # CI pipeline (lint + syntax + dry-run)
│   └── ansible-deploy.yml          # CI/CD for the extended project
└── ansible/                        # Extended multi-tier project
```

---

## How to Run

```bash
# Install Ansible
python3 -m venv .venv
source .venv/bin/activate
pip install ansible ansible-lint

# Verify the control node and inventory
ansible --version
ansible all -m ping

# Dry-run base config
ansible-playbook site.yml --check --diff

# Dry-run web server config
ansible-playbook webserver.yml --check --diff

# Lint and syntax-check the role
ansible-lint roles/webserver
ansible-playbook role-webserver.yml --syntax-check

# Apply for real (requires sudo)
ansible-playbook site.yml
ansible-playbook webserver.yml
ansible-playbook role-webserver.yml
```

**Note:** if the project sits in a world-writable directory (e.g. `/mnt/...` on
WSL), Ansible ignores `ansible.cfg` for safety — add `-i inventory.ini` to every
command. If your sudo requires a password, add `--ask-become-pass`.

### What each playbook does

| Playbook | Hosts | Purpose |
|---|---|---|
| `site.yml` | `local` | Updates the apt cache, installs nginx/git/curl, creates the application directories, renders `app.conf` from the Jinja2 template |
| `webserver.yml` | `webservers` | Installs nginx, creates the document root, deploys the templated index page, writes and enables an nginx virtual host, reloads nginx via handler |
| `role-webserver.yml` | `webservers` | Applies the reusable `webserver` role with the document root and server name overridden |

`role-webserver.yml` is linted and syntax-checked rather than dry-run: the role's
"Ensure nginx is running" task talks to systemd, which is not available in every
environment (plain WSL, Docker containers).

---

## Variables and Templating

`group_vars/all.yml` is loaded automatically for every host and drives both the
playbooks and the templates:

| Variable | Value | Used for |
|---|---|---|
| `app_name` | `bootcamp-app` | Directory names, vhost filename, log names |
| `app_environment` | `development` | Switches template output (see below) |
| `app_port` | `8080` | Application port in `app.conf` |
| `deploy_user` | `lookup('env', 'USER')` | Owner of the application directories |
| `packages` | nginx, git, curl | Installed by `site.yml` |
| `app_directories` | 4 paths under `/opt` and `/var/www` | Created by `site.yml` |
| `nginx_worker_processes` | `2` | Worker count in `app.conf` |
| `nginx_server_name` | `localhost` | `server_name` in the vhost |

`deploy_user` uses a lookup because the directories have to be owned by a user
that actually exists, or Ansible fails with `chown failed: failed to look up
user ...`. `lookup('env', 'USER')` is evaluated on the control node, so it always
resolves to the login name of whoever runs the playbook.

`templates/app.conf.j2` is environment-aware — the same template produces
different output depending on `app_environment`:

```jinja
max_connections = {% if app_environment == 'production' %}1024{% else %}256{% endif %}
level = {% if app_environment == 'production' %}WARNING{% else %}DEBUG{% endif %}
```

Override it at run time without touching a file:

```bash
ansible-playbook site.yml --check --diff -e app_environment=production
```

---

## The `webserver` Role

Roles package tasks, templates, defaults, and handlers into a portable unit.

```
roles/webserver/
├── defaults/main.yml        # webserver_port, webserver_document_root, ...
├── tasks/main.yml           # install nginx, create doc root, deploy index, start service
├── templates/index.html.j2  # environment-aware landing page
├── handlers/main.yml        # Restart nginx
└── meta/main.yml            # role metadata
```

| Variable | Default | Description |
|---|---|---|
| `webserver_port` | `80` | Port the vhost listens on |
| `webserver_document_root` | `/var/www/html` | Document root |
| `webserver_server_name` | `localhost` | Server name |
| `webserver_packages` | `[nginx]` | Packages to install |

Every default is overridable by the calling playbook, which is what makes the
role reusable — `role-webserver.yml` points it at `/var/www/{{ app_name }}`
without editing the role.

This role is a portable baseline, not a copy of `webserver.yml`. It covers
packages, document root, and index page; `webserver.yml` goes further by writing
an nginx virtual host and enabling the site.

---

## CI/CD

`.github/workflows/ansible-ci.yml` runs on every push and pull request to `main`:

1. Install Ansible and `ansible-lint`
2. `ansible --version` — confirms a valid control-node installation
3. `ansible all -m ping` — confirms the inventory resolves and connects
4. `ansible-lint site.yml webserver.yml role-webserver.yml roles/webserver`
5. `ansible-playbook <playbook> --syntax-check` for all three playbooks
6. `ansible-playbook site.yml --check --diff` — full dry run

A second workflow, `ansible-deploy.yml`, covers the extended project.

---

## Verified Locally

Run against Ubuntu with `ansible-core` 2.21:

| Check | Result |
|---|---|
| `ansible all -m ping` | `SUCCESS => "ping": "pong"` |
| `ansible-lint` (core lab, 9 files) | 0 failures, 0 warnings — passes the `production` profile |
| `ansible-playbook site.yml --syntax-check` | pass |
| `ansible-playbook webserver.yml --syntax-check` | pass |
| `ansible-playbook role-webserver.yml --syntax-check` | pass |
| `ansible-playbook site.yml --check --diff` | `ok=6 changed=4 failed=0` |
| `ansible-playbook webserver.yml --check --diff` | `ok=6 changed=5 failed=0` |

---

## Key Decisions

- **Local connection** used for safe classroom testing
- **Jinja2 templates** for environment-specific configs
- **Role structure** keeps the webserver setup portable
- **`become: true` on the plays** — installing packages and writing under `/opt`
  and `/etc/nginx` needs root; without it the dry run fails on the apt cache task

---

# Extended Project

Everything under `ansible/` applies the same concepts to a realistic two-tier
fleet. It is additional work beyond the core lab requirements.

## Structure

```
ansible/
├── ansible.cfg
├── requirements.yml                # Galaxy collections
├── inventory/
│   ├── dev.ini                     # development
│   ├── prod.ini                    # production (2 web + 2 db, via bastion)
│   ├── ci.ini                      # localhost, used by the converge job
│   ├── aws_ec2.yml                 # dynamic inventory (EC2 tags → groups)
│   └── group_vars/
├── playbooks/
│   ├── site.yml                    # everything, in order
│   ├── webserver.yml               # common + application + nginx
│   ├── database.yml                # common + postgresql
│   ├── deploy-app.yml              # app-only rolling deployment
│   └── system-update.yml           # OS patching + conditional reboot
└── roles/
    ├── common/                     # packages, users, timezone, SSH, firewall
    ├── nginx/                      # reverse proxy + static site
    ├── application/                # systemd service, releases + current symlink
    └── postgresql/                 # server, tuning, pg_hba, database + role
```

Each role has its own README:
[`common`](ansible/roles/common/README.md) ·
[`nginx`](ansible/roles/nginx/README.md) ·
[`application`](ansible/roles/application/README.md) ·
[`postgresql`](ansible/roles/postgresql/README.md)

## Usage

All commands run from inside `ansible/`.

```bash
ansible-galaxy collection install -r requirements.yml

ansible -i inventory/dev.ini all -m ping
ansible-inventory -i inventory/dev.ini --graph

# Configure the whole environment
ansible-playbook -i inventory/dev.ini playbooks/site.yml --check --diff
ansible-playbook -i inventory/dev.ini playbooks/site.yml

# Per-tier, tag-scoped, or host-limited
ansible-playbook -i inventory/prod.ini playbooks/webserver.yml --tags nginx
ansible-playbook -i inventory/dev.ini  playbooks/webserver.yml --limit dev-web-01
ansible-playbook -i inventory/dev.ini  playbooks/database.yml

# Deploy a version, and roll back by naming an older one
ansible-playbook -i inventory/prod.ini playbooks/deploy-app.yml -e application_version=1.2.0
ansible-playbook -i inventory/prod.ini playbooks/deploy-app.yml -e application_version=1.1.0

# Patch the fleet (reboots are opt-in)
ansible-playbook -i inventory/prod.ini playbooks/system-update.yml -e allow_reboot=true
```

Production uses `serial: 1`, so nodes are configured one at a time and a failure
stops the rollout (`max_fail_percentage: 0`) before it reaches the rest of the
fleet.

## Inventory

| Inventory | Hosts | Notes |
|---|---|---|
| `inventory/dev.ini` | 1 web, 1 db | Direct SSH, `env_name=dev` |
| `inventory/prod.ini` | 2 web, 2 db | Reached through a bastion via `ProxyCommand`, `env_name=prod` |
| `inventory/ci.ini` | `localhost` | Used by the converge job; no SSH, no cloud resources |

`env_name` drives environment-specific behaviour (rollout batch size, server
names, banners), which is why it is defined **per inventory** and deliberately
left out of `group_vars/all.yml` — a value there would outrank all three files.
`group_vars/` lives inside `inventory/` so it is adjacent to the inventory files
and loads regardless of which playbook runs.

`inventory/aws_ec2.yml` builds the inventory from the EC2 API instead of
hard-coded IPs — instances tagged `Role=webserver` land in `webservers`:

```bash
pip install boto3
ansible-inventory -i inventory/aws_ec2.yml --graph
ansible-playbook  -i inventory/aws_ec2.yml playbooks/webserver.yml --limit webservers
```

## Idempotency

Every task is written so a second run changes nothing:

- **State, not commands** — module state (`present`, `started`, `link`) rather
  than `shell`/`command`, so Ansible can tell whether work is needed
- **Read-only tasks are marked** — cache refreshes, health checks, and
  `wait_for` probes use `changed_when: false`
- **Handlers for restarts** — services restart only when a template, unit file,
  or release symlink actually changed
- **Validated writes** — `visudo -csf`, `sshd -t`, and `nginx -t` reject a broken
  render before it lands on disk
- **Ordered handler flushes** — `meta: flush_handlers` runs pending restarts
  *before* health checks, so smoke tests hit the new configuration

`ansible-deploy.yml` enforces this: it converges `webserver.yml` against the
runner, runs it a second time, and fails the build unless the second run reports
`changed=0`.

## Secrets with Ansible Vault

`postgresql_database_password` ships as the placeholder `changeme-use-vault`, and
`database.yml` prints a warning while it stays that way. To do it properly:

```bash
ansible-vault create inventory/group_vars/vault.yml
# vault_database_password: <real password>
ansible-playbook -i inventory/dev.ini playbooks/database.yml --ask-vault-pass
```

Then reference it: `postgresql_database_password: "{{ vault_database_password }}"`.
`.vault_pass` is git-ignored, and the task creating the database role sets
`no_log: true` so the password never reaches CI logs.

---

## Grading Rubric

| Criteria | Points | Where |
|---|---|---|
| Ansible installed and inventory working (`ansible all -m ping`) | 10 | `ansible.cfg`, `inventory.ini`, CI step 3 |
| Base playbook installs packages and creates directories | 20 | `site.yml` |
| Jinja2 template renders environment-specific config | 15 | `templates/app.conf.j2` |
| Webserver playbook deploys nginx virtual host and index page | 20 | `webserver.yml`, `roles/webserver/templates/index.html.j2` |
| Reusable role with tasks, templates, defaults, handlers | 15 | `roles/webserver/`, `role-webserver.yml` |
| GitHub Actions workflow passes lint and syntax check | 10 | `.github/workflows/ansible-ci.yml` |
| Documentation (README with run instructions) | 10 | This file |

## Key Takeaways

- Ansible is agentless — it connects over SSH (or locally) with no daemon to install on targets
- Playbooks are declarative — you describe the desired state, Ansible figures out the steps
- Jinja2 templates keep configuration DRY across environments
- Roles package related tasks, templates, and variables for reuse across projects
- CI integration catches broken playbooks before they reach production

## Resources

- [Ansible Documentation](https://docs.ansible.com/)
- [Ansible Galaxy](https://galaxy.ansible.com/)
- [Ansible Best Practices](https://docs.ansible.com/ansible/latest/user_guide/playbooks_best_practices.html)
