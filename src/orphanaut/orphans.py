"""Which scanned resources are likely leftovers, in use, or protected by a keep tag.

The scan lists everything it can see. By default the results hide resources
with a clear "in use" signal (a running VM, an attached disk, an associated IP)
so a stray "Select all" can't reach them, and anything carrying a keep tag is
locked against delete.
"""

from __future__ import annotations

from orphanaut.models import CloudProvider, CloudResource

# Tag keys (case-insensitive) that lock a resource. Any value except "false"/"no"/"0" counts.
KEEP_TAG_KEYS = frozenset({"orphanaut:keep", "orphanaut-keep", "donotdelete", "do-not-delete"})
_FALSY = {"false", "no", "0", "off"}

_RUNNING = {"running", "pending", "starting", "provisioning", "staging"}


def tags_of(resource: CloudResource) -> dict[str, str]:
    tags = resource.extra.get("tags") or {}
    return {str(k): str(v) for k, v in tags.items()} if isinstance(tags, dict) else {}


def keep_tag(resource: CloudResource) -> str:
    """The keep tag that locks this resource, or '' when there is none."""
    for key, value in tags_of(resource).items():
        if key.lower() in KEEP_TAG_KEYS and value.strip().lower() not in _FALSY:
            return key
    return ""


def apply_keep_tag(resource: CloudResource) -> None:
    key = keep_tag(resource)
    if key:
        resource.deletable = False
        resource.extra["impact_note"] = f"locked by the '{key}' tag"


def is_in_use(resource: CloudResource) -> bool:
    """True only when the scan saw a clear sign the resource is actively used."""
    status = (resource.status or "").lower()
    match (resource.provider, resource.service, resource.resource_type):
        case (CloudProvider.AWS, "EC2", "Instance"):
            return status in _RUNNING
        case (CloudProvider.AWS, "EBS", "Volume"):
            return "(attached)" in status
        case (CloudProvider.AWS, "EC2", "Elastic IP"):
            return status == "associated"
        case (CloudProvider.GCP, _, "Instance"):
            return status in _RUNNING
        case (CloudProvider.AZURE, _, "Managed Disk" | "Public IP") | (
                CloudProvider.GCP, _, "Disk" | "Static IP"):
            # These scanners already lock attached disks / IPs.
            return not resource.deletable and not keep_tag(resource)
    return False
