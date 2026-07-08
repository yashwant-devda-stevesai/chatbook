from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional


class BookSchema(BaseModel):
    uuid: str
    id: int
    name: str
    author_name: str
    image: Optional[HttpUrl]
    pdf: Optional[HttpUrl]



class BookListResponse(BaseModel):
    books: List[BookSchema]


class SubscribedBooksResponse(BaseModel):
    subscribed_books: List[BookSchema]