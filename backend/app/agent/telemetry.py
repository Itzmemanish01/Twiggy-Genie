"""Request-local measurements; never include credentials or provider responses."""
from contextvars import ContextVar
from time import perf_counter

measurements = ContextVar("measurements", default=None)


def record_model(response=None, error=None):
    trace = measurements.get()
    if trace is not None:
        usage = getattr(response, "usage_metadata", None)
        trace["models"].append({
            "model": getattr(response, "model_version", None),
            "error": error,
            "usage": {key: getattr(usage, key, None) for key in (
                "prompt_token_count", "candidates_token_count", "thoughts_token_count",
                "cached_content_token_count", "total_token_count",
            )} if usage else None,
        })


class MeasuredSession:
    def __init__(self, session, trace):
        self.session, self.trace = session, trace

    async def list_tools(self):
        return await self.session.list_tools()

    async def call_tool(self, name, arguments):
        start = perf_counter()
        entry = {"name": name, "status": "transport_error"}
        try:
            result = await self.session.call_tool(name, arguments)
            entry["status"] = "error" if result.isError else "ok"
            return result
        finally:
            entry["latency_ms"] = round((perf_counter() - start) * 1000, 2)
            self.trace["calls"].append(entry)
