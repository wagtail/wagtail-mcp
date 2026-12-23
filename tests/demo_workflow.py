"""Run separately with the demo settings via just test-demo."""

import pytest

from blog.models import BlogPage
from conftest import make_token
from django.contrib.auth import get_user_model
from django.core.management import call_command
from test_protocol import call_tool, call_tool_raw


@pytest.mark.django_db(transaction=True)
def test_blog_review(client):
    call_command("load_initial_data")

    users = get_user_model().objects
    editor = make_token(users.get(username="editor"))
    admin = make_token(users.get(username="admin"))
    operations = call_tool(client, editor, "api_schema")["operations"]
    assert operations["pages_actions_workflow_submit"] == {
        "method": "POST",
        "path": "/api/v3/pages/{page_id}/actions/workflow/submit/",
    }

    page = BlogPage.objects.live().first()
    original_title = page.title
    title = f"Revised {original_title}"
    call_tool(client, editor, "pages_update", page_id=page.pk, title=title)

    def workflow(bearer, operation, **kwargs):
        return call_tool(
            client,
            bearer,
            "api_call",
            operation_id=operation,
            path_params={"page_id": page.pk},
            **kwargs,
        )

    submitted = workflow(editor, "pages_actions_workflow_submit")
    assert submitted["workflow"]["name"] == "Blog review"
    assert submitted["workflow_state"]["status"] == "in_progress"
    assert "approve" not in submitted["allowed_actions"]

    denied = call_tool_raw(
        client,
        editor,
        "api_call",
        operation_id="pages_actions_workflow_approve",
        path_params={"page_id": page.pk},
        body={},
    )
    assert denied["isError"]
    assert "(403)" in denied["content"][0]["text"]
    page.refresh_from_db()
    assert page.live
    assert page.title == original_title
    assert page.get_latest_revision_as_object().title == title

    review = workflow(admin, "pages_workflow_status")
    assert "approve" in review["allowed_actions"]
    approved = workflow(admin, "pages_actions_workflow_approve", body={})
    assert approved["workflow_state"]["status"] == "approved"
    page.refresh_from_db()
    assert page.title == title
    assert page.live
    history = workflow(admin, "pages_workflow_history")
    assert history["items"][0]["status"] == "approved"
