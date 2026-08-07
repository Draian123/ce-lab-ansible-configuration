# Role: `nginx`

Installs nginx and configures it as the public entry point for the web tier:
static assets served from disk, everything else reverse-proxied to the
application service created by the [`application`](../application/README.md) role.

## Requirements

- Debian/Ubuntu target
- `become: true`
- The `application` role (or something else) listening on
  `nginx_upstream_host:nginx_upstream_port`

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `nginx_package` / `nginx_service` | `nginx` | Package and service name |
| `nginx_worker_processes` | `auto` | `worker_processes` directive |
| `nginx_worker_connections` | `1024` | `worker_connections` directive |
| `nginx_keepalive_timeout` | `65` | Keep-alive timeout in seconds |
| `nginx_client_max_body_size` | `10m` | Max upload size |
| `nginx_gzip_enabled` | `true` | Toggle gzip compression |
| `nginx_server_name` | `localhost` | `server_name` for the virtual host |
| `nginx_listen_port` | `80` | Port the virtual host listens on |
| `nginx_site_name` | `ce-lab-app` | Basename of the vhost file and upstream block |
| `nginx_remove_default_site` | `true` | Remove `sites-enabled/default` |
| `nginx_upstream_host` | `127.0.0.1` | Application host |
| `nginx_upstream_port` | `8080` | Application port |
| `nginx_static_root` | `/var/www/ce-lab-app` | Document root for static files |

## Endpoints configured

| Path | Behaviour |
|---|---|
| `/nginx-health` | Returns `200 ok` from nginx itself — never proxied, so it stays up when the app is down. Used by the role's smoke test and by the load balancer |
| `/` | Serves the templated `index.html` |
| `/static/` | Serves files from `nginx_static_root` with a 7-day cache |
| everything else | Proxied to the upstream application |

## Handlers

| Handler | Fires when |
|---|---|
| `Reload nginx` | `nginx.conf`, the vhost, or the enabled-site symlink changed |
| `Restart nginx` | Available for callers that need a full restart |

## Idempotency notes

`nginx.conf` is written with `validate: nginx -t -c %s`, so a broken template
fails the task instead of taking the web tier down. The role finishes by
polling `/nginx-health` and fails the play if nginx never answers.

## Example

```yaml
- hosts: webservers
  become: true
  roles:
    - role: nginx
      vars:
        nginx_server_name: app.example.com
        nginx_upstream_port: 8080
```
