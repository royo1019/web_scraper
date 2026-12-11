from pydantic import BaseModel, Field


class SummarizeRequest(BaseModel):
    url: str = Field(max_length=2048)


class PageSummary(BaseModel):
    """The structured output Claude must return."""

    title: str = Field(description="A concise, descriptive title for the page.")
    tldr: str = Field(description="One or two sentences summarizing the page.")
    key_points: list[str] = Field(
        description="3 to 5 key points for normal pages; fewer (or none) for very short pages."
    )


class SummaryMeta(BaseModel):
    page_title: str
    word_count: int
    truncated: bool
    model: str


class SummarizeResponse(BaseModel):
    url: str
    final_url: str
    summary: PageSummary
    meta: SummaryMeta
