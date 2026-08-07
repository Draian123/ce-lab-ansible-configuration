# Role: `common`

Baseline configuration applied to **every** managed node before any tier-specific
role runs. Installs base packages, sets the timezone, creates the deployment
user, hardens SSH, and configures the host firewall.

## Requirements

- Debian/Ubuntu target (`ansible_os_family == "Debian"`)
- Collections: `community.general`, `ansible.posix` (see `ansible/requirements.yml`)
- `become: true`

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `common_packages` | curl, git, htop, unzip, vim, python3-pip, ca-certificates | Base packages installed on every node |
| `common_timezone` | `Etc/UTC` | System timezone |
| `common_admin_user` | `deploy` | Admin/deployment account created by the role |
| `common_admin_groups` | `[sudo]` | Supplementary groups for the admin user |
| `common_admin_ssh_key` | `""` | Public key installed for the admin user. Empty means skip |
| `common_firewall_enabled` | `true` | Set to `false` to skip ufw entirely (used in CI) |
| `common_firewall_allowed_ports` | `[22]` | TCP ports opened inbound |
| `common_ssh_harden` | `true` | Set to `false` where sshd is managed elsewhere |
| `common_ssh_permit_root_login` | `"no"` | Value written for `PermitRootLogin` |
| `common_ssh_password_authentication` | `"no"` | Value written for `PasswordAuthentication` |
| `common_apt_cache_valid_time` | `3600` | Seconds before the apt cache is refreshed |

## Handlers

| Handler | Fires when |
|---|---|
| `Restart sshd` | `sshd_config` changed |
| `Restart cron` | The timezone changed |

## Idempotency notes

- `sshd_config` edits use `lineinfile` with `validate: sshd -t`, so a malformed
  config is rejected before it is written.
- The sudoers drop-in is validated with `visudo -csf`.
- The apt cache refresh is marked `changed_when: false` — refreshing metadata is
  not a change to the host's state.

## Example

```yaml
- hosts: all
  become: true
  roles:
    - role: common
      vars:
        common_timezone: Europe/Madrid
        common_firewall_allowed_ports: [22, 80, 443]
```
