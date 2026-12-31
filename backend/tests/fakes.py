"""DynamoDB and S3 in memory, as far as director/api uses them."""
import sys
from pathlib import Path

from boto3.dynamodb.conditions import AttributeBase, ConditionBase

sys.path.append(str(Path(__file__).parents[2] / "director/api"))          # its modules import each other by name


def _holds(condition, item) -> bool:
    e = condition.get_expression()
    op, values = e["operator"], e["values"]
    if op in ("AND", "OR"):
        a, b = (_holds(v, item) for v in values)
        return (a and b) if op == "AND" else (a or b)
    left = item.get(values[0].name) if isinstance(values[0], AttributeBase) else values[0]
    if left is None:
        return False
    return {"=": lambda: left == values[1], "<": lambda: left < values[1], ">": lambda: left > values[1], "begins_with": lambda: str(left).startswith(values[1])}[op]()


class Table:
    def __init__(self, key="pk"):
        self.items, self.key = {}, key

    def put_item(self, Item):
        self.items[(Item[self.key], Item["sk"])] = dict(Item)

    def get_item(self, Key, **_):
        item = self.items.get((Key[self.key], Key["sk"]))
        return {"Item": dict(item)} if item else {}

    def delete_item(self, Key):
        self.items.pop((Key[self.key], Key["sk"]), None)

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues, ExpressionAttributeNames={}):
        item = self.items.setdefault((Key[self.key], Key["sk"]), dict(Key))
        for part in UpdateExpression.removeprefix("SET ").split(","):
            name, value = (x.strip() for x in part.split("="))
            item[ExpressionAttributeNames.get(name, name)] = ExpressionAttributeValues[value]

    def query(self, KeyConditionExpression: ConditionBase, IndexName=None, ScanIndexForward=True, Limit=None, FilterExpression=None, **_):
        found = [dict(i) for i in self.items.values() if _holds(KeyConditionExpression, i) and (not FilterExpression or _holds(FilterExpression, i))]
        found.sort(key=lambda i: i.get("created", 0) if IndexName else i["sk"], reverse=not ScanIndexForward)
        return {"Items": found[:Limit]}


class S3:
    def __init__(self):
        self.files = {}

    def put_object(self, Key, Body, **_):
        self.files[Key] = Body

    def generate_presigned_post(self, bucket, key, Fields, Conditions, ExpiresIn):
        return {"url": f"https://{bucket}.example", "fields": {**Fields, "key": key}}

    def copy_object(self, Key, CopySource, **_):
        self.files[Key] = self.files[CopySource["Key"]]
