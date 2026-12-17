# Security Policy

## Security Baseline

Azulendar Lite is developed and maintained by GESHA LLC (d/b/a Agints.com) in alignment with our published security architecture and **OWASP ASVS Level 2** controls documented at:

- https://agints.com/security/

### Built-in Controls in Azulendar Lite

- **Parameterized SQL**: All SQLite queries use bound parameters; no dynamic string interpolation of user input into SQL statements.
- **Input Validation**: All API request bodies and query parameters are strictly validated via Pydantic schemas.
- **CSV Formula Neutralization**: Exported CSV cells starting with spreadsheet formula triggers (`=`, `+`, `-`, `@`, `\t`, `\r`) are neutralized prior to download.
- **Rootless Container Execution**: The provided `Dockerfile` and `docker-compose.yml` run as a dedicated non-root user (`UID 10001`), with `no-new-privileges:true` and a read-only root filesystem.
- **Zero Embedded Secrets**: No credentials, API keys, or `.env` files are stored in this repository.

## Reporting a Vulnerability

If you discover a security vulnerability in Azulendar Lite, please report it responsibly rather than opening a public GitHub issue:

- **Email**: security@agints.com
- **Reference**: https://agints.com/security/

Please include a clear description of the issue, steps to reproduce, and any relevant proof-of-concept details. We acknowledge reports within 2 business days and coordinate disclosure once a fix is verified.
