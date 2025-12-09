# app/services/job_fetcher.py

import httpx
from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime
import asyncio
from loguru import logger

from app.models.schemas import JobListing, JobSearchParams, JobSource
from app.config import get_settings

settings = get_settings()


class BaseJobFetcher(ABC):
    """Abstract base class for job API integrations"""

    @abstractmethod
    async def search(self, params: JobSearchParams) -> List[JobListing]:
        ...

    @abstractmethod
    def get_source_name(self) -> str:
        ...


class RemoteOKFetcher(BaseJobFetcher):
    BASE_URL = "https://remoteok.com/api"

    def get_source_name(self) -> str:
        return JobSource.REMOTEOK.value

    async def search(self, params: JobSearchParams) -> List[JobListing]:
        jobs: List[JobListing] = []

        url = self.BASE_URL
        if params.keywords:
            primary_keyword = params.keywords[0].lower().replace(" ", "-")
            url = f"{self.BASE_URL}?tag={primary_keyword}"

        logger.info(f"[RemoteOK] URL: {url}")

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    url,
                    headers={"User-Agent": "JobApplicationAgent/1.0"},
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()

                job_data = data[1:] if len(data) > 1 else []

                for item in job_data[: params.limit]:
                    if params.role_titles:
                        title_match = any(
                            role.lower() in (item.get("position", "") or "").lower()
                            for role in params.role_titles
                        )
                        if not title_match:
                            continue

                    jobs.append(
                        JobListing(
                            external_id=str(item.get("id", "")),
                            source=self.get_source_name(),
                            title=item.get("position", "") or "",
                            company=item.get("company", "") or "",
                            location=item.get("location", "") or "Remote",
                            description=item.get("description", "") or "",
                            url=item.get("url", "") or "",
                            salary_min=self._parse_salary(item.get("salary_min")),
                            salary_max=self._parse_salary(item.get("salary_max")),
                            tags=item.get("tags", []) or [],
                            posted_at=self._parse_date(item.get("date")),
                            raw_data=item,
                        )
                    )

            except httpx.HTTPError as e:
                logger.error(f"RemoteOK API error: {e}")

        logger.info(f"[RemoteOK] Returned {len(jobs)} jobs before aggregator filter")
        return jobs

    def _parse_salary(self, value) -> Optional[int]:
        if value:
            try:
                return int(value)
            except (ValueError, TypeError):
                pass
        return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        if date_str:
            try:
                return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            except ValueError:
                pass
        return None


class TheMuseFetcher(BaseJobFetcher):
    BASE_URL = "https://www.themuse.com/api/public/jobs"

    def get_source_name(self) -> str:
        return JobSource.THEMUSE.value

    async def search(self, params: JobSearchParams) -> List[JobListing]:
        jobs: List[JobListing] = []

        query_params = {
            "page": 1,
            "descending": "true",
        }

        if params.role_titles:
            category_map = {
                "engineer": "Engineering",
                "data": "Data Science",
                "ml": "Data Science",
                "machine learning": "Data Science",
                "software": "Engineering",
                "product": "Product",
                "design": "Design",
            }
            for role in params.role_titles:
                for key, category in category_map.items():
                    if key in role.lower():
                        query_params["category"] = category
                        break

        if params.locations:
            query_params["location"] = params.locations[0]

        logger.info(f"[TheMuse] Params: {query_params}")

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    self.BASE_URL,
                    params=query_params,
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()

                for item in data.get("results", [])[: params.limit]:
                    locations = item.get("locations", [])
                    location_str = locations[0].get("name", "") if locations else ""

                    jobs.append(
                        JobListing(
                            external_id=str(item.get("id", "")),
                            source=self.get_source_name(),
                            title=item.get("name", "") or "",
                            company=item.get("company", {}).get("name", "") or "",
                            location=location_str or "",
                            description=item.get("contents", "") or "",
                            url=item.get("refs", {}).get("landing_page", "") or "",
                            tags=[
                                c.get("name", "")
                                for c in (item.get("categories") or [])
                                if c.get("name")
                            ],
                            posted_at=self._parse_date(
                                item.get("publication_date")
                            ),
                            raw_data=item,
                        )
                    )

            except httpx.HTTPError as e:
                logger.error(f"The Muse API error: {e}")

        logger.info(f"[TheMuse] Returned {len(jobs)} jobs before aggregator filter")
        return jobs

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        if date_str:
            try:
                return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            except ValueError:
                pass
        return None


