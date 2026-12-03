"""
Google Workspace MCP Server
Full access to Gmail, Drive, Calendar, Docs, Sheets, Slides, Forms, Tasks, Contacts.
Built with FastMCP. Uses your own Google Cloud OAuth credentials.
"""

import os

from mcp.server.fastmcp import FastMCP

ALL_MODULES = frozenset(
    {
        "gmail",
        "calendar",
        "meet",
        "drive",
        "docs",
        "sheets",
        "tasks",
        "contacts",
        "slides",
        "forms",
        "maps",
    }
)

_PREFIX_TO_MODULE = {
    "gmail": "gmail",
    "calendar": "calendar",
    "meet": "meet",
    "drive": "drive",
    "docs": "docs",
    "sheets": "sheets",
    "tasks": "tasks",
    "contacts": "contacts",
    "slides": "slides",
    "forms": "forms",
    "places": "maps",
    "maps": "maps",
}


def _parse_enabled_modules() -> frozenset[str]:
    raw = os.environ.get("GW_ENABLED_MODULES", "").strip()
    if not raw:
        return ALL_MODULES
    requested = frozenset(m.strip().lower() for m in raw.split(",") if m.strip())
    unknown = requested - ALL_MODULES
    if unknown:
        raise ValueError(
            f"Unknown GW_ENABLED_MODULES: {', '.join(sorted(unknown))}. "
            f"Valid modules: {', '.join(sorted(ALL_MODULES))}"
        )
    return requested


ENABLED_MODULES = _parse_enabled_modules()

# Import enabled tool modules
if "gmail" in ENABLED_MODULES:
    import tools_gmail
if "calendar" in ENABLED_MODULES:
    import tools_calendar
if "drive" in ENABLED_MODULES:
    import tools_drive
if "docs" in ENABLED_MODULES:
    import tools_docs
if "sheets" in ENABLED_MODULES:
    import tools_sheets
if "tasks" in ENABLED_MODULES:
    import tools_tasks
if "contacts" in ENABLED_MODULES:
    import tools_contacts
if "slides" in ENABLED_MODULES:
    import tools_slides
if "forms" in ENABLED_MODULES:
    import tools_forms
if "meet" in ENABLED_MODULES:
    import tools_meet
if "maps" in ENABLED_MODULES:
    import tools_places

mcp = FastMCP("google_workspace_mcp")


def _tool():
    """Register an MCP tool only when its module is in ENABLED_MODULES."""

    def decorator(fn):
        prefix = fn.__name__.split("_", 1)[0]
        if _PREFIX_TO_MODULE[prefix] in ENABLED_MODULES:
            return mcp.tool()(fn)
        return fn

    return decorator


# ── Gmail ────────────────────────────────────────────────────────────────────


@_tool()
def gmail_search(query: str = "", max_results: int = 20) -> str:
    """Search Gmail messages. Uses Gmail query syntax: 'is:unread', 'from:user@example.com', 'subject:meeting has:attachment', 'after:2026/01/01', etc. Empty query returns recent messages."""
    return tools_gmail.gmail_search(query, max_results)


@_tool()
def gmail_read_message(message_id: str) -> str:
    """Read the full content of a Gmail message by its ID."""
    return tools_gmail.gmail_read_message(message_id)


@_tool()
def gmail_read_thread(thread_id: str) -> str:
    """Read all messages in a Gmail thread by its thread ID."""
    return tools_gmail.gmail_read_thread(thread_id)


@_tool()
def gmail_send(
    to: str,
    subject: str,
    body: str,
    cc: str = "",
    bcc: str = "",
    html: bool = False,
    thread_id: str = "",
    in_reply_to: str = "",
) -> str:
    """Send an email. Supports plain text and HTML, CC/BCC, and threading for replies."""
    return tools_gmail.gmail_send(
        to, subject, body, cc, bcc, html, thread_id, in_reply_to
    )


@_tool()
def gmail_draft(
    to: str = "",
    subject: str = "",
    body: str = "",
    cc: str = "",
    bcc: str = "",
    html: bool = False,
    thread_id: str = "",
) -> str:
    """Create a Gmail draft. All fields are optional for work-in-progress drafts."""
    return tools_gmail.gmail_draft(to, subject, body, cc, bcc, html, thread_id)


@_tool()
def gmail_list_labels() -> str:
    """List all Gmail labels (system and user-created)."""
    return tools_gmail.gmail_list_labels()


@_tool()
def gmail_modify_labels(
    message_id: str, add_labels: list[str] = None, remove_labels: list[str] = None
) -> str:
    """Modify labels on a message. Use to archive (remove INBOX), mark read (remove UNREAD), star (add STARRED), etc."""
    return tools_gmail.gmail_modify_labels(message_id, add_labels, remove_labels)


