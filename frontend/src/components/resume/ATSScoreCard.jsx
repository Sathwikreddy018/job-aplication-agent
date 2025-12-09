// src/components/resume/ATSScoreCard.jsx

import { useState } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Textarea } from '@/components/common/Input';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { scoreResume } from '@/services/api';
import { classNames } from '@/utils/helpers';

function ScoreGauge({ label, score, max = 100 }) {
  const safeScore = typeof score === 'number' ? score : 0;
  const percentage = (safeScore / max) * 100;
  const color =
    percentage >= 80 ? 'bg-success' : percentage >= 60 ? 'bg-warning' : 'bg-destructive';

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-sm">
        <span className="text-muted-foreground">{label}</span>
        <span className="font-medium text-foreground">{safeScore.toFixed(1)}%</span>
      </div>
      <div className="h-2 bg-muted rounded-full overflow-hidden">
        <div
          className={classNames('h-full rounded-full transition-all duration-500', color)}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

export function ATSScoreCard({ userId, resumeId }) {
  const [jobDescription, setJobDescription] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const toast = useToast();

  const handleScore = async () => {
    if (!jobDescription.trim()) {
      toast.error('Please enter a job description');
      return;
    }

    if (!resumeId) {
      toast.error('Please select a resume first');
      return;
    }

    if (!userId) {
      toast.error('User not detected. Please log in again.');
      return;
    }

    setLoading(true);
    try {
      // NOTE: scoreResume expects (userId, resumeId, options)
      const data = await scoreResume(userId, resumeId, {
        job_id: undefined,
        job_description: jobDescription,
      });
      setResult(data);
    } catch (error) {
      toast.error(error.message || 'Failed to score resume');
    } finally {
      setLoading(false);
    }
  };

  // Safely unwrap score object (ATSScoreResponse → score: ATSScore)
  const scoreObj = result?.score || result || null;
  const overallScore =
    (scoreObj && typeof scoreObj.total_score === 'number' ? scoreObj.total_score : 0) || 0;
  const breakdown = scoreObj?.breakdown || {};
  const recommendations = scoreObj?.recommendations || [];
  const missingKeywords = scoreObj?.missing_keywords || [];
  const missingSkills = scoreObj?.missing_skills || [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>ATS Score Analysis</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <Textarea
          label="Job Description"
          value={jobDescription}
          onChange={(e) => setJobDescription(e.target.value)}
          placeholder="Paste the job description here to analyze how well your resume matches."
          rows={4}
        />

        <Button onClick={handleScore} disabled={loading || !resumeId || !userId} className="w-full">
          {loading ? <Loading size="sm" text="Analyzing." /> : 'Score Resume'}
        </Button>

        {scoreObj && (
          <div className="space-y-4 pt-4 border-t border-border animate-slide-up">
            {/* Overall Score */}
            <div className="text-center p-4 rounded-lg bg-primary/5">
              <div className="text-4xl font-bold text-primary">
                {overallScore.toFixed(1)}%
              </div>
              <p className="text-sm text-muted-foreground mt-1">Overall ATS Score</p>
            </div>

            {/* Score Breakdown */}
            {breakdown && (
              <div className="space-y-3">
                <h4 className="text-sm font-medium text-foreground">Score Breakdown</h4>
                {breakdown.keyword_match !== undefined && (
                  <ScoreGauge label="Keyword Match" score={breakdown.keyword_match} />
                )}
                {breakdown.semantic_similarity !== undefined && (
                  <ScoreGauge label="Semantic Match" score={breakdown.semantic_similarity} />
                )}
                {breakdown.skills_match !== undefined && (
                  <ScoreGauge label="Skills Match" score={breakdown.skills_match} />
                )}
                {breakdown.experience_relevance !== undefined && (
                  <ScoreGauge label="Experience Relevance" score={breakdown.experience_relevance} />
                )}
                {breakdown.formatting_quality !== undefined && (
                  <ScoreGauge label="Formatting Quality" score={breakdown.formatting_quality} />
                )}
              </div>
            )}

            {/* Recommendations */}
            {recommendations.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-foreground">Recommendations</h4>
                <ul className="space-y-1">
                  {recommendations.map((suggestion, idx) => (
                    <li key={idx} className="text-sm text-muted-foreground flex">
                      <span className="text-primary mr-2">•</span>
                      {suggestion}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Missing Keywords */}
            {missingKeywords.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-foreground">Missing Keywords</h4>
                <div className="flex flex-wrap gap-1">
                  {missingKeywords.map((kw, idx) => (
                    <span
                      key={idx}
                      className="px-2 py-0.5 text-xs bg-destructive/10 text-destructive rounded"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
            </div>
            )}

            {/* Missing Skills */}
            {missingSkills.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-foreground">Missing Skills</h4>
                <div className="flex flex-wrap gap-1">
                  {missingSkills.map((sk, idx) => (
                    <span
                      key={idx}
                      className="px-2 py-0.5 text-xs bg-destructive/10 text-destructive rounded"
                    >
                      {sk}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default ATSScoreCard;
