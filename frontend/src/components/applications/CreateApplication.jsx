import { useState } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/common/Card';
import { Input, Textarea, Select } from '@/components/common/Input';
import { Button } from '@/components/common/Button';
import { useToast } from '@/components/common/Toast';
import { createApplication } from '@/services/api';

export function CreateApplication({ onSuccess }) {
  const [form, setForm] = useState({
    job_id: '',
    job_title: '',
    company: '',
    resume_version_id: '',
    notes: '',
    status: 'ready',
  });
  const [loading, setLoading] = useState(false);
  const toast = useToast();

  const handleChange = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.job_title) {
      toast.error('Please enter a job title');
      return;
    }

    setLoading(true);
    try {
      await createApplication({
        job_id: form.job_id || undefined,
        job_title: form.job_title,
        company: form.company || undefined,
        resume_version_id: form.resume_version_id || undefined,
        notes: form.notes || undefined,
        status: form.status,
      });
      toast.success('Application created!');
      setForm({
        job_id: '',
        job_title: '',
        company: '',
        resume_version_id: '',
        notes: '',
        status: 'ready',
      });
      onSuccess?.();
    } catch (error) {
      toast.error(error.message || 'Failed to create application');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Track New Application</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="Job Title"
              value={form.job_title}
              onChange={(e) => handleChange('job_title', e.target.value)}
              placeholder="e.g., Senior Software Engineer"
              required
            />
            <Input
              label="Company"
              value={form.company}
              onChange={(e) => handleChange('company', e.target.value)}
              placeholder="e.g., Google"
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="Job ID (optional)"
              value={form.job_id}
              onChange={(e) => handleChange('job_id', e.target.value)}
              placeholder="From job search"
            />
            <Select
              label="Status"
              value={form.status}
              onChange={(e) => handleChange('status', e.target.value)}
              options={[
                { value: 'ready', label: 'Ready to Apply' },
                { value: 'applied', label: 'Applied' },
                { value: 'interview', label: 'Interview Scheduled' },
              ]}
            />
          </div>
          <Textarea
            label="Notes"
            value={form.notes}
            onChange={(e) => handleChange('notes', e.target.value)}
            placeholder="Any notes about this application..."
            rows={2}
          />
          <Button type="submit" disabled={loading} className="w-full">
            {loading ? 'Creating...' : 'Create Application'}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