@_tool()
def gmail_send_draft(draft_id: str) -> str:
    """Send an existing Gmail draft."""
    return tools_gmail.gmail_send_draft(draft_id)


@_tool()
def gmail_get_attachment(message_id: str, attachment_id: str) -> str:
    """Download a Gmail attachment and return its base64 data."""
    return tools_gmail.gmail_get_attachment(message_id, attachment_id)


@_tool()
def gmail_trash(message_id: str) -> str:
    """Move a Gmail message to the trash."""
    return tools_gmail.gmail_trash(message_id)


@_tool()
def gmail_untrash(message_id: str) -> str:
    """Remove a Gmail message from the trash."""
    return tools_gmail.gmail_untrash(message_id)


@_tool()
def gmail_create_label(name: str) -> str:
    """Create a new Gmail label."""
    return tools_gmail.gmail_create_label(name)


@_tool()
def gmail_delete_label(label_id: str) -> str:
    """Delete a Gmail label."""
    return tools_gmail.gmail_delete_label(label_id)


@_tool()
def gmail_list_filters() -> str:
    """List all Gmail filters."""
    return tools_gmail.gmail_list_filters()


@_tool()
def gmail_create_filter(criteria: dict, action: dict) -> str:
    """Create a Gmail filter. criteria: {from, to, subject, query, hasAttachment}. action: {addLabelIds, removeLabelIds, forward}."""
    return tools_gmail.gmail_create_filter(criteria, action)


@_tool()
def gmail_delete_filter(filter_id: str) -> str:
    """Delete a Gmail filter."""
    return tools_gmail.gmail_delete_filter(filter_id)


@_tool()
def gmail_get_vacation() -> str:
    """Get current Gmail vacation/auto-reply settings."""
    return tools_gmail.gmail_get_vacation()


@_tool()
def gmail_set_vacation(
    enable: bool,
    subject: str = "",
    body: str = "",
    html: bool = False,
    start_time: int = 0,
    end_time: int = 0,
    contacts_only: bool = False,
    domain_only: bool = False,
) -> str:
    """Set Gmail vacation/auto-reply responder."""
    return tools_gmail.gmail_set_vacation(
        enable, subject, body, html, start_time, end_time, contacts_only, domain_only
    )


@_tool()
def gmail_batch_modify_labels(
    message_ids: list[str],
    add_labels: list[str] = None,
    remove_labels: list[str] = None,
) -> str:
    """Apply label changes to a list of message IDs in one API call."""
    return tools_gmail.gmail_batch_modify_labels(message_ids, add_labels, remove_labels)


@_tool()
def gmail_batch_delete(message_ids: list[str]) -> str:
    """Permanently delete a list of message IDs in one API call."""
    return tools_gmail.gmail_batch_delete(message_ids)


@_tool()
def gmail_batch_archive(message_ids: list[str]) -> str:
    """Remove INBOX label from a list of messages (archive) in one API call."""
    return tools_gmail.gmail_batch_archive(message_ids)


@_tool()
def gmail_batch_mark_read(message_ids: list[str]) -> str:
    """Mark a list of messages as read (remove UNREAD label) in one API call."""
    return tools_gmail.gmail_batch_mark_read(message_ids)


# ── Calendar ─────────────────────────────────────────────────────────────────


@_tool()
def calendar_list_calendars() -> str:
    """List all calendars the user has access to."""
    return tools_calendar.calendar_list_calendars()


@_tool()
def calendar_get_events(
    calendar_id: str = "primary",
    time_min: str = "",
    time_max: str = "",
    max_results: int = 25,
    query: str = "",
) -> str:
    """Get calendar events. Filter by time range (RFC3339 format) and/or text search."""
    return tools_calendar.calendar_get_events(
        calendar_id, time_min, time_max, max_results, query
    )


@_tool()
def calendar_create_event(
    summary: str,
    start: str,
    end: str,
    calendar_id: str = "primary",
    description: str = "",
    location: str = "",
    attendees: list[str] = None,
    timezone: str = "America/Toronto",
    add_google_meet: bool = False,
    recurrence: list[str] = None,
    send_updates: str = "none",
) -> str:
    """Create a calendar event. Use RFC3339 datetimes for timed events or YYYY-MM-DD for all-day. Set add_google_meet=True to auto-generate a Google Meet link."""
    return tools_calendar.calendar_create_event(
        summary,
        start,
        end,
        calendar_id,
        description,
        location,
        attendees,
        timezone,
        add_google_meet,
        recurrence,
        send_updates,
    )


