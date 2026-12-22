# Plan: Customer web chat

- Spec: specs/07-web-chat/spec.md

## 1. Approach
Reuse the existing Next.js QuickBasket visual assets. Connect its customer views through same-origin server rewrites to FastAPI; keep session tokens in memory and secrets server-side.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| app/ | New | Existing design adapted to customer login, chat and tickets |
| next.config.mjs | New | Proxies API requests to local backend |
| package.json | New | Next.js dependencies |
| README.md | Changed | Local startup instructions |

## 3. Data
Session token, chat ID and messages live in page memory; backend returns sources and customer ticket records.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| login | customer ID and last four digits | session | W1 |
| chat | chat ID and message | reply, sources, ticket | W2–W4, W6 |
| tickets | bearer session | own tickets | W5 |
| logout/new chat | current session | cleared view | W7 |

## 5. Screens
Login; customer conversation with source and ticket details; My tickets. Responsive layout.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| Browser checklist | W1–W8 | specs/07-web-chat/tasks.md |

## 7. Risks
The deployed Phase 1 site uses a separate demo backend and cannot provide persistent SQLite customer sessions on a stateless Vercel function. Deployment requires a suitable persistent backend.
