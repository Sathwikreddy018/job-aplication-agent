// frontend/src/pages/Optimize.jsx

import { useState } from 'react';
import { useAppContext } from '@/context/AppContext';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Textarea } from '@/components/common/Input';
import { Loading } from '@/components/common/Loading';
import { Modal } from '@/components/common/Modal';
import { useToast } from '@/components/common/Toast';
import { 
  optimizeResume, 
  quickScore, 
  generateCoverLetter, 
  rewriteBullet 
} from '@/services/api';

export function Optimize() {
  const { selectedResume, selectedJob } = useAppContext();

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [coverLetter, setCoverLetter] = useState(null);
  const [showCoverLetter, setShowCoverLetter] = useState(false);
  const [bulletText, setBulletText] = useState('');
  const [rewrittenBullet, setRewrittenBullet] = useState('');
  const toast = useToast();

  const canOptimize = !!selectedResume && !!selectedJob;

  const handleQuickScore = async () => {
    if (!canOptimize) return;
    setLoading(true);
    try {
      const desc =
        selectedJob.description ||
        selectedJob.title ||
        '';

      const data = await quickScore({
        resume_id: selectedResume,
        // IMPORTANT: use job_description instead of job_id, because search results
        // don't have a DB id
        job_description: desc,
        job_title: selectedJob.title || 'Target Position',
      });

      setResult(data);
    } catch (error) {
      toast.error(error.message || 'Failed to score');
    } finally {
      setLoading(false);
    }
  };

  const handleOptimize = async () => {
    if (!canOptimize) return;
    setLoading(true);
    try {
      // Full optimize uses the main /optimize endpoint via our wrapper
      const data = await optimizeResume({
        resume_id: selectedResume,
        job_id: selectedJob.id, // if you later wire jobs from DB, this will start working
      });
      setResult(data);
      toast.success('Resume optimized!');
    } catch (error) {
      toast.error(error.message || 'Failed to optimize');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateCoverLetter = async () => {
    if (!canOptimize) return;
    setLoading(true);
    try {
      const data = await generateCoverLetter({
        resume_id: selectedResume,
        job_id: selectedJob.id,
      });
      setCoverLetter(data.cover_letter || data.content || data);
      setShowCoverLetter(true);
    } catch (error) {
      toast.error(error.message || 'Failed to generate cover letter');
    } finally {
      setLoading(false);
    }
  };

  const handleRewriteBullet = async () => {
    if (!bulletText.trim()) {
      toast.error('Enter a bullet point to rewrite');
      return;
    }
    setLoading(true);
    try {
      const data = await rewriteBullet({
        bullet: bulletText,
        job_keywords: selectedJob?.tags || [],
      });
      setRewrittenBullet(data.rewritten || data.bullet || data);
      toast.success('Bullet rewritten!');
    } catch (error) {
      toast.error(error.message || 'Failed to rewrite');
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    toast.success('Copied to clipboard!');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Optimize Resume</h1>
        <p className="text-muted-foreground mt-1">
          Tailor your resume for specific job opportunities
        </p>
      </div>

      {/* Context Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-xl bg-primary/10 flex items-center justify-center flex-shrink-0">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-primary">
                  <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" />
                  <path d="M14 2v4a2 2 0 0 0 2 2h4" />
                </svg>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Selected Resume</p>
                {selectedResume ? (
                  <p className="font-semibold text-foreground">Resume #{selectedResume}</p>
                ) : (
                  <p className="text-sm text-destructive">No resume selected</p>
                )}
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="pt-6">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-xl bg-accent/10 flex items-center justify-center flex-shrink-0">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-accent">
                  <path d="M12 12h.01M16 6V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" />
                  <rect width="20" height="14" x="2" y="6" rx="2" />
                </svg>
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-sm text-muted-foreground">Target Job</p>
                {selectedJob ? (
                  <>
                    <p className="font-semibold text-foreground truncate">{selectedJob.title}</p>
                    <p className="text-sm text-muted-foreground truncate">{selectedJob.company}</p>
                  </>
                ) : (
                  <p className="text-sm text-destructive">No job selected</p>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {!canOptimize && (
        <Card className="border-warning/50 bg-warning/5">
          <CardContent className="pt-6">
            <p className="text-sm text-warning">
              Please select both a resume and a target job to use the optimization features.
              Go to the Resume page to select a resume, and the Jobs page to select a target job.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Optimization Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Resume Optimization</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <Button onClick={handleQuickScore} disabled={!canOptimize || loading}>
                Quick Score
              </Button>
              <Button onClick={handleOptimize} disabled={!canOptimize || loading} variant="secondary">
                Full Optimize
              </Button>
              <Button onClick={handleGenerateCoverLetter} disabled={!canOptimize || loading} variant="outline">
                Generate Cover Letter
              </Button>
            </div>

            {loading && <Loading text="Processing..." />}

            {result && (
              <div className="space-y-4 pt-4 border-t border-border animate-slide-up">
                {/* Scores */}
                <div className="grid grid-cols-2 gap-4">
                  {result.original_score !== undefined && (
                    <div className="text-center p-4 rounded-lg bg-muted">
                      <div className="text-2xl font-bold text-muted-foreground">{result.original_score}%</div>
                      <p className="text-xs text-muted-foreground">Original</p>
                    </div>
                  )}
                  {(result.optimized_score !== undefined || result.score !== undefined) && (
                    <div className="text-center p-4 rounded-lg bg-success/10">
                      <div className="text-2xl font-bold text-success">
                        {result.optimized_score || result.score}%
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {result.optimized_score ? 'Optimized' : 'Score'}
                      </p>
                    </div>
                  )}
                </div>

                {/* Changes */}
                {result.optimized_content?.changes_made?.length > 0 && (
                  <div>
                    <h4 className="text-sm font-medium text-foreground mb-2">Changes Made</h4>
                    <ul className="space-y-1">
                      {result.optimized_content.changes_made.map((change, idx) => (
                        <li key={idx} className="text-sm text-muted-foreground flex">
                          <span className="text-success mr-2">✓</span>
                          {change}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Download */}
                {result.pdf_url && (
                  <Button
                    variant="outline"
                    onClick={() => window.open(result.pdf_url, '_blank')}
                  >
                    Download Optimized PDF
                  </Button>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Bullet Rewriter */}
        <Card>
          <CardHeader>
            <CardTitle>Bullet Point Rewriter</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea
              label="Original Bullet Point"
              value={bulletText}
              onChange={(e) => setBulletText(e.target.value)}
              placeholder="Paste a bullet point from your resume to improve it."
              rows={3}
            />
            <Button onClick={handleRewriteBullet} disabled={loading || !bulletText.trim()}>
              Rewrite Bullet
            </Button>

            {rewrittenBullet && (
              <div className="p-4 rounded-lg bg-success/5 border border-success/20 animate-slide-up">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-medium text-muted-foreground mb-1">Improved Bullet</p>
                    <p className="text-sm text-foreground">{rewrittenBullet}</p>
                  </div>
                  <Button
                    size="xs"
                    variant="ghost"
                    onClick={() => copyToClipboard(rewrittenBullet)}
                  >
                    Copy
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Cover letter modal */}
      {showCoverLetter && coverLetter && (
        <Modal
          isOpen={showCoverLetter}
          onClose={() => setShowCoverLetter(false)}
          title="Generated Cover Letter"
        >
          <div className="space-y-4">
            <pre className="whitespace-pre-wrap text-sm text-foreground bg-muted p-4 rounded-lg max-h-[60vh] overflow-auto">
              {coverLetter}
            </pre>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => copyToClipboard(coverLetter)}
              >
                Copy
              </Button>
              <Button onClick={() => setShowCoverLetter(false)}>Close</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

export default Optimize;