@_tool()
def calendar_update_event(
    event_id: str,
    calendar_id: str = "primary",
    summary: str = "",
    start: str = "",
    end: str = "",
    description: str = "",
    location: str = "",
    timezone: str = "America/Toronto",
    add_google_meet: bool = False,
    clear_fields: list[str] = None,
    send_updates: str = "none",
) -> str:
    """Update an existing calendar event. Only provided fields are changed."""
    return tools_calendar.calendar_update_event(
        event_id,
        calendar_id,
        summary,
        start,
        end,
        description,
        location,
        timezone,
        add_google_meet,
        clear_fields,
        send_updates,
    )


@_tool()
def calendar_delete_event(
    event_id: str, calendar_id: str = "primary", send_updates: str = "none"
) -> str:
    """Delete a calendar event."""
    return tools_calendar.calendar_delete_event(event_id, calendar_id, send_updates)


@_tool()
def calendar_freebusy(
    time_min: str,
    time_max: str,
    calendars: list[str] = None,
    timezone: str = "America/Toronto",
) -> str:
    """Query free/busy info for calendars. Returns busy time blocks."""
    return tools_calendar.calendar_freebusy(time_min, time_max, calendars, timezone)


@_tool()
def calendar_list_recurring_instances(
    event_id: str,
    calendar_id: str = "primary",
    time_min: str = "",
    time_max: str = "",
    max_results: int = 25,
) -> str:
    """List instances of a recurring event."""
    return tools_calendar.calendar_list_recurring_instances(
        event_id, calendar_id, time_min, time_max, max_results
    )


@_tool()
def calendar_quick_add(text: str, calendar_id: str = "primary") -> str:
    """Create an event from natural language (e.g. 'Lunch with John tomorrow at noon')."""
    return tools_calendar.calendar_quick_add(text, calendar_id)


# ── Meet ─────────────────────────────────────────────────────────────────────


@_tool()
def meet_create_space() -> str:
    """Create a new Google Meet meeting space. Returns meeting URI and code."""
    return tools_meet.meet_create_space()


@_tool()
def meet_get_space(space_name: str) -> str:
    """Get details about a Google Meet meeting space by its resource name (e.g. 'spaces/abc-defg-hij')."""
    return tools_meet.meet_get_space(space_name)


@_tool()
def meet_list_participants(conference_record_name: str) -> str:
    """List participants and their sessions for a conference record (e.g. 'conferenceRecords/abc-defg-hij')."""
    return tools_meet.meet_list_participants(conference_record_name)


@_tool()
def meet_get_artifacts(conference_record_name: str) -> str:
    """Get recordings, transcripts, and transcript entries for a conference record."""
    return tools_meet.meet_get_artifacts(conference_record_name)


@_tool()
def meet_end_conference(space_name: str) -> str:
    """End an active conference in a meeting space."""
    return tools_meet.meet_end_conference(space_name)


@_tool()
def meet_list_conference_records(max_results: int = 25) -> str:
    """List past conference records (meeting history)."""
    return tools_meet.meet_list_conference_records(max_results)


@_tool()
def meet_list_participant_sessions(
    conference_record_name: str, participant_name: str
) -> str:
    """List sessions for a specific participant in a conference."""
    return tools_meet.meet_list_participant_sessions(
        conference_record_name, participant_name
    )


# ── Drive ────────────────────────────────────────────────────────────────────


@_tool()
def drive_search(query: str = "", max_results: int = 20) -> str:
    """Search Google Drive files. Uses Drive query syntax: 'name contains \"report\"', 'mimeType=\"application/pdf\"', etc."""
    return tools_drive.drive_search(query, max_results)


@_tool()
def drive_read_file(file_id: str) -> str:
    """Read the text content of a Drive file (Google Docs/Sheets/Slides exported, or raw text files)."""
    return tools_drive.drive_read_file(file_id)


@_tool()
def drive_create_file(
    name: str,
    content: str = "",
    mime_type: str = "text/plain",
    folder_id: str = "",
    as_google_doc: bool = False,
) -> str:
    """Create a new file in Drive. Set as_google_doc=True to create a Google Doc."""
    return tools_drive.drive_create_file(
        name, content, mime_type, folder_id, as_google_doc
    )


@_tool()
def drive_list_folder(folder_id: str = "root", max_results: int = 50) -> str:
    """List contents of a Drive folder."""
    return tools_drive.drive_list_folder(folder_id, max_results)


@_tool()
def drive_share_file(
    file_id: str, email: str, role: str = "reader", send_notification: bool = True
) -> str:
    """Share a Drive file. Roles: 'reader', 'writer', 'commenter'."""
    return tools_drive.drive_share_file(file_id, email, role, send_notification)


