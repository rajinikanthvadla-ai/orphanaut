"""RDS instance and cluster scanner."""

from __future__ import annotations

from botocore.exceptions import ClientError

from orphanaut.dependencies import Action, dep
from orphanaut.models import AwsResource
from orphanaut.scanners.base import BaseScanner


class RdsScanner(BaseScanner):
    service_name = "RDS"

    def scan(self) -> list[AwsResource]:
        resources: list[AwsResource] = []
        try:
            rds = self.client("rds")

            paginator = rds.get_paginator("describe_db_instances")
            for page in paginator.paginate():
                for db in page.get("DBInstances", []):
                    cluster_id = db.get("DBClusterIdentifier", "")
                    protected = bool(db.get("DeletionProtection"))
                    snapshot_dep = (
                        dep("Final snapshot", "taken by the cluster", Action.KEEP,
                            "cluster members are snapshotted with their cluster")
                        if cluster_id else
                        dep("Final snapshot", "taken before delete", Action.KEEP,
                            "kept and billed as snapshot storage; untick it in the "
                            "confirm dialog to skip")
                    )
                    resources.append(
                        AwsResource(
                            resource_id=db["DBInstanceIdentifier"],
                            name=db["DBInstanceIdentifier"],
                            service="RDS",
                            resource_type="DB Instance",
                            region=self.region,
                            status=db.get("DBInstanceStatus", "unknown"),
                            details=(
                                f"Engine: {db.get('Engine', '')} {db.get('DBInstanceClass', '')}"
                            ),
                            deletable=not protected,
                            extra={
                                "db_instance_identifier": db["DBInstanceIdentifier"],
                                "db_cluster_identifier": cluster_id,
                                "tags": self._tags(db.get("TagList")),
                                "dependents": [
                                    dep("Automated backups", "all retained backups"),
                                    snapshot_dep,
                                ],
                                **({"impact_note": "deletion protection is on"}
                                   if protected else {}),
                            },
                        )
                    )

            cluster_paginator = rds.get_paginator("describe_db_clusters")
            for page in cluster_paginator.paginate():
                for cluster in page.get("DBClusters", []):
                    protected = bool(cluster.get("DeletionProtection"))
                    resources.append(
                        AwsResource(
                            resource_id=cluster["DBClusterIdentifier"],
                            name=cluster["DBClusterIdentifier"],
                            service="RDS",
                            resource_type="DB Cluster",
                            region=self.region,
                            status=cluster.get("Status", "unknown"),
                            details=f"Engine: {cluster.get('Engine', '')}",
                            deletable=not protected,
                            extra={
                                **({"impact_note": "deletion protection is on"}
                                   if protected else {}),
                                "db_cluster_identifier": cluster["DBClusterIdentifier"],
                                "tags": self._tags(cluster.get("TagList")),
                                "member_instances": [
                                    m["DBInstanceIdentifier"]
                                    for m in cluster.get("DBClusterMembers", [])
                                ],
                                "dependents": [
                                    dep("Cluster instance", m["DBInstanceIdentifier"],
                                        note="writer" if m.get("IsClusterWriter") else "reader")
                                    for m in cluster.get("DBClusterMembers", [])
                                ]
                                + [
                                    dep("Automated backups", "all retained backups"),
                                    dep("Final snapshot", "taken before delete", Action.KEEP,
                                        "kept and billed as snapshot storage"),
                                ],
                            },
                        )
                    )
        except ClientError:
            raise
        return resources
