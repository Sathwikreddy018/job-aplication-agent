// src/components/jobs/JobCard.jsx

import React from "react";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";

export default function JobCard({
  job,
  score,
  isSelectedForOptimization,
  onScore,
  onSelectForOptimization,
}) {
  return (
    <Card>
      <CardContent className="space-y-2">
        <div className="flex justify-between items-start">
          <div>
            <h3 className="font-semibold text-sm text-foreground">
              {job.title}
            </h3>
            <p className="text-xs text-gray-600">
              {job.company} • {job.location || "Location not specified"}
            </p>
          </div>
          {score != null && (
            <span className="text-xs px-2 py-1 rounded-full bg-gray-100">
              ATS score: {score.toFixed(1)}
            </span>
          )}
        </div>

        <p className="text-xs text-gray-700 line-clamp-3">
          {job.description || "No description available."}
        </p>

        <div className="flex justify-between items-center pt-2">
          <div className="space-x-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onScore}
            >
              Quick Score
            </Button>

            {!isSelectedForOptimization ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={onSelectForOptimization}
              >
                Use as target job
              </Button>
            ) : (
              <span className="text-xs text-green-700 font-medium">
                Selected as target
              </span>
            )}
          </div>

          {job.url && (
            <a
              href={job.url}
              target="_blank"
              rel="noreferrer"
              className="text-xs text-blue-600 underline"
            >
              View job
            </a>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
