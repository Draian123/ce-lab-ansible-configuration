# Role: `application`

Deploys the demo application as a systemd service using a **release directory +
`current` symlink** layout, then verifies the new version answers its health
check before the play moves on.

```
/opt/ce-lab-app/
├── releases/
│   ├── 1.0.0/app.py
│   └── 1.1.0/app.py
└── current -> releases/1.1.0
```

## Requirements

- Debian/Ubuntu target with systemd
- `become: true`
- Depends on the [`common`](../common/README.md) role (declared in `meta/main.yml`)
  for the `application_user` account

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `application_name` | `ce-lab-app` | Service name, unit filename, env file name |
| `application_version` | `1.0.0` | Release being deployed. Override with `-e application_version=…` |
| `application_user` / `application_group` | `deploy` | Account the service runs as |
| `application_root` | `/opt/ce-lab-app` | Base directory |
| `application_release_dir` | `{{ application_root }}/releases/{{ application_version }}` | This release's directory |
| `application_current_link` | `{{ application_root }}/current` | Symlink to the active release |
| `application_log_dir` | `/var/log/ce-lab-app` | Log destination |
| `application_bind_host` | `127.0.0.1` | Bind address — loopback only, nginx is the entry point |
| `application_port` | `8080` | Listen port |
| `application_packages` | python3, python3-venv | Runtime packages |
| `application_keep_releases` | `3` | Releases retained on disk; older ones are pruned |
| `application_environment` | see `defaults/main.yml` | Key/value pairs written to `/etc/default/<application_name>` |
| `application_health_retries` / `application_health_delay` | `10` / `3` | Health-check polling |

## Application endpoints

| Path | Response |
|---|---|
| `/health` | `200` JSON: status, host, version, environment |
| `/` | `200` JSON: application info |
| anything else | `404` JSON |

## Handlers

| Handler | Fires when |
|---|---|
| `Reload systemd` | The unit file changed |
| `Restart application` | Code, env file, unit, or the `current` symlink changed |

## Idempotency notes

- Handlers are flushed with `meta: flush_handlers` **before** the smoke test, so
  the health check runs against the code that was just deployed rather than the
  previous release.
- `tasks/cleanup.yml` sorts releases by mtime and removes everything past
  `application_keep_releases`, never touching the release being deployed.

## Example

```yaml
- hosts: webservers
  become: true
  roles:
    - role: application
      vars:
        application_version: "1.2.0"
        application_port: 8080
```
