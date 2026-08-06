# Scry

Scry is a passive, plugin-based public OSINT framework. Version 0.2 validates phone numbers, reports conservative numbering metadata, generates exact-match search links, and can discover and verify phone-number references on publicly accessible web pages.

## Legal and safety boundary

Scry searches ordinary publicly indexed pages only. It does **not** authenticate, probe private accounts, trigger recovery flows, test service registration, bypass access controls, or identify a subscriber from carrier systems. Use it only for lawful, authorised work.

## Install or upgrade

```bash
cd scry
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

After replacing an older checkout, reinstall with:

```bash
python -m pip install -e . --upgrade
```

## Use

Metadata and generated links only:

```bash
scry scan "0412 345 678" --region AU
```

Actively search public indexes and verify accessible pages:

```bash
scry scan "0412 345 678" --region AU --search
scry scan "0412 345 678" --region AU --search --max-results 12 --json report.json
```

## Evidence levels

- `0.95`: complete number verified in the visible text of a public page.
- `0.55`: exact number present in a public search snippet, but page verification failed.
- `0.45`: search result existed, but the number was not confirmed in accessible page text.
- `0.20`: unverified result with no exact snippet match.

Search engines and public pages can rate-limit requests or return stale results. Scry reports those limitations rather than treating them as verified evidence.
