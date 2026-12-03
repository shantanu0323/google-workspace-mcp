# Google Workspace MCP Server

Your own MCP server for full Google Workspace access from Claude Desktop or Claude Code.

**Gmail (send + read) · Drive · Calendar · Docs · Sheets · Slides · Forms · Tasks · Contacts**

Built with FastMCP. Uses your own Google Cloud OAuth credentials. You own everything.

---

## Setup

### 1. Google Cloud Console (you do this in your browser)

1. Go to https://console.cloud.google.com → Create a new project
2. Enable these APIs (APIs & Services → Library):
   - Gmail, Calendar, Drive, Docs, Sheets, Slides, Forms, Tasks, People, Google Meet
3. Set up OAuth consent screen (APIs & Services → OAuth consent screen → Audience):
   - Choose **External**
   - Set publishing status to **In production** (prevents refresh tokens from expiring after 7 days)
4. Create OAuth credentials (APIs & Services → Credentials → Create → OAuth Client ID → **Desktop application**)
5. Download the JSON file — save it as `client_secret.json` in the project root

### 2. Authenticate (run once from terminal)

```bash
cd google-workspace-mcp
uv run auth_setup.py --client-secrets client_secret.json
```

A browser window opens. Sign in with your Google account and approve the permissions. The token is saved to `~/.gw-mcp/token.json`. You only need to do this once — the token silently refreshes while the server is running.

