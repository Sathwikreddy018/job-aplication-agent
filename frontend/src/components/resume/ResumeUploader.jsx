import { useState, useRef } from 'react';
import { Button } from '@/components/common/Button';
import { Card } from '@/components/common/Card';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { uploadResume } from '@/services/api';
import { classNames } from '@/utils/helpers';
// 1. ADD: Import the AppContext hook
import { useAppContext } from '@/context/AppContext'; 

export function ResumeUploader({ onUploadSuccess }) {
  const { user } = useAppContext(); // 2. GET: Retrieve user object (assuming it has the 'id' field)
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);
  const toast = useToast();

  // CRITICAL: Get the user ID (UUID string)
  const currentUserId = user?.id;

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) await handleFile(file);
  };

  const handleFileSelect = async (e) => {
    const file = e.target.files?.[0];
    if (file) await handleFile(file);
  };

  const handleFile = async (file) => {
    const validTypes = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'];
    if (!validTypes.includes(file.type)) {
      toast.error('Please upload a PDF or DOCX file');
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      toast.error('File size must be less than 10MB');
      return;
    }
    
    // Safety check for user ID (addressing 422/500 errors)
    if (!currentUserId) {
        toast.error('Authentication error: Cannot upload resume without a User ID.');
        console.error("Attempted resume upload without a User ID.");
        return;
    }

    setIsUploading(true);
    try {
      // 3. FIX: Pass currentUserId (UUID string) as the first argument
      const result = await uploadResume(currentUserId, file); 
      
      toast.success('Resume uploaded successfully!');
      onUploadSuccess?.(result);
    } catch (error) {
      // The 422 error is now likely to be a 401 or 500 error if the user ID is invalid/missing
      toast.error(error.message || 'Failed to upload resume');
    } finally {
      setIsUploading(false);
      // Reset file input value to allow uploading the same file again
      if (fileInputRef.current) {
        fileInputRef.current.value = null;
      }
    }
  };

  return (
    <Card
      className={classNames(
        'relative overflow-hidden transition-all duration-300',
        isDragging && 'ring-2 ring-primary ring-offset-2'
      )}
    >
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className="p-8"
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx"
          onChange={handleFileSelect}
          className="hidden"
        />

        <div className="flex flex-col items-center text-center">
          <div className="h-16 w-16 rounded-full bg-primary/10 flex items-center justify-center mb-4">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="28"
              height="28"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-primary"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" x2="12" y1="3" y2="15" />
            </svg>
          </div>

          <h3 className="text-lg font-semibold text-foreground mb-2">
            Upload Your Resume
          </h3>
          <p className="text-sm text-muted-foreground mb-4">
            Drag and drop your resume here, or click to browse
          </p>
          <p className="text-xs text-muted-foreground mb-6">
            Supports PDF and DOCX (max 10MB)
          </p>

          {isUploading ? (
            <Loading text="Uploading and parsing resume..." />
          ) : (
            <Button onClick={() => fileInputRef.current?.click()} disabled={!currentUserId}>
              {currentUserId ? "Choose File" : "Logging in..."}
            </Button>
          )}
        </div>

        {isDragging && (
          <div className="absolute inset-0 bg-primary/5 flex items-center justify-center">
            <p className="text-primary font-medium">Drop your resume here</p>
          </div>
        )}
      </div>
    </Card>
  );
}