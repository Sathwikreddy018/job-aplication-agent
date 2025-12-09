// src/components/jobs/JobList.jsx

import React from 'react';
import JobCard from './JobCard';

export function JobList({
  jobs,
  scores,
  onScore,
  selectedJobForOptimization,
  onSelectForOptimization,
}) {
  if (!jobs || jobs.length === 0) {
    return (
      <p className="text-xs text-gray-600">
        No jobs found. Try a different role or location.
      </p>
    );
  }

  const selectedId =
    selectedJobForOptimization &&
    (selectedJobForOptimization.id || selectedJobForOptimization.external_id);

  return (
    <div className="space-y-3">
      {jobs.map((job) => {
        const jobId = job.id || job.external_id || job.url;
        const score = jobId ? scores[jobId] : undefined;
        const isSelected = selectedId && jobId === selectedId;

        return (
          <JobCard
            key={jobId}
            job={job}
            score={score}
            isSelectedForOptimization={!!isSelected}
            onScore={() => onScore(job)}
            onSelectForOptimization={() => onSelectForOptimization(job)}
          />
        );
      })}
    </div>
  );
}
