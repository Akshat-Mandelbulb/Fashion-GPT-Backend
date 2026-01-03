import orjson

from models.streaming_model import StreamingModel
from utils.helpers import snake_to_camel, to_camel_case_dict


def send_sse_event(streaming_data: StreamingModel):
    json_str = orjson.dumps(
        {
            "type": snake_to_camel(streaming_data.type),
            "data": to_camel_case_dict(streaming_data.data),
        }
    ).decode("utf-8")
    return f"{json_str}\n\n"
