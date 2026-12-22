import asyncio

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.services.commerce import STAGES, list_orders

router = APIRouter()


@router.get("/api/orders/events")
async def order_events():
    """Send the initial history and status changes until all orders are final."""
    async def stream():
        previous = None
        while True:
            # Release the database connection between checks. Other MCP clients
            # can cancel an order while this browser is watching it.
            history = await run_in_threadpool(list_orders)
            states = [(order.order_id, order.status) for order in history.orders]
            if states != previous:
                yield f"data: {history.model_dump_json()}\n\n"
                previous = states
            else:
                yield ": keep-alive\n\n"
            active = [order for order in history.orders if order.status not in ("CANCELLED", "DELIVERED")]
            if not active:
                return
            # Wake at the next simulated stage or check for cancellations in 5s.
            next_stage = min(order.placed_at + offset - history.server_time
                             for order in active for offset, _ in STAGES
                             if order.placed_at + offset > history.server_time)
            await asyncio.sleep(max(0.1, min(5, next_stage.total_seconds())))

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
