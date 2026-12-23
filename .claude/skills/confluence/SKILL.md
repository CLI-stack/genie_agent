# Confluence Skill

Read, update, or search Confluence pages using the REST API.

## Trigger
`/confluence`

## Usage
```
/confluence get   <page_id>                    # read and display page content
/confluence get   <page_id> --raw              # raw storage HTML only (header goes to stderr)
/confluence ver   <page_id>                    # show current version number
/confluence put   <page_id> <html_file>        # update page body from a file (positional, no --file flag)
/confluence put   <page_id> --stdin            # update page body from stdin
/confluence find  <title keywords>             # search pages by title
```

`get`, `ver` and `put` use the Confluence v2 pages API (`/wiki/api/v2/pages/{id}`); the v1
`/rest/api/content/{id}` endpoint now returns HTTP 410. `find` still uses the v1 CQL search.

Page IDs are the numeric part of Confluence URLs:
  https://amd.atlassian.net/wiki/spaces/MSIP/pages/**1767896436**/...

---

## Credentials

Read automatically from environment or:
  `/proj/rtg_oss_feint1/FEINT_AI_AGENT/abinbaba/rosenhorn_agent_flow/main_agent/script/atlassian_env.csh`

Variables used: `CONFLUENCE_URL`, `CONFLUENCE_USERNAME`, `CONFLUENCE_API_TOKEN`

---

## Execution Model

Always use the Python helper script directly via Bash — do NOT call the REST API manually with curl in the main session.

Script path (relative to users/abinbaba):
  `script/confluence.py`

### Read a page
```bash
python3 script/confluence.py get <page_id>
python3 script/confluence.py get <page_id> --raw   # raw HTML for editing
```

`get --raw` writes ONLY the storage body to stdout; the `Title / Version / Page ID` header goes to
stderr. So `get --raw > file.html` produces a file that is safe to edit and push back as-is. (Plain
`get` without `--raw` still prints the header, for humans.) `put` refuses any body that starts with
that header, because it would otherwise be published as visible page text.

### Get version number only
```bash
python3 script/confluence.py ver <page_id>
```

### Update a page
For updates, always:
1. First run `get --raw` to fetch the current body
2. Make the targeted change (string replace or inject new HTML)
3. Write modified HTML to a temp file
4. Run `put` with the temp file

```bash
# Step 1 — get raw body
python3 script/confluence.py get <page_id> --raw > /tmp/page_body.html

# Step 2 — edit /tmp/page_body.html (Python/sed/etc.)

# Step 3 — check nobody edited the page since step 1, then push
python3 script/confluence.py ver <page_id>        # must equal the version you fetched
python3 script/confluence.py put <page_id> /tmp/page_body.html
```

`put` reads the current version and publishes version+1, so it does not detect an edit made between
your fetch and your push. Compare `ver` with the version you fetched (and re-read the page afterwards)
when others may be editing it.

Or for small inline changes, pipe directly:
```bash
python3 script/confluence.py get <page_id> --raw \
  | sed 's/old text/new text/g' \
  | python3 script/confluence.py put <page_id> --stdin
```

### Search pages
```bash
python3 script/confluence.py find "Godavari status July"
```

---

## Common Patterns

### Append a new section to a page
```python
# In Python — fetch body, append, push
import subprocess, re

raw = subprocess.check_output(['python3', 'script/confluence.py', 'get', PAGE_ID, '--raw']).decode()
new_section = '<p><strong>New content</strong></p>'
new_body = raw + new_section
with open('/tmp/new_body.html', 'w') as f:
    f.write(new_body)
subprocess.run(['python3', 'script/confluence.py', 'put', PAGE_ID, '/tmp/new_body.html'])
```

### Update a specific cell by local-id
```bash
python3 script/confluence.py get <page_id> --raw | python3 -c "
import sys, re
body = sys.stdin.read()
body = re.sub(r'(<p local-id=\"TARGET_ID\">).*?(</p>)', r'\g<1>NEW VALUE\g<2>', body)
# handle self-closing: <p local-id=\"ID\" />
body = body.replace('<p local-id=\"TARGET_ID\" />', '<p local-id=\"TARGET_ID\">NEW VALUE</p>')
print(body)
" | python3 script/confluence.py put <page_id> --stdin
```

---

## Known Page IDs

| Page | ID |
|------|----|
| Godavari status June 2026 | `1718619227` |
| Godavari status July 2026 | `1767896436` |
| Godavari status August 2026 | `1820308589` |
| Godavari status September 2026 | `1923106924` |
| Godavari status October 2026 | `2021197082` |
| Godavari status November 2026 | `2107215592` |
| Godavari status December 2026 | `2219737820` |
| Godavari WNS/TNS and Area Trend (Sep-Dec 2026) | `2222556549` |
