"""Keep tags and the in-use filter."""

import pytest

from orphanaut.actions.deleter import DeleteError, delete_resource
from orphanaut.models import CloudProvider, CloudResource
from orphanaut.orphans import apply_keep_tag, is_in_use, keep_tag
from tests.fakes import FakeClient, FakeSession


def _res(service, rtype, status="", provider=CloudProvider.AWS, deletable=True, **extra):
    return CloudResource("id-1", "n", service, rtype, "us-east-1", status, "",
                         provider=provider, deletable=deletable, extra=extra)


@pytest.mark.parametrize(("tags", "locked"), [
    ({"orphanaut:keep": "true"}, True),
    ({"DoNotDelete": ""}, True),
    ({"do-not-delete": "yes"}, True),
    ({"orphanaut:keep": "false"}, False),
    ({"Name": "keep"}, False),
    ({}, False),
])
def test_keep_tag(tags, locked):
    resource = _res("EBS", "Volume", tags=tags)
    assert bool(keep_tag(resource)) is locked
    apply_keep_tag(resource)
    assert resource.deletable is (not locked)


def test_deleter_refuses_keep_tagged_resource_even_if_marked_deletable():
    ec2 = FakeClient()
    resource = _res("EBS", "Volume", tags={"DoNotDelete": "1"}, volume_id="vol-1")
    with pytest.raises(DeleteError, match="DoNotDelete"):
        delete_resource(FakeSession({"ec2": ec2}), resource)
    assert ec2.calls == []


@pytest.mark.parametrize(("resource", "in_use"), [
    (_res("EC2", "Instance", "running"), True),
    (_res("EC2", "Instance", "stopped"), False),
    (_res("EBS", "Volume", "in-use (attached)"), True),
    (_res("EBS", "Volume", "available (unattached)"), False),
    (_res("EC2", "Elastic IP", "associated"), True),
    (_res("EC2", "Elastic IP", "unassociated"), False),
    (_res("S3", "Bucket", "active"), False),
    (_res("Compute", "Instance", "running", CloudProvider.GCP), True),
    (_res("Compute", "Disk", "READY", CloudProvider.GCP, deletable=False), True),
    (_res("Compute", "Managed Disk", "Unattached", CloudProvider.AZURE), False),
])
def test_is_in_use(resource, in_use):
    assert is_in_use(resource) is in_use


def test_scanners_capture_tags():
    from orphanaut.scanners.ebs import EbsVolumeScanner

    ec2 = FakeClient({"describe_volumes": {"Volumes": [
        {"VolumeId": "vol-1", "Attachments": [],
         "Tags": [{"Key": "orphanaut:keep", "Value": "true"}]}]}})
    [volume] = EbsVolumeScanner(FakeSession({"ec2": ec2}), "us-east-1").scan()
    assert keep_tag(volume) == "orphanaut:keep"