@_tool()
def drive_create_folder(name: str, parent_id: str = "") -> str:
    """Create a folder in Google Drive."""
    return tools_drive.drive_create_folder(name, parent_id)


@_tool()
def drive_copy_file(file_id: str, name: str = "", folder_id: str = "") -> str:
    """Copy a file in Google Drive."""
    return tools_drive.drive_copy_file(file_id, name, folder_id)


@_tool()
def drive_export(file_id: str, mime_type: str) -> str:
    """Export a Google Workspace file to a format (PDF, DOCX, CSV, XLSX, PPTX, PNG, etc)."""
    return tools_drive.drive_export(file_id, mime_type)


@_tool()
def drive_add_comment(file_id: str, content: str) -> str:
    """Add a comment to a Drive file."""
    return tools_drive.drive_add_comment(file_id, content)


@_tool()
def drive_list_comments(file_id: str, max_results: int = 20) -> str:
    """List comments on a Drive file."""
    return tools_drive.drive_list_comments(file_id, max_results)


@_tool()
def drive_list_revisions(file_id: str) -> str:
    """List file revisions (version history)."""
    return tools_drive.drive_list_revisions(file_id)


@_tool()
def drive_list_permissions(file_id: str) -> str:
    """List sharing permissions on a file."""
    return tools_drive.drive_list_permissions(file_id)


@_tool()
def drive_delete_permission(file_id: str, permission_id: str) -> str:
    """Remove a sharing permission from a file."""
    return tools_drive.drive_delete_permission(file_id, permission_id)


@_tool()
def drive_trash(file_id: str) -> str:
    """Move a file to the trash."""
    return tools_drive.drive_trash(file_id)


@_tool()
def drive_untrash(file_id: str) -> str:
    """Restore a file from the trash."""
    return tools_drive.drive_untrash(file_id)


# ── Docs ─────────────────────────────────────────────────────────────────────


@_tool()
def docs_create(title: str, body_text: str = "") -> str:
    """Create a new Google Doc with optional initial text content."""
    return tools_docs.docs_create(title, body_text)


@_tool()
def docs_read(document_id: str) -> str:
    """Read the full text content of a Google Doc."""
    return tools_docs.docs_read(document_id)


@_tool()
def docs_insert_text(document_id: str, text: str, index: int = 1) -> str:
    """Insert text at a specific position in a Google Doc. Index 1 = beginning."""
    return tools_docs.docs_insert_text(document_id, text, index)


@_tool()
def docs_find_replace(
    document_id: str, find_text: str, replace_text: str, match_case: bool = False
) -> str:
    """Find and replace text in a Google Doc."""
    return tools_docs.docs_find_replace(
        document_id, find_text, replace_text, match_case
    )


@_tool()
def docs_append_text(document_id: str, text: str) -> str:
    """Append text to the end of a Google Doc."""
    return tools_docs.docs_append_text(document_id, text)


@_tool()
def docs_insert_table(document_id: str, rows: int, columns: int, index: int = 1) -> str:
    """Insert a table into a Google Doc."""
    return tools_docs.docs_insert_table(document_id, rows, columns, index)


@_tool()
def docs_insert_image(
    document_id: str,
    image_uri: str,
    index: int = 1,
    width_pt: float = 300,
    height_pt: float = 200,
) -> str:
    """Insert an image into a Google Doc from a URL."""
    return tools_docs.docs_insert_image(
        document_id, image_uri, index, width_pt, height_pt
    )


@_tool()
def docs_format_text(
    document_id: str,
    start_index: int,
    end_index: int,
    bold: bool = None,
    italic: bool = None,
    underline: bool = None,
    strikethrough: bool = None,
    font_size: float = None,
    foreground_color: str = "",
) -> str:
    """Apply formatting (bold, italic, underline, font size, color) to a text range in a Google Doc."""
    return tools_docs.docs_format_text(
        document_id,
        start_index,
        end_index,
        bold,
        italic,
        underline,
        strikethrough,
        font_size,
        foreground_color,
    )


@_tool()
def docs_insert_bullets(
    document_id: str,
    start_index: int,
    end_index: int,
    bullet_type: str = "BULLET_DISC_CIRCLE_SQUARE",
) -> str:
    """Apply bullet or numbered list formatting to paragraphs in a Google Doc."""
    return tools_docs.docs_insert_bullets(
        document_id, start_index, end_index, bullet_type
    )


@_tool()
def docs_insert_page_break(document_id: str, index: int) -> str:
    """Insert a page break in a Google Doc."""
    return tools_docs.docs_insert_page_break(document_id, index)


# ── Sheets ───────────────────────────────────────────────────────────────────


