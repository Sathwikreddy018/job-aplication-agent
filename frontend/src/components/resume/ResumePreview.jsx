// src/components/resume/ResumePreview.jsx

import { useState, useEffect } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Badge } from '@/components/common/Badge';
import { Loading } from '@/components/common/Loading';
import { useToast } from '@/components/common/Toast';
import { getResume, downloadResumePdf } from '@/services/api';
import { downloadBlob } from '@/utils/helpers';

// Normalize skills into a list of strings
const processResumeSkills = (skillsData) => {
  if (!skillsData) return [];

  if (Array.isArray(skillsData)) {
    return skillsData
      .map((s) => (typeof s === 'string' ? s : s?.name))
      .filter((name) => name && name.trim().length > 2);
  }

  if (typeof skillsData === 'string') {
    return skillsData
      .split(/[\n,•;]+/)
      .map((s) => s.trim())
      .filter((s) => s.length > 2)
      .slice(0, 50);
  }

  return [];
};

// Turn a free-text section (string/array) into a bullet array
const normalizeFreeTextSection = (value) => {
  if (!value) return [];
  if (Array.isArray(value)) {
    return value
      .map((v) => (typeof v === 'string' ? v : String(v)))
      .map((s) => s.trim())
      .filter((s) => s.length > 2);
  }
  if (typeof value !== 'string') return [];

  return value
    .split(/\n|•|-/)
    .map((s) => s.trim())
    .filter((s) => s.length > 2);
};

