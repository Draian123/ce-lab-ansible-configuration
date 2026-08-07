# Lab M5.07 - Configuration Management with Ansible

**Cloud Engineering Bootcamp - Week 5, Day 4**
**Module:** Cloud Automation & CI/CD

Ansible automation for a two-tier stack (nginx + application servers in front of
PostgreSQL), covering baseline hardening, application deployment, OS patching,
multi-environment inventories, and a GitHub Actions pipeline that lints,
syntax-checks, converges, and proves idempotency on every push.

---

## 📋 Lab Overview

Use Ansible to automate server configuration management, application deployment, and system updates across multiple EC2 instances.

## 🎯 Learning Objectives

- Write Ansible playbooks for configuration management
- Manage inventory files for multiple environments
- Use Ansible roles for code reusability
- Integrate Ansible with GitHub Actions
- Implement idempotent configuration management

---

## 📁 Repository Structure

```
ce-lab-ansible-configuration/
├── .github/
│   └── workflows/
│       └── ansible-deploy.yml     # lint → syntax-check → converge → deploy
├── ansible/
│   ├── ansible.cfg                # roles path, SSH tuning, privilege escalation
│   ├── requirements.yml           # Galaxy collections
│   ├── inventory/
│   │   ├── dev.ini                # development environment
│   │   ├── prod.ini               # production (2 web + 2 db, via bastion)
│   │   ├── ci.ini                 # localhost, used by the CI converge job
│   │   ├── aws_ec2.yml            # dynamic inventory (EC2 tags → groups)
│   │   └── group_vars/
│   │       ├── all.yml
│   │       ├── webservers.yml
│   │       └── dbservers.yml
│   ├── playbooks/
│   │   ├── site.yml               # everything, in order
│   │   ├── webserver.yml          # common + application + nginx
│   │   ├── database.yml           # common + postgresql
│   │   ├── deploy-app.yml         # app-only rolling deployment
│   │   └── system-update.yml      # OS patching + conditional reboot
│   └── roles/
│       ├── common/                # packages, users, timezone, SSH, firewall
│       ├── nginx/                 # reverse proxy + static site
│       ├── application/           # systemd service, releases + current symlink
│       └── postgresql/            # server, tuning, pg_hba, database + role
├── .ansible-lint
├── .yamllint
├── README.md
└── .gitignore
```

---

## 🚀 Getting Started

### 1. Install the tooling

Ansible needs a Linux/macOS control node (WSL works on Windows):

```bash
python3 -m pip install "ansible-core>=2.16" ansible-lint yamllint
cd ansible
ansible-galaxy collection install -r requirements.yml
```

### 2. Point the inventory at your instances

Edit `ansible/inventory/dev.ini` and replace the `ansible_host` values with your
own EC2 addresses, and `ansible_ssh_private_key_file` with the path to your key
pair. Then confirm Ansible can reach them:

```bash
cd ansible
ansible -i inventory/dev.ini all -m ping
ansible-inventory -i inventory/dev.ini --graph
```

### 3. Dry run, then apply

```bash
ansible-playbook -i inventory/dev.ini playbooks/site.yml --check --diff
ansible-playbook -i inventory/dev.ini playbooks/site.yml
```

All commands below assume you are inside the `ansible/` directory.

---

## 📘 Playbook Usage

### `site.yml` — configure the whole environment

Imports `database.yml` then `webserver.yml`, so the data tier is ready before
the app tier tries to use it.

```bash
ansible-playbook -i inventory/dev.ini playbooks/site.yml
```

### `webserver.yml` — configure the web tier

Runs `common` → `application` → `nginx` against the `webservers` group, then
verifies the site answers through nginx.

```bash
ansible-playbook -i inventory/dev.ini  playbooks/webserver.yml --check --diff
ansible-playbook -i inventory/dev.ini  playbooks/webserver.yml
ansible-playbook -i inventory/prod.ini playbooks/webserver.yml --tags nginx
ansible-playbook -i inventory/dev.ini  playbooks/webserver.yml --limit dev-web-01
```

Production uses `serial: 1`, so nodes are configured one at a time and a
failure stops the rollout (`max_fail_percentage: 0`) before it reaches the rest
of the fleet.

**Tags:** `common`, `baseline`, `app`, `deploy`, `nginx`, `web`, `verify`

### `database.yml` — configure the database tier

Runs `common` → `postgresql` against the `dbservers` group with `serial: 1`, so
two database nodes are never touched at once.