@_tool()
def sheets_read(spreadsheet_id: str, range: str = "Sheet1") -> str:
    """Read values from a Google Sheet. Use A1 notation for ranges (e.g. 'Sheet1!A1:D10')."""
    return tools_sheets.sheets_read(spreadsheet_id, range)


@_tool()
def sheets_write(spreadsheet_id: str, range: str, values: list[list]) -> str:
    """Write values to a Google Sheet. Values is a 2D array like [['Name','Age'],['Alice',30]]."""
    return tools_sheets.sheets_write(spreadsheet_id, range, values)


@_tool()
def sheets_append(spreadsheet_id: str, range: str, values: list[list]) -> str:
    """Append rows to a Google Sheet after existing data."""
    return tools_sheets.sheets_append(spreadsheet_id, range, values)


@_tool()
def sheets_create(title: str, sheet_names: list[str] = None) -> str:
    """Create a new Google Spreadsheet with optional custom sheet/tab names."""
    return tools_sheets.sheets_create(title, sheet_names)


@_tool()
def sheets_clear(spreadsheet_id: str, range: str) -> str:
    """Clear values from a range in a Google Sheet."""
    return tools_sheets.sheets_clear(spreadsheet_id, range)


@_tool()
def sheets_get_info(spreadsheet_id: str) -> str:
    """Get spreadsheet metadata — title, sheets/tabs, row and column counts."""
    return tools_sheets.sheets_get_info(spreadsheet_id)


@_tool()
def sheets_batch_update(spreadsheet_id: str, data: list[dict]) -> str:
    """Write to multiple ranges in one request. data: [{"range": "A1", "values": [[...]]}]."""
    return tools_sheets.sheets_batch_update(spreadsheet_id, data)


@_tool()
def sheets_add_sheet(spreadsheet_id: str, title: str) -> str:
    """Add a new sheet/tab to a spreadsheet."""
    return tools_sheets.sheets_add_sheet(spreadsheet_id, title)


@_tool()
def sheets_delete_sheet(spreadsheet_id: str, sheet_id: int) -> str:
    """Delete a sheet/tab (by numeric sheet ID, not name)."""
    return tools_sheets.sheets_delete_sheet(spreadsheet_id, sheet_id)


@_tool()
def sheets_merge_cells(
    spreadsheet_id: str,
    sheet_id: int,
    start_row: int,
    end_row: int,
    start_col: int,
    end_col: int,
    merge_type: str = "MERGE_ALL",
) -> str:
    """Merge cells in a sheet. Indices are 0-based, end is exclusive."""
    return tools_sheets.sheets_merge_cells(
        spreadsheet_id, sheet_id, start_row, end_row, start_col, end_col, merge_type
    )


@_tool()
def sheets_add_chart(
    spreadsheet_id: str,
    sheet_id: int,
    chart_type: str,
    data_range: str,
    title: str = "",
) -> str:
    """Add a chart. Types: BAR, LINE, AREA, COLUMN, SCATTER, COMBO, STEPPED_AREA."""
    return tools_sheets.sheets_add_chart(
        spreadsheet_id, sheet_id, chart_type, data_range, title
    )


@_tool()
def sheets_add_conditional_format(
    spreadsheet_id: str,
    sheet_id: int,
    start_row: int,
    end_row: int,
    start_col: int,
    end_col: int,
    rule_type: str,
    values: list[str],
    bg_color: str = "#FF0000",
) -> str:
    """Add conditional formatting. rule_type: NUMBER_GREATER, TEXT_CONTAINS, CUSTOM_FORMULA, BLANK, etc."""
    return tools_sheets.sheets_add_conditional_format(
        spreadsheet_id,
        sheet_id,
        start_row,
        end_row,
        start_col,
        end_col,
        rule_type,
        values,
        bg_color,
    )


@_tool()
def sheets_add_named_range(
    spreadsheet_id: str,
    name: str,
    sheet_id: int,
    start_row: int,
    end_row: int,
    start_col: int,
    end_col: int,
) -> str:
    """Create a named range in a spreadsheet."""
    return tools_sheets.sheets_add_named_range(
        spreadsheet_id, name, sheet_id, start_row, end_row, start_col, end_col
    )


# ── Tasks ────────────────────────────────────────────────────────────────────


@_tool()
def tasks_list_tasklists() -> str:
    """List all Google Tasks task lists."""
    return tools_tasks.tasks_list_tasklists()


@_tool()
def tasks_list(
    tasklist_id: str = "@default", show_completed: bool = False, max_results: int = 50
) -> str:
    """List tasks in a task list. Use '@default' for the primary list."""
    return tools_tasks.tasks_list(tasklist_id, show_completed, max_results)


