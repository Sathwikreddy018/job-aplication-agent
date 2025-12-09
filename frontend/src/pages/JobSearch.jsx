// src/pages/JobSearch.jsx

import React, { useState } from "react";
import JobFilters from "../components/jobs/JobFilters";
import { JobList } from "../components/jobs/JobList";
import ATSScoreCard from "../components/resume/ATSScoreCard";
import Loading from "../components/common/Loading";
import { api } from "../services/api";
import { useAppContext } from "../context/AppContext";

export default function JobSearchPage() {
  const {
    user,
    isAuthed,
    selectedResume,
    selectedJob,
    setSelectedJob,
  } = useAppContext();

  const resumeId = selectedResume;
  const currentUserId = user?.id;

  const [jobs, setJobs] = useState([]);
  const [scores, setScores] = useState({});
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState(null);
  const [lastScore, setLastScore] = useState(null);
  const [scoringStatus, setScoringStatus] = useState(null);
  const [selectedJobForOptimization, setSelectedJobForOptimization] =
    useState(selectedJob || null);

  if (!isAuthed) {
    return (
      <p className="text-xs text-gray-600">
        Please sign in on the Dashboard first.
      </p>
    );
  }

  // Called by JobFilters with `params` built from the form
  async function handleSearch(params) {
    if (!currentUserId) {
      setSearchError("Authentication required. Please refresh or sign in.");
      return;
    }

    setSearchError(null);
    setJobs([]);
    setScores({});
    setLastScore(null);
    setSearchLoading(true);

    try {
      const body = {
        role_titles: params.role_titles || [],
        keywords: params.keywords || [],
        locations: params.locations || [],
        remote_only: !!params.remote_only,
        min_salary: params.min_salary ?? null,
        max_salary: params.max_salary ?? null,
        experience_level: params.experience_level || null,
        sources: params.sources || [],
        excluded_companies: params.excluded_companies || [],
        limit: params.limit || 50,
        country: params.country || "us",
      };

      const data = await api.searchJobs(currentUserId, body, {
        saveResults: true,
      });
      setJobs(data.jobs || []);
    } catch (err) {
      setSearchError(err.message || "Search failed");
    } finally {
      setSearchLoading(false);
    }
  }

  async function handleQuickScore(job) {
    if (!currentUserId) {
      setScoringStatus("Authentication required to score.");
      return;
    }

    if (!resumeId) {
      setScoringStatus("Upload a resume first (Resume tab).");
      return;
    }

    setScoringStatus("Scoring...");

    try {
      let data;

      if (job.id) {
        // Job already in DB: use job.id
        data = await api.quickScore(currentUserId, resumeId, job.id);
        setScores((prev) => ({ ...prev, [job.id]: data.total_score }));
      } else {
        // External search result: score based on description/title text
        const desc = job.description || job.title || "";
        data = await api.quickScore(
          currentUserId,
          resumeId,
          undefined,
          desc,
          job.title || "Target Position"
        );
        const key =
          job.external_id ||
          job.title ||
          Math.random().toString(36).slice(2, 9);
        setScores((prev) => ({ ...prev, [key]: data.total_score }));
      }

      setLastScore(data.total_score);
      setScoringStatus(null);
    } catch (err) {
      setScoringStatus(err.message || "Scoring failed");
    }
  }

  async function handleSelectForOptimization(job) {
    setSelectedJobForOptimization(job);

    if (!currentUserId) {
      setSelectedJob(job);
      return;
    }

    if (!job.id && job.external_id && job.source) {
      try {
        const saveResult = await api.saveJob(currentUserId, job);
        const savedJob = { ...job, id: saveResult.job_id };
        setSelectedJob(savedJob);
        setSelectedJobForOptimization(savedJob);
      } catch {
        setSelectedJob(job);
      }
    } else {
      setSelectedJob(job);
    }
  }

  return (
    <div className="space-y-4">
      <JobFilters onSearch={handleSearch} loading={searchLoading} />

      {searchLoading && <Loading text="Searching jobs..." />}
      {searchError && (
        <p className="text-xs text-red-600">{searchError}</p>
      )}
      {scoringStatus && (
        <p className="text-xs text-gray-600">{scoringStatus}</p>
      )}

      <JobList
        jobs={jobs}
        scores={scores}
        onScore={handleQuickScore}
        selectedJobForOptimization={selectedJobForOptimization}
        onSelectForOptimization={handleSelectForOptimization}
      />

      {selectedJobForOptimization && (
        <div className="border p-3 rounded-md text-xs text-gray-700">
          <p className="font-medium mb-1">Selected for optimization:</p>
          <p>
            <strong>{selectedJobForOptimization.title}</strong> at{" "}
            {selectedJobForOptimization.company}
          </p>
        </div>
      )}

      {lastScore != null && <ATSScoreCard score={lastScore} />}
    </div>
  );
}
