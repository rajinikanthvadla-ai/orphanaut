"""Elastic IP scanner."""

from __future__ import annotations

from botocore.exceptions import ClientError

from orphanaut.models import AwsResource
from orphanaut.scanners.base import BaseScanner


class ElasticIpScanner(BaseScanner):
    service_name = "EC2"

    def scan(self) -> list[AwsResource]:
        resources: list[AwsResource] = []
        try:
            ec2 = self.client("ec2")
            response = ec2.describe_addresses()
            for addr in response.get("Addresses", []):
                allocation_id = addr.get("AllocationId", addr.get("PublicIp", ""))
                # An EIP can be attached to a bare network interface (NAT gateway, load
                # balancer) with no InstanceId.
                in_use = any(addr.get(k) for k in ("InstanceId", "AssociationId",
                                                   "NetworkInterfaceId"))
                associated = "associated" if in_use else "unassociated"
                resources.append(
                    AwsResource(
                        resource_id=allocation_id,
                        name=addr.get("PublicIp", ""),
                        service="EC2",
                        resource_type="Elastic IP",
                        region=self.region,
                        status=associated,
                        details=f"IP: {addr.get('PublicIp', 'N/A')}",
                        extra={
                            "allocation_id": addr.get("AllocationId"),
                            "public_ip": addr.get("PublicIp"),
                            "tags": self._tags(addr.get("Tags")),
                        },
                    )
                )
        except ClientError:
            raise
        return resources