@_tool()
def tasks_create(
    title: str,
    tasklist_id: str = "@default",
    notes: str = "",
    due: str = "",
    parent: str = "",
) -> str:
    """Create a new task. Set parent for subtasks. Due date in RFC3339 format."""
    return tools_tasks.tasks_create(title, tasklist_id, notes, due, parent)


@_tool()
def tasks_update(
    task_id: str,
    tasklist_id: str = "@default",
    title: str = "",
    notes: str = "",
    status: str = "",
    due: str = "",
) -> str:
    """Update a task. Status can be 'needsAction' or 'completed'."""
    return tools_tasks.tasks_update(task_id, tasklist_id, title, notes, status, due)


@_tool()
def tasks_delete(task_id: str, tasklist_id: str = "@default") -> str:
    """Delete a task."""
    return tools_tasks.tasks_delete(task_id, tasklist_id)


@_tool()
def tasks_create_tasklist(title: str) -> str:
    """Create a new task list."""
    return tools_tasks.tasks_create_tasklist(title)


@_tool()
def tasks_move(
    task_id: str, tasklist_id: str = "@default", parent: str = "", previous: str = ""
) -> str:
    """Move/reorder a task. Set parent to make it a subtask, previous to position after another task."""
    return tools_tasks.tasks_move(task_id, tasklist_id, parent, previous)


@_tool()
def tasks_clear_completed(tasklist_id: str = "@default") -> str:
    """Clear all completed tasks from a task list."""
    return tools_tasks.tasks_clear_completed(tasklist_id)


# ── Contacts ─────────────────────────────────────────────────────────────────


@_tool()
def contacts_search(query: str, max_results: int = 20) -> str:
    """Search contacts by name, email, or phone number."""
    return tools_contacts.contacts_search(query, max_results)


@_tool()
def contacts_list(max_results: int = 50) -> str:
    """List all contacts sorted by last name."""
    return tools_contacts.contacts_list(max_results)


@_tool()
def contacts_create(
    given_name: str,
    family_name: str = "",
    email: str = "",
    phone: str = "",
    organization: str = "",
    title: str = "",
) -> str:
    """Create a new contact with name, email, phone, organization, and title."""
    return tools_contacts.contacts_create(
        given_name, family_name, email, phone, organization, title
    )


@_tool()
def contacts_update(
    resource_name: str,
    given_name: str = "",
    family_name: str = "",
    email: str = "",
    phone: str = "",
    organization: str = "",
    title: str = "",
) -> str:
    """Update a contact. Resource name from contacts_search/contacts_list (e.g. 'people/c123')."""
    return tools_contacts.contacts_update(
        resource_name, given_name, family_name, email, phone, organization, title
    )


@_tool()
def contacts_delete(resource_name: str) -> str:
    """Delete a contact by resource name."""
    return tools_contacts.contacts_delete(resource_name)


@_tool()
def contacts_list_groups(max_results: int = 50) -> str:
    """List all contact groups (labels)."""
    return tools_contacts.contacts_list_groups(max_results)


@_tool()
def contacts_create_group(name: str) -> str:
    """Create a new contact group."""
    return tools_contacts.contacts_create_group(name)


@_tool()
def contacts_modify_group_members(
    group_resource_name: str,
    add_contacts: list[str] = None,
    remove_contacts: list[str] = None,
) -> str:
    """Add or remove contacts from a contact group."""
    return tools_contacts.contacts_modify_group_members(
        group_resource_name, add_contacts, remove_contacts
    )


@_tool()
def contacts_batch_create(contacts: list[dict]) -> str:
    """Create multiple contacts at once. Each dict: {givenName, familyName, email, phone, organization, title}."""
    return tools_contacts.contacts_batch_create(contacts)


@_tool()
def contacts_batch_delete(resource_names: list[str]) -> str:
    """Delete multiple contacts at once."""
    return tools_contacts.contacts_batch_delete(resource_names)


@_tool()
def contacts_get_photo(resource_name: str) -> str:
    """Get the photo URL for a contact."""
    return tools_contacts.contacts_get_photo(resource_name)


# ── Slides ───────────────────────────────────────────────────────────────────


@_tool()
def slides_create(title: str) -> str:
    """Create a new Google Slides presentation."""
    return tools_slides.slides_create(title)


@_tool()
def slides_read(presentation_id: str) -> str:
    """Read a presentation's metadata and text content from all slides."""
    return tools_slides.slides_read(presentation_id)


@_tool()
def slides_add_slide(
    presentation_id: str, layout: str = "BLANK", insertion_index: int = -1
) -> str:
    """Add a slide. Layouts: BLANK, CAPTION_ONLY, TITLE, TITLE_AND_BODY, TITLE_AND_TWO_COLUMNS."""
    return tools_slides.slides_add_slide(presentation_id, layout, insertion_index)