class AdzunaFetcher(BaseJobFetcher):
    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    def get_source_name(self) -> str:
        return JobSource.ADZUNA.value

    async def search(self, params: JobSearchParams) -> List[JobListing]:
        jobs: List[JobListing] = []

        country = params.country or "us"
        url = f"{self.BASE_URL}/{country}/search/1"

        query_params = {
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key,
            "results_per_page": min(params.limit, 50),
            "content-type": "application/json",
        }

        what_parts: List[str] = []
        if params.role_titles:
            what_parts.extend(params.role_titles)
        if params.keywords:
            what_parts.extend(params.keywords)

        if what_parts:
            query_params["what"] = " ".join(what_parts)

        if params.locations:
            query_params["where"] = params.locations[0]

        if params.min_salary:
            query_params["salary_min"] = params.min_salary
        if params.max_salary:
            query_params["salary_max"] = params.max_salary

        logger.info(f"[Adzuna] URL: {url} | Params: {query_params}")

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    url,
                    params=query_params,
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()

                for item in data.get("results", []):
                    jobs.append(
                        JobListing(
                            external_id=str(item.get("id", "")),
                            source=self.get_source_name(),
                            title=item.get("title", "") or "",
                            company=item.get("company", {}).get("display_name", "") or "",
                            location=item.get("location", {}).get("display_name", "") or "",
                            description=item.get("description", "") or "",
                            url=item.get("redirect_url", "") or "",
                            salary_min=item.get("salary_min"),
                            salary_max=item.get("salary_max"),
                            tags=(
                                item.get("category", {})
                                .get("tag", "")
                                .split(",")
                                if item.get("category")
                                else []
                            ),
                            posted_at=self._parse_date(item.get("created")),
                            raw_data=item,
                        )
                    )

            except httpx.HTTPError as e:
                logger.error(f"Adzuna API error: {e}")

        logger.info(f"[Adzuna] Returned {len(jobs)} jobs before aggregator filter")
        return jobs

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        if date_str:
            try:
                return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            except ValueError:
                pass
        return None


def _job_matches_keywords(job: JobListing, keywords: List[str]) -> bool:
    """Return True if job text contains at least one keyword."""
    if not keywords:
        return True

    text_parts = [
        job.title or "",
        job.company or "",
        job.location or "",
        job.description or "",
        " ".join(job.tags or []),
    ]
    haystack = " ".join(text_parts).lower()

    for kw in keywords:
        if kw and kw.lower() in haystack:
            return True
    return False


class JobAggregator:
    def __init__(self):
        self.fetchers: List[BaseJobFetcher] = [
            RemoteOKFetcher(),
            TheMuseFetcher(),
        ]

        if settings.adzuna_app_id and settings.adzuna_app_key:
            self.fetchers.append(AdzunaFetcher())

    async def search_all(
        self,
        params: JobSearchParams,
        sources: Optional[List[str]] = None,
    ) -> List[JobListing]:
        """
        Search all configured job sources in parallel.
        `sources` is a list of string ids (e.g. ["remoteok", "themuse"]).
        """
        logger.info(f"[Aggregator] Incoming params: {params}")

        selected: Optional[set] = None

        if sources:
            selected = set(sources)
        elif params.sources:
            selected = {s.value for s in params.sources}

        fetchers_to_use = self.fetchers
        if selected:
            fetchers_to_use = [
                f for f in self.fetchers if f.get_source_name() in selected
            ]

        tasks = [fetcher.search(params) for fetcher in fetchers_to_use]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs: List[JobListing] = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Fetcher error: {result}")
                continue
            all_jobs.extend(result)

        logger.info(f"[Aggregator] Jobs before keyword filter: {len(all_jobs)}")

        if params.keywords:
            all_jobs = [
                job for job in all_jobs
                if _job_matches_keywords(job, params.keywords)
            ]
            logger.info(
                f"[Aggregator] Jobs after keyword filter ({params.keywords}): "
                f"{len(all_jobs)}"
            )

        if params.excluded_companies:
            excluded_lower = {c.lower() for c in params.excluded_companies}
            all_jobs = [
                job for job in all_jobs
                if (job.company or "").lower() not in excluded_lower
            ]

        seen = set()
        unique_jobs: List[JobListing] = []
        for job in all_jobs:
            key = f"{(job.title or '').lower()}|{(job.company or '').lower()}"
            if key not in seen:
                seen.add(key)
                unique_jobs.append(job)

        unique_jobs.sort(
            key=lambda j: j.posted_at or datetime.min,
            reverse=True,
        )

        final_jobs = unique_jobs[: params.limit]
        logger.info(f"[Aggregator] Returning {len(final_jobs)} jobs")
        return final_jobs