```bash
ansible-playbook -i inventory/dev.ini playbooks/database.yml --check --diff
ansible-playbook -i inventory/dev.ini playbooks/database.yml
```

**Tags:** `common`, `baseline`, `db`, `postgresql`, `verify`

### `deploy-app.yml` — deploy a new application version

Ships a specific release without re-running the full baseline. In production
each node is pulled out of rotation (maintenance flag), updated, health-checked,
and put back before the next node starts.

```bash
ansible-playbook -i inventory/dev.ini  playbooks/deploy-app.yml -e application_version=1.2.0
ansible-playbook -i inventory/prod.ini playbooks/deploy-app.yml -e application_version=1.2.0
```

Rolling back is the same command with an earlier version — that release is still
on disk (`application_keep_releases: 3`), so only the symlink and the service restart
change:

```bash
ansible-playbook -i inventory/prod.ini playbooks/deploy-app.yml -e application_version=1.1.0
```

### `system-update.yml` — patch the fleet

Updates every managed node, reports whether a reboot is required, and reboots
only when you opt in with `-e allow_reboot=true`. Afterwards it asserts that
nginx / PostgreSQL came back up.

```bash
ansible-playbook -i inventory/dev.ini  playbooks/system-update.yml --check
ansible-playbook -i inventory/dev.ini  playbooks/system-update.yml
ansible-playbook -i inventory/prod.ini playbooks/system-update.yml -e allow_reboot=true
```

---

## 📦 Roles

| Role | Purpose | Documentation |
|---|---|---|
| `common` | Base packages, timezone, deploy user, SSH hardening, ufw | [README](ansible/roles/common/README.md) |
| `nginx` | Reverse proxy, static site, health endpoint | [README](ansible/roles/nginx/README.md) |
| `application` | systemd service, release directories, health check | [README](ansible/roles/application/README.md) |
| `postgresql` | Server, tuning, `pg_hba.conf`, database provisioning | [README](ansible/roles/postgresql/README.md) |

Each role follows the standard layout — `defaults/`, `tasks/`, `handlers/`,
`templates/`, `files/`, `meta/` — so every tunable has a documented default and
can be overridden from `group_vars`, `host_vars`, or `-e` on the command line.
`application` and `postgresql` declare `common` as a `meta` dependency, so the
baseline is guaranteed to exist no matter which playbook is run.

---

## 🗂 Inventory Management

### Static, multi-environment

| Inventory | Hosts | Notes |
|---|---|---|
| `inventory/dev.ini` | 1 web, 1 db | Direct SSH, `env_name=dev` |
| `inventory/prod.ini` | 2 web, 2 db (primary/replica) | Reached through a bastion via `ProxyCommand`, `env_name=prod` |
| `inventory/ci.ini` | `localhost` | Used by the CI converge job; no SSH, no cloud resources |

`env_name` drives environment-specific behaviour (rollout batch size, server
names, banners), which is why it is defined **per inventory** and deliberately
left out of `group_vars/all.yml` — a value there would outrank all three files.

`group_vars/` lives inside `inventory/` so it is adjacent to the inventory
files and is picked up regardless of which playbook is run:

- `all.yml` — project name, timezone, admin user
- `webservers.yml` — nginx/app settings, open ports 22/80/443
- `dbservers.yml` — PostgreSQL settings, database name, open ports 22/5432

### Dynamic (AWS EC2)

`inventory/aws_ec2.yml` builds the inventory from the EC2 API instead of
hard-coded IPs. Instances tagged `Role=webserver` land in `webservers`, and
`Environment=dev` lands in `dev`, so scaling the ASG changes nothing in git.

```bash
pip install boto3
export AWS_PROFILE=your-profile

ansible-inventory -i inventory/aws_ec2.yml --graph
ansible-playbook  -i inventory/aws_ec2.yml playbooks/webserver.yml --limit webservers
```

Required tags on each instance: `Project=ce-lab-ansible`, `Role`, `Environment`,
`Name`. Responses are cached for 5 minutes to avoid hammering the API.

---

## 🔄 Idempotency

Every task is written so a second run changes nothing:

- **State, not commands.** Module state (`present`, `started`, `link`) rather
  than `shell`/`command`, so Ansible can tell whether work is needed.
- **Read-only tasks are marked.** Cache refreshes, health checks, and `wait_for`
  probes use `changed_when: false`; they inspect the host, they do not alter it.
- **Handlers for restarts.** Services restart only when a template, unit file, or
  release symlink actually changed — not on every run.
