# Azulendar Lite

**Open-source public-safety watch and shift roster core (Apache 2.0)** by GESHA LLC (d/b/a [Agints.com](https://agints.com)).

Azulendar Lite provides a lightweight, self-hosted FastAPI + SQLite watch roster, shift assignment manager, peer shift-trade workflow, and open CSV roster exporter seeded with synthetic sample data for the fictional **Metro Police Department**.

---

## Core Capabilities (Lite Edition)

1. **Watch & Shift Roster Viewer**: Filter shifts by watch (`1st Watch`, `2nd Watch`, `3rd Watch`), division, status, or keyword search.
2. **Shift Assignment & Status Management**: Create new shift assignments and update officer assignments, beats, hours, or duty statuses (`Scheduled`, `On Duty`, `Covered`, `Off`).
3. **Peer Shift-Trade Workflow**: Officers submit peer shift-trade requests; supervisors approve or deny with one click, automatically updating the roster on approval.
4. **Open CSV Roster Export**: Download filtered or full rosters in RFC 4180 CSV format with spreadsheet formula-injection neutralization.
5. **REST API & OpenAPI Docs**: Built-in `GET /health` readiness probe and interactive OpenAPI documentation at `/docs`.

---

## Quickstart

### Run with Docker Compose (Recommended)

```bash
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000) for the web UI and [http://localhost:8000/docs](http://localhost:8000/docs) for OpenAPI docs.

### Run Locally with Python 3.11+

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

### Run Automated Tests

```bash
pytest -v
```

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service liveness and SQLite readiness check |
| `GET` | `/docs` | Interactive OpenAPI / Swagger UI |
| `GET` | `/api/shifts` | List watch shifts (`watch`, `division`, `status`, `q` filters) |
| `POST` | `/api/shifts` | Create a new shift assignment |
| `PATCH` | `/api/shifts/{shift_id}` | Update shift assignment, beat, hours, or status |
| `GET` | `/api/trades` | List peer shift-trade requests (`status` filter) |
| `POST` | `/api/trades` | Submit a peer shift-trade request |
| `PATCH` | `/api/trades/{trade_id}` | Supervisor approve/deny toggle (approval updates shift roster) |
| `GET` | `/api/export/roster.csv` | Export roster as sanitized CSV |

---

## Azulendar Lite vs. Azulendar Enterprise Sovereign Edition

| Capability | Azulendar Lite (Apache 2.0) | Azulendar Enterprise Sovereign Edition |
| :--- | :--- | :--- |
| Watch & Shift Roster Viewer | Included | Included |
| Shift Assignment & Status Updates | Included | Included |
| Basic Peer Shift-Trade Requests & Approve/Deny | Included | Included + multi-tier chain-of-command routing |
| Open CSV Roster Export | Included | Included + automated ERP & payroll connectors |
| REST API, `/health` & OpenAPI `/docs` | Included | Included + SAML/OIDC agency SSO & RBAC |
| Statutory Overtime & Bargaining-Unit Rule Engine | Not included | Included (configurable FLSA / CBA compliance) |
| Seniority Vacation & Shift Bidding Optimizer | Not included | Included |
| Court-Subpoena & Minimum-Rest Conflict Detection | Not included | Included |
| Sovereign Enclave Deployment & High-Availability SLA | Self-managed single node | Dual-region failover & 24/7/365 support SLA |
| Security & Compliance Posture | OWASP ASVS L2 baseline | Full sovereign audit trails & compliance package |

For enterprise deployments, agency pilots, or security documentation, visit [https://agints.com](https://agints.com) and [https://agints.com/security/](https://agints.com/security/).

---

## License

Licensed under the **Apache License, Version 2.0**. See [LICENSE](./LICENSE) for full terms.
