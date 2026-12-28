"""Worker service: consume render jobs from SQS, one at a time per task.

While a job runs the task has ECS task scale-in protection and keeps extending the
message's visibility, so autoscaling never stops a render and no second worker picks it up.
"""
import json
import logging
import os
import signal
import threading
import urllib.request

import boto3

from studiomaker import config, figure_studio, pipeline, production

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")
sqs = boto3.client("sqs", region_name=config.AWS_REGION)
stopping = False


# The message stays invisible for LEASE_SECONDS past each heartbeat. Shorter on the modelling GPU, where an interrupted job keeps an expensive machine waiting
HEARTBEAT_SECONDS, LEASE_SECONDS = (60, 240) if config.UNTIL_EMPTY else (300, 900)
PROTECT_MINUTES = 480    # longest job; protection is lifted as soon as the queue is empty


def set_scale_in_protection(enabled: bool) -> None:
    agent = os.getenv("ECS_AGENT_URI")
    if not agent:  # not running on ECS (local dev)
        return
    body = {"ProtectionEnabled": enabled}
    if enabled:
        body["ExpiresInMinutes"] = PROTECT_MINUTES
    req = urllib.request.Request(f"{agent}/task-protection/v1/state", data=json.dumps(body).encode(),
                                 method="PUT", headers={"Content-Type": "application/json"})
    try:
        reply = json.loads(urllib.request.urlopen(req, timeout=5).read())
        if reply.get("failure") or reply.get("error"):      # reported with a 200 status
            log.warning("task protection not updated: %s", reply)
    except Exception:
        log.exception("could not update task protection")


def heartbeat(receipt: str, done: threading.Event) -> None:
    """Keep the message invisible and the task protected for as long as the job runs.

    Without this a render longer than the queue's visibility timeout is handed to a second worker.
    """
    while not done.wait(HEARTBEAT_SECONDS):
        try:
            sqs.change_message_visibility(QueueUrl=config.JOBS_QUEUE_URL, ReceiptHandle=receipt,
                                          VisibilityTimeout=LEASE_SECONDS)
        except Exception:
            log.exception("could not extend message visibility")
        set_scale_in_protection(True)


def on_sigterm(*_):
    global stopping
    stopping = True
    log.info("SIGTERM received; finishing current job before exit")


def main() -> None:
    signal.signal(signal.SIGTERM, on_sigterm)
    log.info("worker started, queue=%s", config.JOBS_QUEUE_URL)
    protected = False
    while not stopping:
        # A short lease (extended by the heartbeat) hands the job to another worker soon after a crash
        resp = sqs.receive_message(QueueUrl=config.JOBS_QUEUE_URL, MaxNumberOfMessages=1, WaitTimeSeconds=20,
                                   VisibilityTimeout=LEASE_SECONDS, MessageSystemAttributeNames=["ApproximateReceiveCount"])
        messages = resp.get("Messages", [])
        if not messages and config.UNTIL_EMPTY:
            break
        if not messages and protected:
            # Stay protected between back-to-back jobs, so a pending scale-in can't stop the next one
            set_scale_in_protection(False)
            protected = False
        for msg in messages:
            if stopping:  # told to stop while waiting: give the job back instead of being killed mid-render
                sqs.change_message_visibility(QueueUrl=config.JOBS_QUEUE_URL, ReceiptHandle=msg["ReceiptHandle"],
                                              VisibilityTimeout=0)
                break
            task = json.loads(msg["Body"])
            job_id = task.get("job_id") or f"{task.get('series') or task['figure']} {task['step']}"
            log.info("job %s started", job_id)
            set_scale_in_protection(True)
            protected = True
            done = threading.Event()
            threading.Thread(target=heartbeat, args=(msg["ReceiptHandle"], done), daemon=True).start()
            try:
                if "series" in task:       # a step of the short-drama studio
                    production.run(task)
                elif "figure" in task:     # a character for the library
                    figure_studio.run(task, attempt=int(msg.get("Attributes", {}).get("ApproximateReceiveCount", 1)))
                else:
                    pipeline.run_job(job_id)
            finally:
                done.set()
                # run_job records failures on the job itself, so the message is always consumed
                sqs.delete_message(QueueUrl=config.JOBS_QUEUE_URL, ReceiptHandle=msg["ReceiptHandle"])
            log.info("job %s finished", job_id)


if __name__ == "__main__":
    main()
