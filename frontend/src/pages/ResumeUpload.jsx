// src/pages/ResumeUpload.jsx (COMPLETE FIX)

import { useState } from 'react';
import { useAppContext } from '@/context/AppContext'; // <-- Must be imported here
import { ResumeUploader } from '@/components/resume/ResumeUploader';
import { ResumeList } from '@/components/resume/ResumeList';
import { ResumePreview } from '@/components/resume/ResumePreview';
import { ATSScoreCard } from '@/components/resume/ATSScoreCard';

export function ResumeUpload() {
  // CRITICAL FIX 1: Retrieve both the user object and state variables
  const { user, selectedResume, setSelectedResume } = useAppContext();
  
  // CRITICAL FIX 2: Safely extract the UUID string
  const currentUserId = user?.id; 

  const [refreshTrigger, setRefreshTrigger] = useState(0);

  const handleUploadSuccess = (result) => {
    setRefreshTrigger((prev) => prev + 1);
    if (result?.id) {
      setSelectedResume(result.id);
    }
  };

  const handleSelectResume = (resumeId) => {
    setSelectedResume(resumeId);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Resume Management</h1>
        <p className="text-muted-foreground mt-1">
          Upload, preview, and analyze your resumes
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column */}
        <div className="space-y-6">
          <ResumeUploader onUploadSuccess={handleUploadSuccess} />
          
          {/* CRITICAL FIX 3: Pass userId to ResumeList */}
          <ResumeList
            userId={currentUserId} // <-- ADDED THIS PROP
            selectedId={selectedResume}
            onSelect={handleSelectResume}
            refreshTrigger={refreshTrigger}
          />
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          {/* CRITICAL FIX 4: Pass userId to ResumePreview */}
          <ResumePreview 
            userId={currentUserId} // <-- ADDED THIS PROP
            resumeId={selectedResume} 
          />
          {/* CRITICAL FIX 5: Pass userId to ATSScoreCard */}
          <ATSScoreCard 
            userId={currentUserId} // <-- ADDED THIS PROP
            resumeId={selectedResume} 
          />
        </div>
      </div>
    </div>
  );
}