- **Validated writes.** `visudo -csf`, `sshd -t`, and `nginx -t` reject a broken
  render before it lands on disk.
- **Ordered handler flushes.** `meta: flush_handlers` runs pending restarts
  *before* health checks, so smoke tests hit the new configuration.

The CI pipeline enforces this: `webserver.yml` runs twice against the runner, and
the build fails unless the second run reports `changed=0`.

---

## ⚙️ CI/CD Integration

`.github/workflows/ansible-deploy.yml` runs on every push and pull request to
`main`, and can be triggered manually for a targeted deployment.

| Job | What it does |
|---|---|
| **lint** | `yamllint` + `ansible-lint` (moderate profile) over the whole `ansible/` tree |
| **syntax-check** | Matrix over all 5 playbooks × dev and prod inventories, plus `ansible-inventory --graph` |
| **converge** | `--check` dry run, then a real converge of `webserver.yml` against the runner, then a **second run that must report `changed=0`**, then `curl`s the deployed endpoints |
| **deploy** | Runs on push to `main` or manual dispatch; loads the SSH key from secrets, dry-runs, then applies. Skips itself automatically when the secret is absent, so forks and PRs never touch infrastructure |

### Manual deployment

Actions → **Ansible CI/CD** → *Run workflow*, then choose environment
(`dev`/`prod`), playbook, and application version.

### Required repository secrets

| Secret | Purpose |
|---|---|
| `ANSIBLE_SSH_PRIVATE_KEY` | Private key for the deployment user. Without it the deploy job skips |
| `ANSIBLE_VAULT_PASSWORD` | Vault password, if you encrypt variables. Optional |

The key is written with `chmod 600` and removed in an `if: always()` step so it
never survives the job.

---

## 🔐 Secrets with Ansible Vault

`postgresql_database_password` ships as the placeholder `changeme-use-vault`, and
`database.yml` prints a warning while it stays that way. To do it properly:

```bash
cd ansible
ansible-vault create inventory/group_vars/dbservers/vault.yml
# vault_database_password: <real password>
```

Then reference it from the plain-text vars file and run with `--ask-vault-pass`
(or `--vault-password-file`):

```yaml
postgresql_database_password: "{{ vault_database_password }}"
```

`.vault_pass` is git-ignored. The task that creates the database role sets
`no_log: true`, so the password never reaches the console or CI logs.

---

## 🧪 Testing

```bash
cd ansible

# Static analysis
yamllint -c ../.yamllint .
ansible-lint .

# Parse without connecting to anything
ansible-playbook -i inventory/dev.ini playbooks/site.yml --syntax-check

# Dry run showing exactly what would change
ansible-playbook -i inventory/dev.ini playbooks/site.yml --check --diff

# Idempotency check: run twice, the second must report changed=0
ansible-playbook -i inventory/dev.ini playbooks/webserver.yml
ansible-playbook -i inventory/dev.ini playbooks/webserver.yml
```

---

## ✅ Submission Requirements

| Requirement | Where it lives |
|---|---|
| Server configuration playbooks | `playbooks/webserver.yml`, `playbooks/database.yml`, `playbooks/site.yml` |
| Application deployment playbook | `playbooks/deploy-app.yml` |
| System update playbook | `playbooks/system-update.yml` |
| Reusable roles, proper structure | `roles/common`, `roles/nginx`, `roles/application`, `roles/postgresql` |
| Multi-environment inventory | `inventory/dev.ini`, `inventory/prod.ini`, `inventory/group_vars/` |
| Dynamic inventory | `inventory/aws_ec2.yml` |
| CI/CD integration | `.github/workflows/ansible-deploy.yml` |
| Playbook usage instructions | This README |
| Role documentation | A `README.md` in each role |

## 🎓 Grading Rubric

| Criteria | Points |
|----------|--------|
| **Playbook Development** | 30 |
| **Role Structure** | 25 |
| **CI/CD Integration** | 25 |
| **Documentation** | 20 |
| **Total** | 100 |

## 📚 Resources

- [Ansible Documentation](https://docs.ansible.com/)
- [Ansible Galaxy](https://galaxy.ansible.com/)
- [Ansible Best Practices](https://docs.ansible.com/ansible/latest/user_guide/playbooks_best_practices.html)

## 🚀 Submission

**Reminder:** After pushing your work and opening a PR:
- Copy the **PR URL**
- Paste it into the **Lab Submission** field in the Student Portal
