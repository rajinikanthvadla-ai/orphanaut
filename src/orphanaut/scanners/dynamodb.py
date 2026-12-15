"""DynamoDB table scanner."""

from __future__ import annotations

from botocore.exceptions import ClientError

from orphanaut.models import AwsResource
from orphanaut.scanners.base import BaseScanner


class DynamoDbScanner(BaseScanner):
    service_name = "DynamoDB"

    def scan(self) -> list[AwsResource]:
        resources: list[AwsResource] = []
        try:
            client = self.client("dynamodb")
            paginator = client.get_paginator("list_tables")
            for page in paginator.paginate():
                for table_name in page.get("TableNames", []):
                    table = client.describe_table(TableName=table_name)["Table"]
                    billing_mode = table.get("BillingModeSummary", {}).get(
                        "BillingMode", "PROVISIONED"
                    )
                    protected = bool(table.get("DeletionProtectionEnabled"))
                    resources.append(
                        AwsResource(
                            resource_id=table_name,
                            name=table_name,
                            service="DynamoDB",
                            resource_type="Table",
                            region=self.region,
                            status=table.get("TableStatus", "ACTIVE"),
                            details=f"Billing: {billing_mode}",
                            deletable=not protected,
                            extra={"table_name": table_name,
                                   "tags": self._table_tags(client, table.get("TableArn")),
                                   **({"impact_note": "deletion protection is on"}
                                      if protected else {})},
                        )
                    )
        except ClientError:
            raise
        return resources

    def _table_tags(self, client, arn: str | None) -> dict[str, str]:
        if not arn:
            return {}
        try:
            return self._tags(client.list_tags_of_resource(ResourceArn=arn).get("Tags"))
        except ClientError:
            return {}
