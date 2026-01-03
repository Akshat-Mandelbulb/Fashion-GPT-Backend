import orjson

from models.streaming_model import StreamingModel


def send_sse_event(streaming_data: StreamingModel):
    json_str = orjson.dumps(
        {"type": streaming_data.type, "data": streaming_data.data}
    ).decode("utf-8")
    return f"data: {json_str}\n\n"