### 3. Connect to Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "google_workspace": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/google-workspace-mcp", "server.py"]
    }
  }
}
```

Replace `/path/to/google-workspace-mcp` with the absolute path to this repo, e.g. `/Users/you/Projects/google-workspace-mcp`.

Restart Claude Desktop. The server should appear as connected in Settings → Developer.

### 4. Connect to Claude Code

```bash
claude mcp add google-workspace-personal -- uv run --directory /path/to/google-workspace-mcp server.py
```

Verify it's running:

```bash
claude mcp list
```

You should see `google-workspace-personal` with status `✔ Connected`.

### 5. Verify tools are available

In Claude, ask: *"List my Gmail labels"* or *"What's on my calendar today?"* — if tools are available, it will respond with real data.

---

## Re-authenticating

The token stored at `~/.gw-mcp/token.json` silently refreshes itself. You should never need to re-auth under normal use.

If the server reports a token error (e.g. you revoked access in your Google account, or the token file was deleted), re-run auth setup from a terminal and restart the server:

```bash
cd /path/to/google-workspace-mcp
uv run auth_setup.py
```

Then kill and restart the MCP server process (Claude Code restarts it automatically):

```bash
pkill -f "google-workspace-mcp/server.py"
```

---

## File locations

| File | Purpose |
|---|---|
| `client_secret.json` | OAuth client credentials from Google Console (gitignored) |
| `~/.gw-mcp/credentials.json` | Copy of client secret used by the server |
| `~/.gw-mcp/token.json` | OAuth access + refresh token (written by `auth_setup.py`) |

Set `GW_TOKEN_DIR` (e.g. `~/.gw-mcp-priyanka`) on both `auth_setup.py` and the server to use a different Google account. Run one server instance per account.

Set `GW_ENABLED_MODULES` (comma-separated, e.g. `gmail` or `gmail,calendar`) on the server to expose only specific modules. Valid values: `gmail`, `calendar`, `meet`, `drive`, `docs`, `sheets`, `tasks`, `contacts`, `slides`, `forms`, `maps`. Unset enables all modules.

---

## Tools (119 total)

### Gmail (22)
- `gmail_search` — search with Gmail query syntax
- `gmail_read_message` — read full message content
- `gmail_read_thread` — read all messages in a thread
- `gmail_send` — **send emails** (plain text or HTML, CC/BCC, threading)
- `gmail_draft` — create drafts
- `gmail_send_draft` — send an existing draft
- `gmail_list_labels` — list all labels
- `gmail_create_label` — create new labels
- `gmail_delete_label` — delete labels
- `gmail_modify_labels` — archive, mark read/unread, star, etc (single message)
- `gmail_batch_modify_labels` — apply label changes to multiple messages at once
- `gmail_batch_delete` — permanently delete multiple messages at once
- `gmail_batch_archive` — archive multiple messages at once
- `gmail_batch_mark_read` — mark multiple messages as read at once
- `gmail_get_attachment` — download attachments
- `gmail_trash` — move to trash
- `gmail_untrash` — restore from trash
- `gmail_list_filters` — list email filters
- `gmail_create_filter` — create filter rules
- `gmail_delete_filter` — delete filters
- `gmail_get_vacation` — get vacation responder settings
- `gmail_set_vacation` — set vacation responder

### Calendar (8)
- `calendar_list_calendars` — list all calendars (includes timeZone, backgroundColor, accessRole, defaultReminders)
- `calendar_get_events` — get events with time range and search
- `calendar_create_event` — create events with attendees, Google Meet links, and recurrence rules (RRULE)
- `calendar_update_event` — update existing events; supports adding Google Meet, clearing fields, updating attendees
- `calendar_delete_event` — delete events
- `calendar_freebusy` — query free/busy availability
- `calendar_list_recurring_instances` — list instances of recurring events
- `calendar_quick_add` — create event from text string

### Meet (7)
- `meet_create_space` — create a meeting space
- `meet_get_space` — get meeting space by name
- `meet_list_participants` — list participants
- `meet_get_artifacts` — get recordings, transcripts, and transcript entries
- `meet_end_conference` — end an active conference
- `meet_list_conference_records` — list past meetings
- `meet_list_participant_sessions` — list participant sessions

### Drive (15)
- `drive_search` — search files
- `drive_read_file` — read file content (Docs, Sheets, text files)
- `drive_create_file` — create files (plain text or Google Docs)
- `drive_list_folder` — list folder contents
- `drive_share_file` — share files with users
- `drive_create_folder` — create folders
- `drive_copy_file` — copy files
- `drive_export` — export to format (PDF, CSV, etc)
- `drive_add_comment` — add comments to files
- `drive_list_comments` — list file comments
- `drive_list_revisions` — list file version history
- `drive_list_permissions` — list file permissions
- `drive_delete_permission` — revoke file access
- `drive_trash` — move to trash
- `drive_untrash` — restore from trash

### Docs (9)
- `docs_create` — create new docs
- `docs_read` — read doc content
- `docs_insert_text` — insert text at position
- `docs_find_replace` — find and replace
- `docs_append_text` — append to end
- `docs_insert_table` — insert tables
- `docs_insert_image` — insert images
- `docs_format_text` — format text (bold, italic, color, font)
- `docs_insert_bullets` — insert bullet lists
- `docs_insert_page_break` — insert page breaks

### Sheets (12)
- `sheets_read` — read cell ranges
- `sheets_write` — write values
- `sheets_append` — append rows
- `sheets_create` — create spreadsheets
- `sheets_clear` — clear ranges
- `sheets_get_info` — get spreadsheet metadata
- `sheets_batch_update` — batch update cells
- `sheets_add_sheet` — add new sheet/tab
- `sheets_delete_sheet` — delete sheet/tab
- `sheets_merge_cells` — merge cells
- `sheets_add_chart` — add charts
- `sheets_add_conditional_format` — add conditional formatting
- `sheets_add_named_range` — add named ranges

### Tasks (8)
- `tasks_list_tasklists` — list task lists
- `tasks_list` — list tasks
- `tasks_create` — create tasks (with subtask support)
- `tasks_update` — update tasks
- `tasks_delete` — delete tasks
- `tasks_create_tasklist` — create task lists
- `tasks_move` — move/reorder tasks
- `tasks_clear_completed` — clear completed tasks

### Contacts (11)
- `contacts_search` — search by name/email/phone
- `contacts_list` — list all contacts
- `contacts_create` — create contacts
- `contacts_update` — update contacts
- `contacts_delete` — delete contacts
- `contacts_list_groups` — list contact groups
- `contacts_create_group` — create contact group
- `contacts_modify_group_members` — add/remove group members
- `contacts_batch_create` — batch create contacts
- `contacts_batch_delete` — batch delete contacts
- `contacts_get_photo` — get contact photo

### Slides (10)
- `slides_create` — create presentations
- `slides_read` — read slide content
- `slides_add_slide` — add slides with layouts
- `slides_add_text` — add text to slides
- `slides_insert_shape` — insert shapes
- `slides_insert_image` — insert images
- `slides_insert_table` — insert tables
- `slides_insert_video` — insert videos
- `slides_format_text` — format text
- `slides_get_thumbnail` — get slide thumbnail

### Forms (8)
- `forms_create` — create forms
- `forms_read` — read form structure
- `forms_list_responses` — list form responses
- `forms_add_question` — add questions
- `forms_update_question` — update questions
- `forms_delete_question` — delete questions
- `forms_move_question` — reorder questions
- `forms_update_settings` — update form settings

### Maps (7) — needs `GOOGLE_MAPS_API_KEY`
- `places_search` — find places: address, coordinates, Maps link (OpenStreetMap first, Google fallback)
- `places_opening_hours` — weekly opening hours from Google
- `maps_route_matrix` — travel times between all places (walk / public transport via Google, drive via OSRM)
- `maps_transit_directions` — public transport lines, stops and scheduled local times
- `maps_optimize_route` — best visiting order for a day, picks walk / public transport / taxi per leg
- `maps_usage` — month-to-date Google usage against the free allowance
- `maps_export_kml` — KML file for Google My Maps

#### Setup

The Maps tools use an API key instead of OAuth:
1. Google Cloud Console → **APIs & Services → Library** → enable **Routes API** and **Places API (New)** (billing must be on; personal use fits the free monthly allowance).
2. **Credentials → Create credentials → API key**, then restrict it to those two APIs.
3. `cp .env.example .env` and put the key after `GOOGLE_MAPS_API_KEY=` (`.env` is gitignored), or set it in the MCP's `env`.

#### Staying inside the free allowance

| Data | Source | Google SKU (free/month) |
|---|---|---|
| Coordinates | OpenStreetMap Nominatim; Google only if OSM finds nothing or `source="google"` | Text Search Pro (5,000) |
| Opening hours | Google: free IDs-only search, then Place Details | Place Details Enterprise (1,000) |
| Walking | Google real routes, only legs a route can use | Route Matrix Essentials (10,000 elements) |
| Public transport (times) | Google, only legs over 20 min on foot | Route Matrix Essentials |
| Public transport (lines/stops) | Google, only legs you ask about | Compute Routes Essentials (10,000) |
| Driving / taxi | OSRM (free), free-flow time × 1.3 | — |

No request uses traffic-aware routing or other Pro/Enterprise route features.

- **Spending guard:** every Google call is counted per SKU per month in `~/.gw-mcp/maps_usage.json`. A call that would go past **50%** of a SKU's free allowance is refused before anything is sent. Change the share with `MAPS_GUARD_FRACTION` (e.g. `0.8`). Check use with `maps_usage`.
- **Cache:** results are kept in `~/.gw-mcp/maps_cache/` for 30 days (Google's caching limit), so re-runs cost nothing.
- **Dry run:** `maps_optimize_route(..., dry_run=True)` shows how many Google calls a run would use without sending any.
- **OSRM** uses the free public server (`router.project-osrm.org`, fair use). Point `OSRM_URL` at your own instance if needed. If it's down, the tools return an error; they never fall back to Google for driving.
- Tests: `uv run python -m unittest test_maps` (offline, no API calls).

#### Account safety net (do once in Cloud Console)

The local guard can't see usage from other machines or bugs outside this code. Add Google-side limits too:

1. **Budget alert:** **Billing → Budgets & alerts → Create budget** → scope: this project, all services → amount **€1** → alert thresholds **50%, 90%, 100%** → email to you. This only emails; it doesn't stop spending.
2. **Request limits:** **APIs & Services → Routes API → Quotas & System Limits**. For each quota that has a per-day variant (per-minute otherwise), click **Edit** and set a low value, e.g. Compute Routes **300/day**, Compute Route Matrix elements **600/day**. Do the same under **Places API (New)**: Search Text **100/day**, Get Place **50/day**. If only per-minute quotas are shown, set them to about **60/min**, which still stops a runaway loop quickly.
3. **Key restriction check:** **Credentials → your Maps key → API restrictions** lists only Routes API and Places API (New).

---

## Build It Yourself Prompt

Want to rebuild this from scratch using Claude? Paste this into Claude Code Desktop:

> Build me a Python MCP server using FastMCP at ~/Desktop/google-workspace-mcp/. It should give me full access to Google Workspace with these tools:
>
> Gmail (22): search, read message, read thread, send (with CC/BCC, HTML, threading for replies), create draft, send draft, list labels, create label, delete label, modify labels (archive, star, mark read/unread), batch modify labels, batch delete, batch archive, batch mark read, get attachment, trash, untrash, list filters, create filter, delete filter, get vacation responder, set vacation responder
>
> Calendar (8): list calendars (with timeZone/backgroundColor/accessRole/defaultReminders), get events (with time range + search), create event (with attendees, timezone, Google Meet link, recurrence rules via RRULE, send_updates control), update event (add Google Meet, clear fields, send_updates control), delete event (send_updates control), query free/busy, list recurring event instances, quick add from text string
>
> Meet (7): create meeting space, get meeting space, list participants, get artifacts (recordings + transcripts), end active conference, list conference records, list participant sessions
>
> Drive (15): search files, read file content (export Google Docs/Sheets/Slides to text), create file (plain text or Google Doc), list folder, share file, create folder, copy file, export to format, add comment, list comments, list revisions, list permissions, delete permission, trash, untrash
>
> Docs (9): create, read, insert text at position, find and replace, append text, insert table, insert image, format text (bold/italic/color/font), insert bullet list, insert page break
>
> Sheets (12): read ranges, write values, append rows, create spreadsheet, clear ranges, get spreadsheet metadata, batch update cells, add sheet/tab, delete sheet/tab, merge cells, add chart, add conditional formatting, add named range
>
> Tasks (8): list task lists, list tasks, create task (with subtask support), update task, delete task, create task list, move/reorder task, clear completed tasks
>
> Contacts (11): search by name/email/phone, list all, create, update, delete, list contact groups, create group, modify group members, batch create, batch delete, get contact photo
>
> Slides (10): create presentation, read slide content, add slide with layout, add text to slide, insert shape, insert image, insert table, insert video, format text, get slide thumbnail
>
> Forms (8): create form, read form structure, list responses, add question, update question, delete question, move/reorder question, update form settings
>
> Requirements:
> - Separate file per service (tools_gmail.py, tools_calendar.py, tools_meet.py, tools_drive.py, tools_docs.py, tools_sheets.py, tools_tasks.py, tools_contacts.py, tools_slides.py, tools_forms.py) plus auth.py and server.py
> - auth.py handles Google OAuth2: reads GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET from env vars, opens browser on first use, saves token to ~/.gw-mcp/token.json, auto-refreshes
> - Use google-api-python-client and google-auth-oauthlib
> - pyproject.toml with uv, entry point gw-mcp = "server:main"
> - .gitignore for .venv, __pycache__, .env, token.json, credentials.json
> - README with setup instructions for Google Cloud Console, running with uv, and adding to Claude Desktop + Claude Code configs