export function ResumePreview({ userId, resumeId }) {
  const [resume, setResume] = useState(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const toast = useToast();

  useEffect(() => {
    if (userId && resumeId) {
      loadResume();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId, resumeId]);

  const loadResume = async () => {
    setLoading(true);
    try {
      const data = await getResume(userId, resumeId);
      setResume(data);
    } catch (error) {
      toast.error('Failed to load resume details');
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const blob = await downloadResumePdf(userId, resumeId, 'modern');
      const filename = `${resume?.contact_info?.name || 'resume'}.pdf`;
      downloadBlob(blob, filename);
      toast.success('Resume downloaded!');
    } catch (error) {
      toast.error('Failed to download resume');
    } finally {
      setDownloading(false);
    }
  };

  // Guards
  if (!resumeId) {
    return (
      <Card className="h-full">
        <div className="flex flex-col items-center justify-center h-64 text-center p-6">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="48"
            height="48"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            className="text-muted-foreground mb-4"
          >
            <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" />
            <path d="M14 2v4a2 2 0 0 0 2 2h4" />
          </svg>
          <p className="text-muted-foreground">Select a resume to preview</p>
        </div>
      </Card>
    );
  }

  if (!userId) {
    return (
      <Card className="h-full">
        <div className="flex flex-col items-center justify-center h-64 text-center p-6 text-red-500">
          <p>Authentication Error: User data is missing. Please refresh or log in again.</p>
        </div>
      </Card>
    );
  }

  if (loading) {
    return (
      <Card className="h-full">
        <div className="flex items-center justify-center h-64">
          <Loading text="Loading resume." />
        </div>
      </Card>
    );
  }

  if (!resume) return null;

  // Shape from backend
  const parsedData = resume.parsed_data || resume;
  const contact = parsedData.contact_info || parsedData.contact || {};
  const sections = parsedData.sections || {};

  const summary = parsedData.summary || '';

  // Backend uses `experiences`
  const experience =
    parsedData.experiences ||
    parsedData.experience ||
    [];

  const education = parsedData.education || [];
  const skills = parsedData.skills;

  // Projects: structured list (from parser)
  const projects = Array.isArray(parsedData.projects) ? parsedData.projects : [];

  // Raw section texts for achievements / hobbies (from sections)
  const achievementsText =
    sections.achievements ||
    sections.achievements_and_awards ||
    sections['achievements & awards'] ||
    sections.awards ||
    sections.honours ||
    sections.honors ||
    '';

  const hobbiesText =
    sections.hobbies ||
    sections.interests ||
    sections.extracurriculars ||
    sections.activities ||
    '';

  const achievements = normalizeFreeTextSection(achievementsText);
  const hobbies = normalizeFreeTextSection(hobbiesText);

  const skillsToDisplay = processResumeSkills(skills);

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-border">
        <div className="flex items-start justify-between">
          <div>
            <CardTitle>{contact?.name || 'Resume'}</CardTitle>

            <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-sm text-muted-foreground">
              {contact?.email && (
                <a
                  href={`mailto:${contact.email}`}
                  className="hover:text-primary transition-colors"
                >
                  {contact.email}
                </a>
              )}
              {contact?.phone && <span>• {contact.phone}</span>}
              {contact?.location && <span>• {contact.location}</span>}

              {contact?.linkedin && (
                <a
                  href={`https://linkedin.com/in/${contact.linkedin
                    .replace('linkedin.com/in/', '')
                    .replace('in/', '')}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="hover:text-primary transition-colors"
                >
                  • LinkedIn
                </a>
              )}
              {contact?.github && (
                <a
                  href={`https://github.com/${contact.github.replace('github.com/', '')}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="hover:text-primary transition-colors"
                >
                  • GitHub
                </a>
              )}
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={handleDownload}
            disabled={downloading}
          >
            {downloading ? 'Downloading.' : 'Download PDF'}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-6 max-h-[600px] overflow-y-auto pt-6">
        {/* Summary */}
        {summary && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-2">Summary</h4>
            <p className="text-sm text-muted-foreground whitespace-pre-wrap">
              {summary}
            </p>
          </section>
        )}

        {/* Experience */}
        {experience?.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">Experience</h4>
            <div className="space-y-4">
              {experience.map((exp, idx) => (
                <div key={idx} className="border-l-2 border-primary/20 pl-4">
                  <div className="flex items-start justify-between">
                    <div>
                      <h5 className="font-medium text-foreground">{exp.title || 'Role'}</h5>
                      <p className="text-sm text-muted-foreground">
                        {exp.company}
                        {exp.location ? ` • ${exp.location}` : ''}
                      </p>
                    </div>
                    <span className="text-xs text-muted-foreground whitespace-nowrap">
                      {exp.start_date} - {exp.end_date || 'Present'}
                    </span>
                  </div>
                  {exp.bullets?.length > 0 && (
                    <ul className="mt-2 space-y-1">
                      {exp.bullets.map((bullet, bIdx) => (
                        <li key={bIdx} className="text-sm text-muted-foreground flex">
                          <span className="mr-2">•</span>
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Education */}
        {education?.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">Education</h4>
            <div className="space-y-2">
              {education.map((edu, idx) => (
                <div key={idx}>
                  <h5 className="font-medium text-foreground">{edu.degree}</h5>
                  <p className="text-sm text-muted-foreground">
                    {edu.institution}{' '}
                    {edu.graduation_year && `• ${edu.graduation_year}`}
                    {edu.gpa && ` • GPA: ${edu.gpa}`}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Skills */}
        {skillsToDisplay.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">Skills</h4>
            <div className="flex flex-wrap gap-2">
              {skillsToDisplay.map((skill, idx) => (
                <Badge key={idx} variant="secondary">
                  {skill}
                </Badge>
              ))}
            </div>
          </section>
        )}

        {/* Projects – structured list from backend */}
        {projects.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">Projects</h4>
            <div className="space-y-4">
              {projects.map((proj, idx) => (
                <div key={idx} className="border-l-2 border-accent/20 pl-4">
                  <h5 className="font-medium text-foreground">
                    {proj.title || proj.name || 'Project'}
                  </h5>

                  {proj.technologies?.length > 0 && (
                    <p className="text-xs text-muted-foreground mt-1">
                      Tech: {proj.technologies.join(', ')}
                    </p>
                  )}

                  {proj.bullets?.length > 0 && (
                    <ul className="mt-2 space-y-1">
                      {proj.bullets.map((bullet, bIdx) => (
                        <li key={bIdx} className="text-sm text-muted-foreground flex">
                          <span className="mr-2">•</span>
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  )}

                  {!proj.bullets?.length && proj.description && (
                    <p className="text-sm text-muted-foreground mt-2 whitespace-pre-wrap">
                      {proj.description}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Achievements */}
        {achievements.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">
              Achievements & Awards
            </h4>
            <ul className="space-y-1">
              {achievements.map((item, idx) => (
                <li key={idx} className="text-sm text-muted-foreground flex">
                  <span className="mr-2">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Hobbies / Interests */}
        {hobbies.length > 0 && (
          <section>
            <h4 className="text-sm font-semibold text-foreground mb-3">
              Hobbies & Interests
            </h4>
            <ul className="space-y-1">
              {hobbies.map((item, idx) => (
                <li key={idx} className="text-sm text-muted-foreground flex">
                  <span className="mr-2">•</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </CardContent>
    </Card>
  );
}
