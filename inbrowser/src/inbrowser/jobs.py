import asyncio
import uuid

from .protocol import BrowserError, require


class Jobs:
    def __init__(self):
        self.records = {}
        self.tasks = {}

    def start(self, session, run):
        jid = uuid.uuid4().hex[:12]
        record = {"job_id": jid, "session_id": session, "status": "QUEUED", "bytes": 0}
        self.records[jid] = record

        async def execute():
            record["status"] = "RUNNING"
            try:
                record["result"] = await run(record)
                record["status"] = "COMPLETED"
            except asyncio.CancelledError:
                record["status"] = "CANCELLED"
            except BrowserError as e:
                record.update(status="FAILED", error={"code": e.code, "message": str(e)})
            except Exception:
                record.update(
                    status="FAILED",
                    error={
                        "code": "DOWNLOAD_FAILED",
                        "message": "Download failed; check access, network, format and dependencies.",
                    },
                )

        self.tasks[jid] = asyncio.create_task(execute())
        return dict(record)

    def get(self, jid):
        require(jid in self.records, "JOB_NOT_FOUND", "Unknown download job.")
        return dict(self.records[jid])

    async def cancel(self, jid):
        self.get(jid)
        self.tasks[jid].cancel()
        await asyncio.gather(self.tasks[jid], return_exceptions=True)
        if self.records[jid]["status"] == "QUEUED":
            self.records[jid]["status"] = "CANCELLED"
        return self.get(jid)

    def active(self, sid):
        return any(
            r["session_id"] == sid and r["status"] in ("QUEUED", "RUNNING") for r in self.records.values()
        )

    async def shutdown(self):
        for jid in list(self.tasks):
            await self.cancel(jid)