@_tool()
def slides_add_text(
    presentation_id: str, slide_id: str, text: str, shape_id: str = ""
) -> str:
    """Add text to a slide. Creates a new text box if shape_id is empty."""
    return tools_slides.slides_add_text_to_slide(
        presentation_id, slide_id, text, shape_id
    )


@_tool()
def slides_insert_shape(
    presentation_id: str,
    slide_id: str,
    shape_type: str = "RECTANGLE",
    x_pt: float = 100,
    y_pt: float = 100,
    width_pt: float = 200,
    height_pt: float = 100,
) -> str:
    """Insert a shape (RECTANGLE, ELLIPSE, TRIANGLE, STAR, ARROW_EAST, etc) onto a slide."""
    return tools_slides.slides_insert_shape(
        presentation_id, slide_id, shape_type, x_pt, y_pt, width_pt, height_pt
    )


@_tool()
def slides_insert_image(
    presentation_id: str,
    slide_id: str,
    image_url: str,
    x_pt: float = 100,
    y_pt: float = 100,
    width_pt: float = 300,
    height_pt: float = 200,
) -> str:
    """Insert an image onto a slide from a URL."""
    return tools_slides.slides_insert_image(
        presentation_id, slide_id, image_url, x_pt, y_pt, width_pt, height_pt
    )


@_tool()
def slides_insert_table(
    presentation_id: str,
    slide_id: str,
    rows: int,
    columns: int,
    x_pt: float = 50,
    y_pt: float = 100,
    width_pt: float = 600,
    height_pt: float = 300,
) -> str:
    """Insert a table onto a slide."""
    return tools_slides.slides_insert_table(
        presentation_id, slide_id, rows, columns, x_pt, y_pt, width_pt, height_pt
    )


@_tool()
def slides_insert_video(
    presentation_id: str,
    slide_id: str,
    video_id: str,
    x_pt: float = 100,
    y_pt: float = 100,
    width_pt: float = 400,
    height_pt: float = 225,
) -> str:
    """Insert a YouTube video onto a slide. video_id is the YouTube video ID."""
    return tools_slides.slides_insert_video(
        presentation_id, slide_id, video_id, x_pt, y_pt, width_pt, height_pt
    )


@_tool()
def slides_format_text(
    presentation_id: str,
    shape_id: str,
    start_index: int,
    end_index: int,
    bold: bool = None,
    italic: bool = None,
    underline: bool = None,
    font_size: float = None,
    foreground_color: str = "",
) -> str:
    """Format text within a shape on a slide (bold, italic, size, color)."""
    return tools_slides.slides_format_text(
        presentation_id,
        shape_id,
        start_index,
        end_index,
        bold,
        italic,
        underline,
        font_size,
        foreground_color,
    )


@_tool()
def slides_get_thumbnail(presentation_id: str, slide_id: str) -> str:
    """Get a thumbnail image URL for a slide."""
    return tools_slides.slides_get_thumbnail(presentation_id, slide_id)


# ── Forms ────────────────────────────────────────────────────────────────────


@_tool()
def forms_create(title: str, description: str = "") -> str:
    """Create a new Google Form."""
    return tools_forms.forms_create(title, description)


@_tool()
def forms_read(form_id: str) -> str:
    """Read a form's structure, questions, and settings."""
    return tools_forms.forms_read(form_id)


@_tool()
def forms_list_responses(form_id: str, max_results: int = 50) -> str:
    """List all responses submitted to a Google Form."""
    return tools_forms.forms_list_responses(form_id, max_results)


@_tool()
def forms_add_question(
    form_id: str,
    title: str,
    question_type: str = "TEXT",
    required: bool = False,
    options: list[str] = None,
    paragraph: bool = False,
    index: int = -1,
) -> str:
    """Add a question to a form. Types: TEXT, PARAGRAPH, RADIO, CHECKBOX, DROP_DOWN, SCALE."""
    return tools_forms.forms_add_question(
        form_id, title, question_type, required, options, paragraph, index
    )


@_tool()
def forms_update_question(
    form_id: str, item_index: int, title: str = "", required: bool = None
) -> str:
    """Update an existing question in a form."""
    return tools_forms.forms_update_question(form_id, item_index, title, required)


@_tool()
def forms_delete_question(form_id: str, item_index: int) -> str:
    """Delete a question from a form by its 0-based index."""
    return tools_forms.forms_delete_question(form_id, item_index)


