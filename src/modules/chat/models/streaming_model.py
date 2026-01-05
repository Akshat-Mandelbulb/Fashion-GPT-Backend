from dataclasses import dataclass
from typing import Generic, TypeAlias, TypeVar, Union

TName = TypeVar("TName", bound=str)
TData = TypeVar("TData")


@dataclass
class StreamingError:
    data: str
    type: str = "error"


@dataclass
class StreamingStatus:
    data: str
    type: str = "status"


@dataclass
class StreamingContent:
    data: str
    type: str = "content"


@dataclass
class StreamingCustom(Generic[TName, TData]):
    type: TName
    data: TData


StreamingModel: TypeAlias = Union[
    StreamingError, StreamingStatus, StreamingContent, StreamingCustom[TName, TData]
]
