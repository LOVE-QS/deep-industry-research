"""All data models flowing between pipeline stages."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    fetched_content: Optional[str] = None
    relevance_score: float = 0.0


@dataclass
class MarketMetrics:
    market_size_current: Optional[str] = None
    market_size_forecast: Optional[str] = None
    cagr: Optional[str] = None
    year_current: Optional[int] = None
    year_forecast: Optional[int] = None
    source: Optional[str] = None


@dataclass
class Competitor:
    name: str
    market_share: Optional[str] = None
    strengths: list = field(default_factory=list)
    weaknesses: list = field(default_factory=list)
    recent_developments: list = field(default_factory=list)


@dataclass
class Trend:
    name: str
    description: str
    impact_level: str = "medium"
    timeframe: str = "medium-term"
    sources: list = field(default_factory=list)


@dataclass
class RiskOpportunity:
    category: str = "risk"
    name: str = ""
    description: str = ""
    likelihood: str = "medium"
    impact: str = "medium"
    mitigation_strategy: Optional[str] = None


@dataclass
class ResearchData:
    topic: str
    search_results: list = field(default_factory=list)
    raw_synthesis: str = ""
    sources_cited: list = field(default_factory=list)
    research_queries_used: list = field(default_factory=list)
    timestamp: str = ""
    is_llm_only: bool = False


@dataclass
class AnalysisResult:
    topic: str
    market_metrics: Optional[MarketMetrics] = None
    competitors: list = field(default_factory=list)
    trends: list = field(default_factory=list)
    risks_opportunities: list = field(default_factory=list)
    swot_summary: str = ""
    key_insights: list = field(default_factory=list)
    data_gaps: list = field(default_factory=list)


@dataclass
class ReportSection:
    heading: str
    level: int = 1
    content: str = ""
    subsections: list = field(default_factory=list)


@dataclass
class ReviewFeedback:
    section_heading: str
    issue_type: str = ""
    severity: str = "minor"
    description: str = ""
    suggestion: str = ""


@dataclass
class DraftReport:
    topic: str
    title: str = ""
    sections: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


@dataclass
class FinalReport:
    topic: str
    title: str = ""
    sections: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    review_history: list = field(default_factory=list)
    quality_score: float = 0.0


@dataclass
class PipelineContext:
    topic: str
    depth: str = "standard"
    config: Optional[object] = None
    research_data: Optional[ResearchData] = None
    analysis_result: Optional[AnalysisResult] = None
    draft_report: Optional[DraftReport] = None
    final_report: Optional[FinalReport] = None
    errors: list = field(default_factory=list)
    stage: str = "init"


@dataclass
class DepthPreset:
    search_queries: int = 6
    report_max_sections: int = 8
    review_rounds: int = 2


@dataclass
class LLMConfig:
    provider: str = "deepseek"
    model: str = "deepseek-chat"
    api_key_env: str = "DEEPSEEK_API_KEY"
    base_url: str = "https://api.deepseek.com"
    temperature: float = 0.3
    max_tokens: int = 8192
    request_timeout: int = 120
    resolved_api_key: str = ""


@dataclass
class SearchConfig:
    engine: str = "duckduckgo"
    serpapi_key_env: str = "SERPAPI_API_KEY"
    max_results_per_query: int = 5
    fetch_page_content: bool = True
    fetch_timeout: int = 15


@dataclass
class PipelineAgentsConfig:
    research: bool = True
    analysis: bool = True
    report_writer: bool = True
    review: bool = True


@dataclass
class PipelineConfig:
    agents: PipelineAgentsConfig = field(default_factory=PipelineAgentsConfig)
    parallel_searches: int = 3


@dataclass
class ReportConfig:
    output_dir: str = "./reports"
    formats: list = field(default_factory=lambda: ["markdown", "docx"])
    include_toc: bool = True
    include_sources: bool = True
    language: str = "zh-CN"


@dataclass
class LoggingConfig:
    level: str = "INFO"
    file: str = "research.log"
    format: str = "rich"


@dataclass
class Settings:
    llm: LLMConfig = field(default_factory=LLMConfig)
    search: SearchConfig = field(default_factory=SearchConfig)
    pipeline: PipelineConfig = field(default_factory=PipelineConfig)
    depth_preset: DepthPreset = field(default_factory=DepthPreset)
    report: ReportConfig = field(default_factory=ReportConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