@_tool()
def forms_move_question(form_id: str, from_index: int, to_index: int) -> str:
    """Move/reorder a question in a form."""
    return tools_forms.forms_move_question(form_id, from_index, to_index)


@_tool()
def forms_update_settings(
    form_id: str, is_quiz: bool = None, description: str = ""
) -> str:
    """Update form settings (make it a quiz, change description)."""
    return tools_forms.forms_update_settings(form_id, is_quiz, description)


# ── Maps (API key, not OAuth) ────────────────────────────────────────────────
# Places are dicts with "name", "lat", "lng" (from places_search).
# Times are RFC 3339 UTC, e.g. "2026-10-25T07:30:00Z".
# Google calls are capped at 50% of each free monthly allowance (see maps_usage).


@_tool()
def places_search(
    query: str, max_results: int = 3, language: str = "en", source: str = "auto"
) -> str:
    """Find places by text, e.g. 'Therme București, Bucharest'. Returns name, address, lat/lng and a Google Maps URL.
    source: auto (free OpenStreetMap first, Google only if OSM finds nothing), osm, or google (use if the OSM match is wrong)."""
    return tools_places.places_search(query, max_results, language, source)


@_tool()
def places_opening_hours(name: str, lat: float, lng: float, place_id: str = "") -> str:
    """Weekly opening hours from Google for one place. Uses the scarcest free allowance (1,000/month) — call only for flexible places in a plan. Cached 30 days."""
    return tools_places.places_opening_hours(name, lat, lng, place_id)


@_tool()
def maps_route_matrix(
    places: list[dict],
    mode: str = "WALK",
    departure_time: str = "",
    taxi_time_factor: float = 1.3,
) -> str:
    """Travel time in minutes between every pair of places. mode: WALK (Google real routes), TRANSIT (Google public transport; needs departure_time for timetables) or DRIVE (free OSRM free-flow time × taxi_time_factor)."""
    return tools_places.maps_route_matrix(
        places, mode, departure_time, taxi_time_factor
    )


@_tool()
def maps_transit_directions(
    origin: dict,
    destination: dict,
    departure_time: str = "",
    arrival_time: str = "",
    vehicle_types: list[str] = None,
    preference: str = "",
    alternatives: bool = False,
) -> str:
    """Public transport route with line numbers, direction, boarding/alighting stops, stop count and scheduled local departure/arrival times. vehicle_types: BUS, SUBWAY, TRAIN, LIGHT_RAIL, RAIL. preference: LESS_WALKING or FEWER_TRANSFERS. Set departure_time or arrival_time, not both."""
    return tools_places.maps_transit_directions(
        origin,
        destination,
        departure_time,
        arrival_time,
        vehicle_types,
        preference,
        alternatives,
    )


@_tool()
def maps_optimize_route(
    start: dict,
    places: list[dict],
    end: dict = None,
    start_time: str = "09:00",
    date: str = "",
    utc_offset_hours: float = 0,
    end_by: str = "",
    rules: dict = None,
    dry_run: bool = False,
) -> str:
    """Best visiting order for up to 8 places in one day, from start to end (default: back to start). Picks walk / public transport / taxi per leg.
    Walking: Google real routes. Public transport: Google, only for legs too long to walk. Taxi: free OSRM × taxi_time_factor.
    Each place may include: stay_minutes (default 60), open / close ('HH:MM'), fixed_time ('HH:MM', must start then).
    start_time is local 'HH:MM'; date 'YYYY-MM-DD' + utc_offset_hours (e.g. 3 for Bucharest summer, 2 winter) apply real timetables. end_by: latest local arrival at end.
    rules (optional): max_walk_minutes=20, taxi_if_transit_ratio=1.5, taxi_min_saving_minutes=15, transit_buffer_minutes=10, taxi_buffer_minutes=5, taxi_time_factor=1.3.
    dry_run=True: only report how many Google calls this would use."""
    return tools_places.maps_optimize_route(
        start, places, end, start_time, date, utc_offset_hours, end_by, rules, dry_run
    )


@_tool()
def maps_usage() -> str:
    """Month-to-date Google Maps usage per billing SKU, with the guard limit (50% of the free allowance) and what's left."""
    return tools_places.maps_usage()


@_tool()
def maps_export_kml(title: str, layers: list[dict], output_path: str) -> str:
    """Write a KML file to import into Google My Maps (max 10 layers). layers: [{"name": "Day 1 — ...", "places": [{"name", "lat", "lng", "description"?, "maps_url"?}]}]. output_path: absolute file path."""
    return tools_places.maps_export_kml(title, layers, output_path)


# ── Entry point ──────────────────────────────────────────────────────────────


def main():
    mcp.run()


if __name__ == "__main__":
    main()
