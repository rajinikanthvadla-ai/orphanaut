"""Delete safety: audit log, confirm dialog rules and RDS protection."""

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from orphanaut import audit  # noqa: E402
from orphanaut.models import CloudResource  # noqa: E402
from orphanaut.scanners.rds import RdsScanner  # noqa: E402
from tests.fakes import FakeClient, FakeSession  # noqa: E402


def _res(service="EC2", rtype="Instance", rid="i-1", **extra):
    return CloudResource(rid, rid, service, rtype, "us-east-1", "running", "", extra=extra)


def test_audit_record_appends_json_lines(monkeypatch, tmp_path):
    log = tmp_path / "sub" / "audit.log"
    monkeypatch.setenv("ORPHANAUT_AUDIT_LOG", str(log))
    audit.record("delete_requested", _res(), "123456789012")
    audit.record("delete_failed", _res(), "123456789012", error="AccessDenied")
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    assert [entry["event"] for entry in lines] == ["delete_requested", "delete_failed"]
    assert lines[0]["account"] == "123456789012" and lines[0]["id"] == "i-1"
    assert lines[1]["error"] == "AccessDenied"


def test_audit_record_never_raises(monkeypatch, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setenv("ORPHANAUT_AUDIT_LOG", str(blocker / "audit.log"))
    audit.record("delete_requested", _res())  # parent is a file: OSError swallowed


def test_rds_scanner_marks_protected_and_cluster_members():
    rds = FakeClient({
        "describe_db_instances": {"DBInstances": [
            {"DBInstanceIdentifier": "db1", "DeletionProtection": True},
            {"DBInstanceIdentifier": "m1", "DBClusterIdentifier": "cl1"},
        ]},
        "describe_db_clusters": {"DBClusters": [
            {"DBClusterIdentifier": "cl1", "DeletionProtection": False, "DBClusterMembers": []},
        ]},
    })
    found = {r.resource_id: r for r in RdsScanner(FakeSession({"rds": rds}), "us-east-1").scan()}
    assert found["db1"].deletable is False
    assert "deletion protection" in found["db1"].extra["impact_note"]
    assert found["m1"].deletable is True
    assert found["m1"].extra["db_cluster_identifier"] == "cl1"
    assert found["cl1"].deletable is True


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_small_compute_delete_needs_only_the_checkbox(app):
    from orphanaut.ui.impact_panel import DeleteConfirmDialog

    dialog = DeleteConfirmDialog([_res()])
    assert not dialog._typed.isVisibleTo(dialog)
    assert not dialog._ok.isEnabled()
    dialog._check.setChecked(True)
    assert dialog._ok.isEnabled()


@pytest.mark.parametrize("resources", [
    [_res(rid=f"i-{n}") for n in range(5)],
    [_res("S3", "Bucket", "b1")],
    [_res("DynamoDB", "Table", "t1")],
])
def test_bulk_or_data_delete_needs_typed_word(app, resources):
    from orphanaut.ui.impact_panel import TYPED_CONFIRM_WORD, DeleteConfirmDialog

    dialog = DeleteConfirmDialog(resources)
    dialog._check.setChecked(True)
    assert not dialog._ok.isEnabled()
    dialog._typed.setText("delete")
    assert not dialog._ok.isEnabled()
    dialog._typed.setText(TYPED_CONFIRM_WORD)
    assert dialog._ok.isEnabled()


def test_unticking_snapshot_marks_databases_to_skip(app):
    from orphanaut.ui.impact_panel import TYPED_CONFIRM_WORD, DeleteConfirmDialog

    db = _res("RDS", "DB Instance", "db1", db_instance_identifier="db1")
    dialog = DeleteConfirmDialog([db])
    assert dialog._snapshot.isVisibleTo(dialog) and dialog._snapshot.isChecked()
    dialog._snapshot.setChecked(False)
    dialog._check.setChecked(True)
    dialog._typed.setText(TYPED_CONFIRM_WORD)
    dialog.accept()
    assert db.extra["skip_final_snapshot"] is True


def test_default_keeps_database_snapshot(app):
    from orphanaut.ui.impact_panel import TYPED_CONFIRM_WORD, DeleteConfirmDialog

    db = _res("RDS", "DB Instance", "db1", db_instance_identifier="db1")
    dialog = DeleteConfirmDialog([db])
    dialog._check.setChecked(True)
    dialog._typed.setText(TYPED_CONFIRM_WORD)
    dialog.accept()
    assert db.extra["skip_final_snapshot"] is False
