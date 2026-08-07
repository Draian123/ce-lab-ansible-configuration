# Role: `postgresql`

Installs PostgreSQL on the database tier, applies tuning and host-based
authentication, and provisions the application role, database, and privileges.

## Requirements

- Debian/Ubuntu target
- `become: true`
- Collection: `community.postgresql`
- `python3-psycopg2` on the target (installed by the role)
- Depends on the [`common`](../common/README.md) role

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `postgresql_version` | `"16"` | Major version; drives package and path names |
| `postgresql_port` | `5432` | Listen port |
| `postgresql_listen_addresses` | `localhost` | `listen_addresses` directive |
| `postgresql_max_connections` | `100` | Connection limit |
| `postgresql_shared_buffers` | `128MB` | Shared buffer size |
| `postgresql_conf_dir` | `/etc/postgresql/<version>/main` | Config directory |
| `postgresql_allowed_cidrs` | `[]` | CIDRs granted access in `pg_hba.conf` |
| `postgresql_database_name` | `ce_lab_app` | Application database |
| `postgresql_database_user` | `ce_lab_app` | Application role |
| `postgresql_database_password` | `changeme-use-vault` | **Placeholder — store the real value in Ansible Vault** |
| `postgresql_database_encoding` | `UTF8` | Database encoding |

## Configuration strategy

Tuning is written to `conf.d/10-ansible.conf` rather than editing the
distribution's `postgresql.conf`, so package upgrades never conflict with
Ansible-managed settings. `pg_hba.conf` *is* templated in full (it has no
`conf.d`), with `backup: true` so the previous version is kept on the host.

## Handlers

| Handler | Fires when |
|---|---|
| `Reload postgresql` | `pg_hba.conf` changed |
| `Restart postgresql` | `conf.d/10-ansible.conf` changed |

## Idempotency notes

Handlers are flushed before any role/database task runs, so `postgresql_user`
and `postgresql_db` connect to a server already using the intended settings.
The `postgresql_user` task sets `no_log: true` to keep the password out of
console output and CI logs.

## Example

```yaml
- hosts: dbservers
  become: true
  roles:
    - role: postgresql
      vars:
        postgresql_listen_addresses: "*"
        postgresql_allowed_cidrs: ["10.0.1.0/24"]
        postgresql_database_password: "{{ vault_database_password }}"
```
