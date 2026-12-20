"""Persist only paused LangGraph snapshots with the fenced turn, in the same SQL transaction."""

from base64 import b64decode, b64encode
import json

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


def pause(saver, config):
    snapshot = saver.get_tuple(config)

    def pack(value):
        kind, blob = saver.serde.dumps_typed(value)
        return kind, b64encode(blob).decode("ascii")

    return json.dumps(
        dict(
            config=snapshot.config,
            state=pack(snapshot.checkpoint),
            metadata=pack(snapshot.metadata),
            writes=[(task, key, pack(value)) for task, key, value in snapshot.pending_writes],
        )
    )


def resume(db, key, reply):
    from app.agent.engine import workflow

    row = db.one("SELECT snapshot FROM graph_pauses WHERE turn_id=?", (key,))
    if row is None:
        return False
    saved = json.loads(row["snapshot"])
    config = saved["config"]
    if config["configurable"]["thread_id"] != key:
        raise ValueError("Checkpoint belongs to another turn")
    saver = InMemorySaver()

    def unpack(pair):
        return saver.serde.loads_typed((pair[0], b64decode(pair[1])))

    checkpoint = unpack(saved["state"])
    base = {"configurable": {"thread_id": key, "checkpoint_ns": ""}}
    saver.put(base, checkpoint, unpack(saved["metadata"]), checkpoint["channel_versions"])
    for task, channel, value in saved["writes"]:
        saver.put_writes(config, [(channel, unpack(value))], task)
    output = workflow.compile(checkpointer=saver).invoke(Command(resume=reply), config)
    if output.get("human_reply") != reply:
        raise ValueError("Review did not resume")
    db.execute("DELETE FROM graph_pauses WHERE turn_id=?", (key,))
    return True
