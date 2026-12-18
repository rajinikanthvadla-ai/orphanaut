"""Core AWS scanners against canned API responses (no network)."""

from botocore.exceptions import ClientError

from orphanaut.scanners.dynamodb import DynamoDbScanner
from orphanaut.scanners.ebs import EbsVolumeScanner
from orphanaut.scanners.ec2 import Ec2InstanceScanner
from orphanaut.scanners.eip import ElasticIpScanner
from orphanaut.scanners.elb import LoadBalancerScanner
from orphanaut.scanners.s3 import S3Scanner
from tests.fakes import FakeClient, FakeSession


def _scan(scanner_cls, clients, **kwargs):
    return {r.resource_id: r for r in scanner_cls(FakeSession(clients), "us-east-1",
                                                  **kwargs).scan()}


def _denied(op):
    def raise_(_kw):
        raise ClientError({"Error": {"Code": "AccessDenied"}}, op)
    return raise_


def test_ec2_skips_terminated_and_marks_termination_protection():
    ec2 = FakeClient({
        "describe_instances": {"Reservations": [{"Instances": [
            {"InstanceId": "i-keep", "State": {"Name": "running"}, "InstanceType": "t3.micro",
             "Tags": [{"Key": "Name", "Value": "prod"}],
             "BlockDeviceMappings": [
                 {"DeviceName": "/dev/xvda", "Ebs": {"VolumeId": "vol-1",
                                                     "DeleteOnTermination": True}},
                 {"DeviceName": "/dev/xvdb", "Ebs": {"VolumeId": "vol-2",
                                                     "DeleteOnTermination": False}},
             ]},
            {"InstanceId": "i-free", "State": {"Name": "stopped"}},
            {"InstanceId": "i-dead", "State": {"Name": "terminated"}},
        ]}]},
        "describe_instance_attribute": lambda kw: {
            "DisableApiTermination": {"Value": kw["InstanceId"] == "i-keep"}},
    })
    found = _scan(Ec2InstanceScanner, {"ec2": ec2})
    assert set(found) == {"i-keep", "i-free"}
    assert found["i-keep"].name == "prod"
    assert found["i-keep"].deletable is False
    assert "termination protection" in found["i-keep"].extra["impact_note"]
    assert found["i-free"].deletable is True
    actions = {d["name"]: d["action"] for d in found["i-keep"].dependents}
    assert actions["vol-1"] != actions["vol-2"]


def test_ec2_protection_lookup_failure_does_not_hide_the_instance():
    ec2 = FakeClient({
        "describe_instances": {"Reservations": [{"Instances": [
            {"InstanceId": "i-1", "State": {"Name": "running"}}]}]},
        "describe_instance_attribute": _denied("DescribeInstanceAttribute"),
    })
    assert _scan(Ec2InstanceScanner, {"ec2": ec2})["i-1"].deletable is True


def test_ebs_reports_attachment_state():
    ec2 = FakeClient({"describe_volumes": {"Volumes": [
        {"VolumeId": "vol-a", "State": "in-use", "Attachments": [{"InstanceId": "i-1"}],
         "Size": 8, "VolumeType": "gp3"},
        {"VolumeId": "vol-b", "State": "available", "Attachments": [], "Size": 100},
    ]}})
    found = _scan(EbsVolumeScanner, {"ec2": ec2})
    assert found["vol-a"].status == "in-use (attached)"
    assert found["vol-b"].status == "available (unattached)"


def test_eip_on_network_interface_counts_as_associated():
    ec2 = FakeClient({"describe_addresses": {"Addresses": [
        {"AllocationId": "eipalloc-nat", "PublicIp": "1.1.1.1",
         "AssociationId": "eipassoc-1", "NetworkInterfaceId": "eni-1"},
        {"AllocationId": "eipalloc-vm", "PublicIp": "2.2.2.2", "InstanceId": "i-1"},
        {"AllocationId": "eipalloc-free", "PublicIp": "3.3.3.3"},
    ]}})
    found = _scan(ElasticIpScanner, {"ec2": ec2})
    assert found["eipalloc-nat"].status == "associated"
    assert found["eipalloc-vm"].status == "associated"
    assert found["eipalloc-free"].status == "unassociated"


def test_dynamodb_deletion_protection_blocks_delete():
    ddb = FakeClient({
        "list_tables": {"TableNames": ["locked", "open"]},
        "describe_table": lambda kw: {"Table": {
            "TableName": kw["TableName"],
            "DeletionProtectionEnabled": kw["TableName"] == "locked"}},
    })
    found = _scan(DynamoDbScanner, {"dynamodb": ddb})
    assert found["locked"].deletable is False
    assert found["open"].deletable is True


def test_elbv2_deletion_protection_blocks_delete():
    elbv2 = FakeClient({
        "describe_load_balancers": {"LoadBalancers": [
            {"LoadBalancerArn": "arn:locked", "LoadBalancerName": "a", "Type": "application"},
            {"LoadBalancerArn": "arn:open", "LoadBalancerName": "b", "Type": "network"},
        ]},
        "describe_load_balancer_attributes": lambda kw: {"Attributes": [
            {"Key": "deletion_protection.enabled",
             "Value": "true" if kw["LoadBalancerArn"] == "arn:locked" else "false"}]},
    })
    elb = FakeClient({"describe_load_balancers": {"LoadBalancerDescriptions": []}})
    found = _scan(LoadBalancerScanner, {"elbv2": elbv2, "elb": elb})
    assert found["arn:locked"].deletable is False
    assert found["arn:open"].deletable is True
    assert found["arn:open"].resource_type == "NETWORK Load Balancer"


def test_s3_bucket_region_lookup():
    s3 = FakeClient({
        "list_buckets": {"Buckets": [{"Name": "us"}, {"Name": "eu"}, {"Name": "legacy"},
                                 {"Name": "denied"}]},
        "get_bucket_location": lambda kw: (
            _denied("GetBucketLocation")(kw) if kw["Bucket"] == "denied"
            else {"LocationConstraint": {"eu": "eu-west-1", "legacy": "EU"}.get(kw["Bucket"])}),
    })
    found = _scan(S3Scanner, {"s3": s3})
    assert found["us"].region == "us-east-1"
    assert found["eu"].region == "eu-west-1"
    assert found["legacy"].region == "eu-west-1"  # pre-2008 buckets report "EU"
    assert found["denied"].region == "global"


def test_eks_lists_every_page_of_node_groups_and_fargate_profiles():
    import boto3
    from botocore.stub import Stubber

    from orphanaut.scanners.eks import EksScanner

    eks = boto3.client("eks", region_name="us-east-1", aws_access_key_id="x",
                       aws_secret_access_key="x")
    with Stubber(eks) as stub:
        stub.add_response("list_clusters", {"clusters": ["c1"]})
        stub.add_response("describe_cluster", {"cluster": {
            "name": "c1", "arn": "arn:c1", "status": "ACTIVE", "version": "1.31"}})
        stub.add_response("list_nodegroups", {"nodegroups": ["ng1"], "nextToken": "t"})
        stub.add_response("list_nodegroups", {"nodegroups": ["ng2"]})
        stub.add_response("list_fargate_profiles",
                          {"fargateProfileNames": ["fp1"], "nextToken": "t"})
        stub.add_response("list_fargate_profiles", {"fargateProfileNames": ["fp2"]})
        found = _scan(EksScanner, {"eks": eks})
    assert found["arn:c1"].extra["nodegroups"] == ["ng1", "ng2"]
    assert found["arn:c1"].extra["fargate_profiles"] == ["fp1", "fp2"]
