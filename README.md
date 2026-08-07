# Lab M5.07 - Configuration Management with Ansible

**Cloud Engineering Bootcamp - Week 5, Day 4**
**Module:** Cloud Automation & CI/CD

## What This Project Does

Ansible playbooks that configure a server with nginx, git, curl, application
directories, and a custom web server configuration. A GitHub Actions workflow
validates the playbooks on every push.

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
└── .github/workflows/
    └── ansible-ci.yml              # CI pipeline
```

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

## Inventory

`inventory.ini` targets `localhost` over a local connection, so the playbooks
are safe to run and dry-run in any classroom environment — no SSH keys, no cloud
resources.

```ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3

[webservers]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
```

`ansible.cfg` points Ansible at this inventory by default, so `ansible all -m
ping` and every `ansible-playbook` command work without `-i`.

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

## CI/CD

`.github/workflows/ansible-ci.yml` runs on every push and pull request to `main`:

1. Install Ansible and `ansible-lint`
2. `ansible --version` — confirms a valid control-node installation
3. `ansible all -m ping` — confirms the inventory resolves and connects
4. `ansible-lint site.yml webserver.yml role-webserver.yml roles/webserver`
5. `ansible-playbook <playbook> --syntax-check` for all three playbooks
6. `ansible-playbook site.yml --check --diff` — full dry run

## Verified Locally

Run against Ubuntu with `ansible-core` 2.21:

| Check | Result |
|---|---|
| `ansible all -m ping` | `SUCCESS => "ping": "pong"` |
| `ansible-lint` (9 files) | 0 failures, 0 warnings — passes the `production` profile |
| `ansible-playbook site.yml --syntax-check` | pass |
| `ansible-playbook webserver.yml --syntax-check` | pass |
| `ansible-playbook role-webserver.yml --syntax-check` | pass |
| `ansible-playbook site.yml --check --diff` | `ok=6 changed=4 failed=0` |
| `ansible-playbook webserver.yml --check --diff` | `ok=6 changed=5 failed=0` |

## Key Decisions

- **Local connection** used for safe classroom testing
- **Jinja2 templates** for environment-specific configs
- **Role structure** keeps the webserver setup portable
- **`become: true` on the plays** — installing packages and writing under `/opt`
  and `/etc/nginx` needs root; without it the dry run fails on the apt cache task

## Grading Rubric

| Criteria | Points | Where |
|---|---|---|
| Ansible installed and inventory working (`ansible all -m ping`) | 10 | `ansible.cfg`, `inventory.ini` |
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
