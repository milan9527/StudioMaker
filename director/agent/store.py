"""Projects and their events in DynamoDB. One project = one partition = one runtime session; IAM lets a session reach only its own partition."""
import json
import os
import time
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

_table = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1")).Table(os.environ["TABLE"])


def _plain(value):
    return json.loads(json.dumps(value, default=float))


def _item(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str), parse_float=Decimal)


class Project:
    def __init__(self, id: str):
        self.id = id
        self.meta = _plain(_table.get_item(Key={"pk": id, "sk": "meta"}, ConsistentRead=True).get("Item") or {})
        last = _table.query(KeyConditionExpression=Key("pk").eq(id) & Key("sk").begins_with("e#"), ScanIndexForward=False, Limit=1)["Items"]
        self._next = int(last[0]["sk"][2:]) + 1 if last else 1

    def set(self, **fields) -> None:
        fields["updated"] = time.time()
        self.meta.update(fields)
        _table.update_item(Key={"pk": self.id, "sk": "meta"}, UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in fields),
                           ExpressionAttributeNames={f"#{k}": k for k in fields}, ExpressionAttributeValues={f":{k}": v for k, v in _item(fields).items()})

    def event(self, kind: str, **data) -> int:
        """kind: user | say | step | show | ask | answer | video | error | state"""
        number, self._next = self._next, self._next + 1
        _table.put_item(Item=_item({"pk": self.id, "sk": f"e#{number:08d}", "n": number, "kind": kind, "at": time.time(), **data}))
        return number
