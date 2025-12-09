import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { listResumes, deleteResume } from '@/services/api';
import { formatDateRelative, classNames } from '@/utils/helpers';

// 1. ACCEPT: Add userId to the destructured props
export function ResumeList({ userId, selectedId, onSelect, refreshTrigger }) { 
  const [resumes, setResumes] = useState([]);
  const [loading, setLoading] = useState(true);
  const toast = useToast();

  useEffect(() => {
    // 2. DEPENDENCY: Rerun loadResumes when userId or refreshTrigger changes
    loadResumes();
  }, [userId, refreshTrigger]); 

  const loadResumes = async () => {
    // CRITICAL FIX: If userId is missing, stop the request and show a safe state
    if (!userId) {
      setResumes([]);
      setLoading(false);
      return; 
    }
    
    setLoading(true);
    try {
      // 3. FIX: Pass the userId to the listResumes API function
      const data = await listResumes(userId); 
      setResumes(data.resumes || data || []);
    } catch (error) {
      // Check if error is due to missing user (though fixed above, good practice)
      if (error.message.includes("uuid")) {
          toast.error('Authentication Error: Cannot load resumes without User ID.');
      } else {
          toast.error('Failed to load resumes');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this resume?')) return;

    // CRITICAL CHECK: Check for userId before deleting
    if (!userId) {
        toast.error('Authentication Error: Cannot delete resume without a User ID.');
        return;
    }

    try {
      // 4. FIX: Pass the userId as the first argument to deleteResume
      await deleteResume(userId, id); 
      toast.success('Resume deleted');
      loadResumes();
      if (selectedId === id) onSelect(null);
    } catch (error) {
      toast.error('Failed to delete resume');
    }
  };

  if (loading) {
    return (
      <Card>
        <CardContent className="py-8">
          <Loading text="Loading resumes..." />
        </CardContent>
      </Card>
    );
  }
  
  // Display a message if no user ID is present (e.g., waiting for login)
  if (!userId) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-muted-foreground">
          Waiting for user authentication...
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your Resumes</CardTitle>
      </CardHeader>
      <CardContent>
        {resumes.length === 0 ? (
          <p className="text-sm text-muted-foreground text-center py-4">
            No resumes uploaded yet
          </p>
        ) : (
          <div className="space-y-2">
            {resumes.map((resume) => (
              <div
                key={resume.id}
                onClick={() => onSelect(resume.id)}
                className={classNames(
                  'flex items-center justify-between p-3 rounded-lg cursor-pointer transition-colors',
                  selectedId === resume.id
                    ? 'bg-primary/10 border border-primary/20'
                    : 'hover:bg-muted border border-transparent'
                )}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      className="text-primary"
                    >
                      <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" />
                      <path d="M14 2v4a2 2 0 0 0 2 2h4" />
                    </svg>
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground truncate">
                      {resume.contact?.name || resume.filename || 'Untitled Resume'}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {formatDateRelative(resume.created_at)}
                    </p>
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={(e) => handleDelete(e, resume.id)}
                  className="text-muted-foreground hover:text-destructive flex-shrink-0"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                  </svg>
                </Button>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}